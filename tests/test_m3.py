import copy
import hashlib
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from authoring.character_example import content,draft,ref
from engine import author,characters as c,encounter as e,kernel as k,portable,spells

MEND={"id":"radiance.mend","version":1}
DART={"id":"arcane.force_dart","version":1}
HYBRID=ref("hybrid")
WARD=ref("ward")
HARM=dict(dr=0,penetration=0,susceptibility="ordinary",wound="acute",lethal=True,injury_dc=15,binary="threshold")


class Faces:
    def __init__(self,faces): self.faces=iter(faces)
    def randint(self,lo,hi):
        value=next(self.faces)
        assert lo<=value<=hi
        return value


def fixture_records():
    pack=content()
    spell=next(r for r in pack if r["kind"]=="spell")
    perk=next(r for r in pack if r["kind"]=="perk")
    ward=copy.deepcopy(spell);ward["id"]=WARD["id"]
    ward["data"].update(concentration=True,program={"resolve":"automatic","range_m":10,"requirements":[],
        "effect":spells.program_effect("defense",flat=3,seconds=60)})
    hybrid=copy.deepcopy(spell);hybrid["id"]=HYBRID["id"]
    mag=spells.program_effect("damage",1,4,spi=True,channel="synthetic")
    hybrid["data"].update(currents=["Arcane","Frost"],program={"resolve":"physical","range_m":15,"requirements":[],"effect":mag,
        "overcast":{"greater":{"perk":ref("perk"),"effect":dict(mag,count=2)}},
        "modifications":{"fixture variant":{"degree":"minor","effect":dict(mag,channel="altered"),"failure_mp":"none"}}})
    origin=next(r for r in pack if r["kind"]=="origin")
    origin["data"]["spells"]=[MEND,DART,HYBRID,WARD]
    return pack+[ward,hybrid]


class M3(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.path=self.root/"fixture.sqlite"
        k.init(self.path,True);self.db=k.connect(self.path)
        self.addCleanup(self.db.close)
        spells.import_dm(self.db,ROOT/"dm/Caldris-v0.2.zip")
        author.author_import(self.db,fixture_records())

    def op(self,action,faces=(),key=None):
        rev=k.state(self.db)["revision"]
        return k.transact(self.db,dict(id=key or f"turn-{rev}",expected_revision=rev,actions=[action]),Faces(faces))["outcomes"][0]

    def make(self,ident="pc",**kw):
        doc={**draft(),"gear":[],"spells":[MEND,DART,HYBRID,WARD],**kw}
        self.op(dict(op="edit_draft",actor=ident,changes=doc))
        rev=k.state(self.db)["revision"]
        self.op(dict(op="confirm_draft",actor=ident,draft_revision=rev,confirm=True))

    def cast(self,ref=MEND,target="pc",ident="pc",faces=(),**kw):
        d=c.record(self.db,ref,{"spell"})
        a=dict(op="cast",actor=ident,target=target,spell=ref,distance_m=0,
               requirements=d["program"]["requirements"],vitality=True,public=True,**kw)
        return self.op(a,faces)

    def spend(self,pool,amount,ident="pc"):
        self.op(dict(op="spend_resource",actor=ident,pool=pool,amount=amount,reason="fixture"))

    def actor(self,who="pc"): return c.load(self.db,who)

    def test_catalogue_atomic_import_visibility_and_program_coverage(self):
        summary=spells.import_dm(self.db,ROOT/"dm/Caldris-v0.2.zip")
        self.assertEqual((summary["accepted"],summary["living_target_programs"],summary["staged_without_program"]),(320,8,312))
        for r in self.db.execute("select body from content where kind='spell'"):
            data=json.loads(r[0])["data"]
            if "authored" in data: self.assertEqual(data["authored"]["visibility"],"dm_only")
        self.assertEqual(k.context(self.db,{"scope":"undiscovered"})["observations"],[])
        self.make()
        self.assertEqual(len(c.sheet(self.db,"pc")["spellbook"]),4)

    def test_mend_has_only_magnitude_roll_and_never_heals_sacrificed_vitality(self):
        self.make()
        self.spend("mp",12)
        first=self.cast(faces=[8])
        self.assertEqual((first["payment"],first["healed"]),({"mp":0,"hp":4},0))
        self.assertEqual(self.actor()["resources"]["hp"],20)
        result=self.cast(faces=[8])
        self.assertEqual(result["healed"],0)
        self.assertEqual(self.actor()["vitality"],8)
        row=self.db.execute("select result from dice order by rowid desc limit 1").fetchone()
        self.assertEqual([v["why"] for v in json.loads(row[0])],["Spell magnitude"])
        self.op(dict(op="rest",actor="pc",seconds=28799,safe=True))
        self.assertEqual(self.actor()["vitality"],8)
        self.op(dict(op="rest",actor="pc",seconds=1,safe=True))
        self.assertEqual((self.actor()["vitality"],self.actor()["resources"]["hp"]),(0,24))

    def test_hit_miss_critical_affinity_and_mastery(self):
        self.make();self.make("npc")
        miss=self.cast(DART,"npc",faces=[1],harm=HARM)
        self.assertFalse(miss["applied"]);self.assertEqual(miss["payment"]["mp"],1)
        crit=self.cast(DART,"npc",faces=[20,3,4],harm=HARM)
        self.assertEqual(crit["damage"],7)
        for i in range(6):
            self.op(dict(op="award_mastery",actor="pc",spell=DART,source=str(i),reason="Distinct trial",difficulty="exceptional",public=True))
        self.assertEqual(c.mastery_stage(self.actor(),DART),"Mastered")
        self.assertEqual(self.cast(DART,"npc",faces=[15,10],harm=HARM)["damage"],10)
        self.assertEqual(c.mastery_stage(self.actor(),MEND),"Learned")

    def test_hybrid_overcast_and_modification(self):
        self.make(skill_ranks={"Arcane":2,"Frost":1});self.make("npc")
        result=self.cast(HYBRID,"npc",faces=[12,2,4],overcast="greater",harm=HARM)
        self.assertEqual(result["damage"],6);self.assertEqual(result["payment"]["mp"],4)
        audit=json.loads(self.db.execute("select result from dice order by rowid desc limit 1").fetchone()[0])
        self.assertEqual((audit[0]["terms"]["proficiency"],audit[0]["terms"]["modifier"]),(1,0))
        before=self.actor()["spells"]
        change=self.cast(HYBRID,"npc",modification="fixture variant",binary="threshold",faces=[18,13,2],harm=HARM)
        self.assertTrue(change["applied"]);self.assertEqual(change["payment"]["mp"],3)
        self.assertEqual(self.actor()["spells"],before)
        self.make("dual",spells=[HYBRID],affinities=["Arcane","Frost"])
        self.assertEqual(self.cast(HYBRID,"pc","dual",faces=[10,1],harm=HARM)["payment"]["mp"],1)

    def test_concentration_choice_loss_expiry_and_regen(self):
        self.make();self.make("npc")
        effect=self.cast(WARD,"npc")["effect_id"]
        self.assertEqual(e.protection(self.db,"npc","defense"),3)
        self.assertRaises(ValueError,self.cast,WARD,"npc")
        replacement=self.cast(WARD,"npc",dismiss=effect)["effect_id"]
        self.spend("mp",self.actor()["resources"]["mp"])
        self.op(dict(op="activity",actor="pc",seconds=3600,safe=True,public=True))
        self.assertEqual(self.actor()["resources"]["mp"],0)
        self.op(dict(op="activity",actor="pc",seconds=60,safe=True,public=True))
        self.assertEqual(self.actor()["resources"]["mp"],2)
        self.assertEqual(e.maintained(self.db,"pc"),[])
        self.cast(WARD,"pc")
        self.cast(DART,"pc","npc",faces=[18,1,1],harm=HARM)
        self.assertEqual(e.maintained(self.db,"pc"),[])

    def test_identical_effect_strongest_and_independent_sources(self):
        self.make();self.make("npc")
        self.cast(WARD,"pc")
        self.cast(WARD,"pc","npc")
        self.assertEqual(e.protection(self.db,"pc","defense"),3)
        self.op(dict(op="advance",seconds=60))
        self.assertEqual(e.protection(self.db,"pc","defense"),0)

    def test_trauma_decisive_stabilization_and_permanent_death(self):
        self.make();self.make("npc")
        def trauma(n,kind):
            return self.op(dict(op="trauma",actor="pc",target="npc",reason="Adjudicated fictional hazard",category="traumatic",
                                count=0,sides=4,flat=n,harm={**HARM,"wound":kind},public=True))
        trauma(4,"structural");trauma(20,"hemorrhage")
        self.assertEqual(self.actor("npc")["life"],"dying")
        self.cast(MEND,"npc",faces=[3])
        self.assertEqual(self.actor("npc")["wounds"],["structural"])
        self.assertEqual(self.actor("npc")["life"],"alive")
        self.assertFalse(self.db.execute("select 1 from survival").fetchone())
        action=dict(op="decisive",actor="pc",target="npc",defenseless=False,feasible=True,unprotected=True,uncertainty=False,
                    reason="Adjudicated fictional encounter",outcome="dead",public=False)
        self.assertRaises(ValueError,self.op,action)
        self.assertEqual(self.op({**action,"defenseless":True}),{"concealed":True})
        self.assertRaises(ValueError,self.cast,MEND,"npc")
        self.assertRaises(ValueError,self.op,dict(op="rest",actor="npc",seconds=28800,safe=True))

    def test_sacrificial_cast_on_other_and_retry(self):
        self.make();self.make("npc");self.spend("mp",12);self.spend("hp",20);self.spend("hp",3,"npc")
        rev=k.state(self.db)["revision"]
        self.assertRaises(ValueError,self.cast,MEND,"npc",sacrificial_outcome="dying")
        result=self.cast(MEND,"npc",faces=[5])
        self.assertEqual((result["healed"],self.actor()["life"]),(3,"stable"))
        request=json.loads(self.db.execute("select request from transaction_log where revision=?",(rev+1,)).fetchone()[0])
        self.assertEqual(k.transact(self.db,request,Faces([]))["outcomes"][0],result)
        stop=self.op(dict(op="advance",seconds=300))
        self.assertFalse(stop["decision_required"]);self.assertEqual(stop["seconds"],300)
        self.assertEqual(self.actor()["life"],"stable")

    def test_attack_action_economy_critical_reaction_and_clock(self):
        self.make();self.make("npc")
        self.op(dict(op="start_battle",actors=["pc","npc"],public=True),[15,4])
        action=dict(op="attack",actor="pc",target="npc",reason="test contest",weapon=None,skill="Unarmed",
                    attribute="STR",modifier=2,advantage=False,disadvantage=False,harm=HARM,public=True)
        self.op({**action,"reaction":"parry"},[20,2,3])
        self.assertEqual(self.actor("npc")["resources"],{"hp":19,"sp":10,"mp":12})
        self.assertRaises(ValueError,self.op,action)
        self.op(dict(op="end_turn",actor="pc",public=True))
        self.op(dict(op="move",actor="npc",meters=10,public=True))
        self.assertRaises(ValueError,self.op,dict(op="move",actor="npc",meters=1,public=True))
        self.op(dict(op="end_turn",actor="npc",public=True))
        self.assertEqual(k.state(self.db)["seconds"],6)

    def test_d13_transitive_quote_and_reconfirmation(self):
        parent=next(r for r in content() if r["kind"]=="perk")
        child=copy.deepcopy(parent);child["id"]="fixture.child";child["data"]["prerequisites"]=[ref("perk")]
        grand=copy.deepcopy(child);grand["id"]="fixture.grand";grand["data"]["prerequisites"]=[ref("child")]
        author.author_import(self.db,[child,grand])
        self.make(perks=[ref("grand"),ref("child"),ref("perk")])
        plan={"mode":"individual","remove":[ref("perk")]}
        quote=c.respec_plan(self.db,self.actor(),plan)
        self.assertEqual((len(quote["removed"]),quote["price_c"],quote["refunded_points"],quote["cheaper_full_perk_reset_c"]),(3,5000,3,25))
        action=dict(op="respec",actor="pc",plan=plan,accept_price_c=5000)
        self.assertRaises(ValueError,self.op,action)
        self.assertRaises(ValueError,self.op,{**action,"confirmed_quote":{**quote,"refunded_points":1}})
        self.op({**action,"confirmed_quote":quote})
        self.assertEqual((self.actor()["copper"],self.actor()["perks"]),(0,[]))

    def test_d03_all_pools_clamp_without_damage_or_refill(self):
        self.make()
        rev=k.state(self.db)["revision"]
        for adj in ({"VIT":-2,"SPI":-2},{}):
            self.op(dict(op="fixture_modifier",actor="pc",source="test",adjustment=adj))
            self.assertEqual(self.actor()["resources"],{"hp":16,"sp":6,"mp":4})
        self.assertFalse(self.actor().get("wounds"))
        self.assertFalse(self.db.execute("select 1 from dice join transaction_log on dice.action=transaction_log.id where revision>?",(rev,)).fetchone())

    def test_all_four_semantic_defects_at_save_restore_and_m2_migration(self):
        self.make()
        good=self.root/"valid.zip"
        portable.export(self.db,good)
        original=self.actor()
        edits={"affinity":dict(affinities=["Missing"]),"spells":dict(spells=[MEND,MEND]),"rest":dict(rest_seconds=-1),
               "mods":dict(modifiers={"fixture":{"SPI":100}})}
        for name,edit in edits.items():
            bad={**original,**edit}
            self.db.execute("update actor set document=? where id='pc'",(k.encode(bad),))
            with self.subTest(name=name):
                self.assertRaises(ValueError,portable.export,self.db,self.root/f"{name}-out.zip")
                # Same semantic defect inside an internally consistent archive.
                dbfile=self.root/f"{name}.db"
                with ZipFile(good) as z: files={n:z.read(n) for n in z.namelist()}
                dbfile.write_bytes(files["state.sqlite"])
                with sqlite3.connect(dbfile) as db:
                    db.execute("update actor set document=? where id='pc'",(k.encode(bad),))
                files["state.sqlite"]=dbfile.read_bytes()
                manifest=json.loads(files["manifest.json"])
                manifest["digests"]["state.sqlite"]=hashlib.sha256(files["state.sqlite"]).hexdigest()
                files["manifest.json"]=k.encode(manifest).encode()
                bundle=self.root/f"{name}.zip"
                with ZipFile(bundle,"w") as z:
                    for n,b in files.items(): z.writestr(n,b)
                self.assertRaises(ValueError,portable.restore,bundle,self.root/f"fresh-{name}")
                with sqlite3.connect(dbfile) as db: db.execute("pragma user_version=2")
                self.assertRaises(ValueError,c.migrate,dbfile,self.root/f"migrated-{name}",2)
                self.assertFalse((self.root/f"fresh-{name}").exists())
            self.db.execute("update actor set document=? where id='pc'",(k.encode(original),))

    def test_import_invalid_effect_and_reference_rolls_back(self):
        base=next(r for r in fixture_records() if r["id"]==WARD["id"])
        for edit in ("affinity","duration","operation","dependency"):
            a=copy.deepcopy(base);a["id"]="fixture.invalid"
            if edit=="affinity": a["data"]["currents"]=["New"]
            if edit=="duration": a["data"]["program"]["effect"]["seconds"]=-3
            if edit=="operation": a["data"]["program"]["effect"]["op"]="unregistered"
            if edit=="dependency": a["dependencies"]=[ref("absent")]
            with self.assertRaises(ValueError): author.author_import(self.db,[a])
            self.assertFalse(self.db.execute("select 1 from head where id=?",(a["id"],)).fetchone())

    def test_all_reviewed_authored_programs_at_each_mastery_stage(self):
        self.make("target")
        ready=[json.loads(r[0]) for r in self.db.execute("select body from content where kind='spell' and json_extract(body,'$.data.authored') is not null and json_extract(body,'$.data.program') is not null")]
        origin=copy.deepcopy(next(r for r in fixture_records() if r["kind"]=="origin"))
        origin["version"]=2
        origin["data"]["spells"]=[{"id":r["id"],"version":1} for r in ready]
        author.author_import(self.db,[origin])
        for n,entry in enumerate(ready):
            spell={"id":entry["id"],"version":1}
            who=f"caster-{n}"
            self.make(who,spells=[spell],origin={"id":origin["id"],"version":2})
            for count in (0,2,4):
                for i in range(count):
                    self.op(dict(op="award_mastery",actor=who,spell=spell,difficulty="exceptional",source=f"{count}-{i}",reason="Distinct example",public=False))
                heal=entry["data"]["program"]["effect"]["op"]=="mend"
                self.cast(spell,"target",who,faces=[1] if heal else [19,1],**({} if heal else {"harm":HARM}))
            self.assertEqual(c.mastery_stage(self.actor(who),spell),"Mastered")

    def test_unsupported_entry_archived_but_never_silently_cast(self):
        self.make(spells=[])
        # Every catalogue spell is mapped since M8 section 7, so one mapping is withheld to show the refusal.
        from unittest import mock
        from engine import workings
        held=mock.patch.dict(workings.WORKS);held.start();self.addCleanup(held.stop);del workings.WORKS["arcane.alarm"]
        ref2={"id":"arcane.alarm","version":1}
        actor=self.actor();actor["spells"].append(ref2);e.save(self.db,"pc",actor)
        with self.assertRaisesRegex(ValueError,"mapping"):
            self.op(dict(op="cast",actor="pc",target="pc",spell=ref2,distance_m=0,requirements=[],vitality=True,public=True))
        self.assertEqual(actor,self.actor())

    def test_atomic_cast_and_improvised_variant(self):
        self.make();self.make("npc")
        original=self.actor()
        rev=k.state(self.db)["revision"]
        a=dict(op="cast",actor="pc",target="npc",spell=HYBRID,distance_m=1,requirements=[],vitality=False,public=False,
               harm=HARM,proposal={"scope":["Arcane","Frost"],"justification":"Adjudicated synthetic variant",
               "change":{"degree":"minor","effect":spells.program_effect("damage",1,4,spi=True,channel="altered"),"failure_mp":"none"}},binary="threshold")
        req=dict(id="broken",expected_revision=rev,actions=[a,{"op":"unknown"}])
        with self.assertRaises(ValueError): k.transact(self.db,req,Faces([18,15,1]))
        self.assertEqual(original,self.actor())
        self.assertFalse(self.db.execute("select 1 from dice where action='broken'").fetchone())
        self.assertEqual(self.op(a,[18,15,1]),{"concealed":True})
        self.assertEqual(self.actor()["spells"],original["spells"])

    def test_study_research_and_individual_practice(self):
        self.make(spells=[])
        study=dict(op="study_spell",actor="pc",spell=DART,method="independent",source="fixture teacher document",seconds=7200,public=True)
        result=self.op(study,[18])
        self.assertIn(result["degree"],("success","exceptional success","extraordinary success"))
        self.assertIn(DART,self.actor()["spells"])
        result=self.op(dict(op="practice_spell",actor="pc",spell=DART,source="practice",reason="structured practice",seconds=1800,public=True))
        self.assertEqual(self.actor()["mastery"][DART["id"]],3600)
        for stage in ("concept","theory","experiment","refinement","register"):
            a=dict(op="research",actor="pc",project="fixture-project",stage=stage,seconds=21600 if stage=="refinement" else 0,reason="Synthetic protocol",public=True)
            if stage=="concept": a["spell"]=HYBRID
            if stage in ("theory","experiment"): a.update(dc=10,binary="threshold")
            self.op(a,[15] if "dc" in a else [])
        self.assertIn(HYBRID,self.actor()["spells"])

    def test_actual_reservoir_transfer_conserves_mana(self):
        pack=content()
        focus=next(r for r in pack if r["kind"]=="focus")
        focus["version"]=2
        focus["data"].update(price_c=20,reservoir_mp=4,charge_seconds_per_mp=10)
        fref={"id":focus["id"],"version":2}
        origin=copy.deepcopy(next(r for r in fixture_records() if r["kind"]=="origin"))
        origin["version"]=2;origin["data"]["gear"].append(fref)
        author.author_import(self.db,[focus,origin])
        self.make(gear=[{"entry":fref,"count":1}],origin={"id":origin["id"],"version":2})
        self.op(dict(op="charge_reservoir",actor="pc",focus=fref,amount=4,seconds=40,public=True))
        self.assertEqual((self.actor()["charges"][fref["id"]],self.actor()["resources"]["mp"]),(4,8))
        pay=self.cast(MEND,faces=[2],reservoirs=[{"focus":fref["id"],"limit":1}])["payment"]
        self.assertEqual((pay["reservoirs"][fref["id"]],pay["mp"]),(1,1))

    def test_interrupted_six_second_round_preserves_remaining_time(self):
        self.make();self.make("npc")
        self.op(dict(op="schedule",id="decision",due=2,notice="Choose",public=True,decision=True))
        self.op(dict(op="start_battle",actors=["pc","npc"],public=True),[15,2])
        self.op(dict(op="end_turn",actor="pc",public=True))
        result=self.op(dict(op="end_turn",actor="npc",public=True))
        self.assertEqual((result["seconds"],result["decision_required"]),(2,True))
        self.op(dict(op="answer",id="decision",choice="Continue"))
        self.op(dict(op="end_turn",actor="npc",public=True))
        self.assertEqual(k.state(self.db)["seconds"],6)

    def test_maneuver_opposition_and_sprint(self):
        self.make();self.make("npc")
        self.op(dict(op="start_battle",actors=["pc","npc"],public=True),[15,2])
        self.op(dict(op="maneuver",actor="pc",name="sprint",public=True))
        self.op(dict(op="move",actor="pc",meters=20,public=True))
        self.op(dict(op="end_turn",actor="pc",public=True))
        terms=dict(attribute="STR",skill="Athletics",modifier=0)
        result=self.op(dict(op="maneuver",actor="npc",name="grapple",target="pc",opposition=dict(attacker=terms,defender=terms,binary="threshold"),outcome="restrained",public=True),[19,5])
        self.assertTrue(result["applied"])
        self.assertEqual(c.sheet(self.db,"pc")["conditions"][0]["source"],"npc")

    def test_semantic_validation_does_not_scan_other_actors_per_turn(self):
        self.make();self.make("npc")
        queries=[]
        self.db.set_trace_callback(queries.append)
        self.cast(MEND,"npc",faces=[3])
        self.db.set_trace_callback(None)
        reads=[q.lower() for q in queries if "from actor" in q.lower()]
        self.assertTrue(reads)
        self.assertTrue(all("where id=" in q for q in reads))

    def test_reviewed_sxp_thresholds_and_starting_cap(self):
        from engine.resolution import SKILL_THRESHOLDS
        self.assertEqual(tuple(SKILL_THRESHOLDS),(0,25,75,175,375,775,1575))
        self.make(skill_ranks={"Medicine":3})
        view=c.sheet(self.db,"pc")["skills"]["Medicine"]
        self.assertEqual(view["total_sxp_units"],175*3600)
        self.op(dict(op="award_skill",actor="pc",skill="Medicine",difficulty="challenging",source="case",reason="Meaningful application"))
        self.assertEqual(c.sheet(self.db,"pc")["skills"]["Medicine"]["total_sxp_units"],178*3600)
        with self.assertRaises(ValueError): c.starting_actor(self.db,{**draft(),"spells":[],"skill_ranks":{"Medicine":4}})

    def test_cost_preview_has_no_enemy_data_or_state_changes(self):
        self.make()
        self.spend("mp",12)
        req=dict(actor="pc",spell=MEND,distance_m=0,requirements=c.record(self.db,MEND,{"spell"})["program"]["requirements"])
        before=k.state(self.db)
        quote=e.cast_quote(self.db,req)
        self.assertEqual((quote["vitality_hp"],quote["recoverable_hp_after"]),(4,20))
        self.assertEqual(k.state(self.db),before)
        self.assertNotIn("dc",quote)
        self.assertEqual(e.concentration_view(self.db,"pc"),{"maintained":[]})

    def test_illegal_draft_affinity_and_cycle_refused_transactionally(self):
        with self.assertRaises(ValueError):
            self.op(dict(op="edit_draft",actor="pc",changes={"affinities":["invalid"]}))
        self.assertEqual(k.state(self.db)["revision"],0)
        perk=copy.deepcopy(next(r for r in content() if r["kind"]=="perk"))
        perk["id"]="fixture.a";perk["data"]["prerequisites"]=[ref("b")]
        b=copy.deepcopy(perk);b["id"]="fixture.b";b["data"]["prerequisites"]=[ref("a")]
        with self.assertRaises(ValueError): author.author_import(self.db,[perk,b])
        self.assertRaises(ValueError,k.lookup,self.db,"fixture.a")

    def test_full_perk_review_import_does_not_enable_draft_rules(self):
        from engine.perk_review import import_review
        result=import_review(self.db,ROOT/"review/Caldris-Perks-v0.1.zip")
        self.assertEqual((result["accepted"],result["numeric_candidate_mappings"],result["selectable"]),(150,6,0))
        self.make(perks=[],stats=dict.fromkeys(c.ATTRIBUTES,0)|{"VIT":1,"STR":1})
        # M8C: the review gate is now the pinned perk program. A perk with any facet not yet executable stays
        # unpurchasable (historical control kept on such a perk); fully mapped perks are tested in test_m8_perks.
        from unittest import mock
        from engine import catalogue_map as cm
        with mock.patch.dict(cm.PERKS,{"perk.str.shield_arm":{**cm.PERKS["perk.str.shield_arm"],"pending":{"synthetic":next(iter(cm.PERK_PENDING))}}}), \
                self.assertRaisesRegex(ValueError,"perk not yet executable"):
            self.op(dict(op="buy_perk",actor="pc",entry={"id":"perk.str.shield_arm","version":1}))
        self.assertEqual(c.derived(self.db,self.actor())["maxima"]["hp"],28)
        self.assertEqual(import_review(self.db,ROOT/"review/Caldris-Perks-v0.1.zip"),result)

    def test_six_candidate_passives_against_independent_fixture_sheets(self):
        from engine.perk_review import PASSIVES
        keys={"hp":"maxima","sp":"maxima","mp":"maxima","carry_kg":"carry_kg","capacity":"arcane_capacity"}
        originals=content()
        template=next(r for r in originals if r["kind"]=="perk")
        for i,(source,bonus) in enumerate(PASSIVES.items()):
            perk=copy.deepcopy(template);perk["id"]=f"fixture.probe-{i}"
            perk["data"].update(natural_minima={"INT":1},bonuses=bonus)
            author.author_import(self.db,[perk])
            who=f"probe-{i}";self.make(who,perks=[])
            before=c.sheet(self.db,who)
            self.op(dict(op="buy_perk",actor=who,entry=dict(id=perk["id"],version=1)))
            after=c.sheet(self.db,who)
            key,value=next(iter(bonus.items()))
            field=keys[key]
            diff=(after[field][key]-before[field][key]) if field=="maxima" else after[field]-before[field]
            self.assertEqual(diff,value,source)
            self.assertEqual(before["resources"],after["resources"])

    def test_missed_attack_and_defensive_reaction_interrupt_rest(self):
        self.make()
        self.make("npc")
        attack = dict(op="attack", actor="pc", target="npc", reason="Synthetic contest",
                      weapon=None, skill="Unarmed", attribute="STR", modifier=0,
                      advantage=False, disadvantage=False, harm=HARM, public=False, reaction="parry")
        for ident in ("pc", "npc"):
            with self.subTest(actor=ident):
                self.spend("hp", 5, ident)
                self.op(dict(op="rest", actor=ident, seconds=28799, safe=True))
                before = self.actor(ident)["resources"]["hp"]
                self.op(attack, [1])
                self.op(dict(op="rest", actor=ident, seconds=1, safe=True))
                self.assertEqual(self.actor(ident)["resources"]["hp"], before)
                self.assertEqual(self.actor(ident)["rest_seconds"], 1)

    def test_dead_actor_check_refuses_before_rng_and_preserves_revision(self):
        self.make()
        self.make("npc")
        self.op(dict(op="decisive", actor="pc", target="npc", reason="Synthetic resolution",
                     defenseless=True, feasible=True, unprotected=True, uncertainty=False,
                     outcome="dead", public=False))
        previous = k.state(self.db)["revision"]
        with self.assertRaisesRegex(ValueError, "true death"):
            self.op(dict(op="character_check", actor="npc", attribute="INT", skill="Lore",
                         modifier=0, dc=15, stakes="Synthetic investigation", public=True))
        self.assertEqual(k.state(self.db)["revision"], previous)
        self.assertEqual(c.sheet(self.db, "npc")["life"], "dead")
