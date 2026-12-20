import json
import unittest
import test_m3 as base
from engine import kernel as k,portable

class Directive(unittest.TestCase):
    setUp=base.M3.setUp
    op=base.M3.op
    make=base.M3.make
    actor=base.M3.actor
    cast=base.M3.cast
    spend=base.M3.spend

    def battle(self):
        self.make();self.make("npc")
        self.op(dict(op="start_battle",actors=["pc","npc"],public=True),[19,2])

    def test_01_clock(self):
        self.battle()
        before=list(self.db.iterdump())
        with self.assertRaises(ValueError): self.op(dict(op="advance",seconds=3600))
        self.assertEqual(before,list(self.db.iterdump()))

    def test_02_practice(self):
        self.battle()
        before=list(self.db.iterdump())
        with self.assertRaises(ValueError):
            self.op(dict(op="practice_spell",actor="pc",spell=base.MEND,source="probe",reason="practice",seconds=3600,public=True))
        self.assertEqual(before,list(self.db.iterdump()))

    def test_03_zero_alive(self):
        self.make()
        self.db.execute("update actor set document=json_set(document,'$.resources.hp',0) where id='pc'")
        with self.assertRaises(ValueError): portable.validate(self.db)

    def test_04_free_release(self):
        self.make("stranger");self.battle()
        terms=dict(attribute="STR",skill="Athletics",modifier=0)
        self.op(dict(op="maneuver",actor="pc",name="grapple",target="npc",opposition=dict(attacker=terms,defender=terms,binary="threshold"),outcome="restrained",public=True),[18,2])
        before=list(self.db.iterdump())
        with self.assertRaises(ValueError):
            self.op(dict(op="release_condition",actor="stranger",target="npc",condition="restrained",reason="free",public=True))
        self.assertEqual(before,list(self.db.iterdump()))

    def test_05_public_dice(self):
        self.make()
        outcome=self.cast(faces=[5])
        self.assertIn("rolls",outcome)
        self.assertEqual(outcome["rolls"][0]["faces"],[5])

    def harm(self,n,**terms):
        return self.op(dict(op="trauma",actor="pc",target="npc",reason="Synthetic event",category="traumatic",
                       count=0,sides=4,flat=n,harm={**base.HARM,**terms},public=True))

    def test_survival_exact_shortening_overkill_injuries(self):
        self.make();self.make("npc")
        self.harm(1,wound="structural",location="left arm")
        self.harm(1,wound="structural",location="right arm")
        self.assertEqual([i["location"] for i in self.actor("npc")["injuries"]],["left arm","right arm"])
        self.harm(33,overkill=True)
        self.assertEqual(self.actor("npc")["life"],"dying")
        self.op(dict(op="advance",seconds=5))
        self.harm(1)
        self.assertEqual(self.db.execute("select due from scheduled join survival on deadline=id").fetchone()[0],12)
        self.op(dict(op="advance",seconds=6))
        self.harm(1)
        self.assertEqual(self.actor("npc")["life"],"dead")
        self.assertFalse(self.db.execute("select 1 from survival").fetchone())
        with self.assertRaises(ValueError): self.cast(target="npc")

    def test_death_within_round_and_deadline_priority(self):
        self.make();self.make("npc")
        self.harm(24)
        self.op(dict(op="advance",seconds=15))
        self.make("other")
        self.op(dict(op="start_battle",actors=["pc","other"],public=True),[17,2])
        self.op(dict(op="schedule",id="choice",due=18,notice="Pause",decision=True,public=True))
        self.op(dict(op="end_turn",actor="pc",public=True))
        self.op(dict(op="end_turn",actor="other",public=True))
        self.assertEqual((k.state(self.db)["seconds"],self.actor("npc")["life"]),(18,"dead"))
        self.op(dict(op="answer",id="choice",choice="continue"))
        with self.assertRaises(ValueError): self.cast()
        self.op(dict(op="end_turn",actor="other",public=True))
        self.assertEqual(k.state(self.db)["seconds"],21)

    def test_all_downtime_guard_and_adjudicated_end(self):
        self.battle()
        for op in ("train","rest","study_spell","research","activity","charge_reservoir","work_project","start_project","finish_project"):
            with self.subTest(op=op),self.assertRaisesRegex(ValueError,"downtime"): self.op(dict(op=op,actor="pc"))
        self.op(dict(op="award_mastery",actor="pc",spell=base.MEND,source="encounter",reason="meaningful use",difficulty="routine",public=True))
        with self.assertRaises(ValueError): self.op(dict(op="end_battle",actor="pc",public=True))
        self.op(dict(op="end_battle",actor="pc",public=True,resolution="truce",reason="Both sides accepted the truce",))
        self.op(dict(op="practice_spell",actor="pc",spell=base.MEND,source="later",reason="practice",seconds=3600,public=True))
        self.assertEqual(self.actor()["mastery"][base.MEND["id"]],10800)

    def test_d01_threshold_and_d08_components(self):
        from engine import resolution,encounter,adjudication
        for face,total,dc,expected in [(20,19,20,False),(1,10,10,True)]:
            test=resolution.outcome(face,total,dc,"skill")
            self.assertEqual(encounter.binary(test,"degree"),expected)
        comp=[dict(type="a",raw=5,armor=True,traits=["resistant","resistant"]),
              dict(type="b",raw=3,armor=True,traits=["resistant","vulnerable"]),
              dict(type="c",raw=8,armor=False,traits=["immune","vulnerable"])]
        from fractions import Fraction
        self.assertEqual(adjudication.mitigation(comp,4,1),[Fraction(25,16),Fraction(15,8),0])
        self.make();self.make("npc")
        result=self.op(dict(op="trauma",actor="pc",target="npc",reason="mixed fixture",category="traumatic",
            components=[dict(type=x["type"],count=0,sides=4,flat=x["raw"],armor=x["armor"],traits=x["traits"]) for x in comp],
            harm={**base.HARM,"dr":4,"penetration":1},public=True))
        self.assertEqual((result["damage"],self.actor("npc")["resources"]["hp"]),(3,21))

    def test_visibility_replay_and_recorded_faces(self):
        self.make();self.make("npc")
        req=dict(op="attack",actor="pc",target="npc",reason="fixture",weapon=None,skill="Unarmed",attribute="STR",modifier=0,
                 advantage=False,disadvantage=False,harm=base.HARM,public=True,roll_visibility={"0":"secret_modifier","1":"concealed"})
        result=self.op(req,[20,1,1],key="crit")
        self.assertEqual(result["rolls"],[{"faces":[20]}])
        row=self.db.execute("select request from transaction_log where id='crit'").fetchone()
        self.assertEqual(k.transact(self.db,json.loads(row[0]),base.Faces([]))["outcomes"][0],result)
        audit=json.loads(self.db.execute("select result from dice where action='crit'").fetchone()[0])
        self.assertEqual(audit[0]["result"]["faces"],result["rolls"][0]["faces"])
        self.assertTrue(audit[0]["result"]["double_base_dice"])

    def test_resisted_escape_cost_and_expiration(self):
        self.battle()
        terms=dict(attribute="STR",skill="Athletics",modifier=0)
        self.op(dict(op="maneuver",actor="pc",name="grapple",target="npc",opposition=dict(attacker=terms,defender=terms,binary="threshold"),
                     outcome="restrained",duration_seconds=6,public=True),[18,2])
        self.op(dict(op="end_turn",actor="pc",public=True))
        escape=dict(op="release_condition",actor="npc",target="npc",source="pc",condition="restrained",reason="Pull away",route="escape",public=True)
        self.assertFalse(self.op(escape,[12,12])["released"])
        with self.assertRaises(ValueError): self.op(escape)
        self.op(dict(op="end_turn",actor="npc",public=True))
        self.assertFalse(self.db.execute("select 1 from condition_instance").fetchone())

    def test_concentration_independent_after_damage(self):
        import copy
        from engine import author,characters as c,encounter as e
        self.make();self.make("npc")
        p=copy.deepcopy(k.lookup(self.db,"fixture.perk"));p["version"]=2
        p["data"]["bonuses"]["extra_concentration"]=1
        author.author_import(self.db,[p])
        self.make("caster",perks=[{"id":p["id"],"version":2}])
        first=self.cast(base.WARD,"npc","caster")["effect_id"]
        second=self.cast(base.WARD,"caster","caster")["effect_id"]
        keys=sorted([first,second])
        self.op(dict(op="trauma",actor="pc",target="caster",reason="test",category="traumatic",count=0,sides=4,flat=1,harm=base.HARM,public=True),[2,19])
        self.assertEqual(e.maintained(self.db,"caster"),[keys[1]])
        portable.export(self.db,self.root/"wards.zip")
        portable.restore(self.root/"wards.zip",self.root/"wards")
        db=k.connect(self.root/"wards/state.sqlite");self.addCleanup(db.close)
        self.assertEqual(e.maintained(db,"caster"),[keys[1]])
        initial=c.load(db,"caster")["resources"]["mp"]
        self.op(dict(op="activity",actor="caster",seconds=3660,safe=True,public=True))
        self.assertEqual(self.actor("caster")["resources"]["mp"],initial+2)

    def test_discounted_overcast_flat_sources_and_failed_modification(self):
        import copy
        from engine import author,encounter as e
        spell=copy.deepcopy(k.lookup(self.db,base.HYBRID["id"]));spell["version"]=2
        d=spell["data"];d["currents"]=["Arcane"];d["mp"]=2
        d["program"]["discounts"]=[dict(kind="perk",amount=1,source=base.ref("perk"),group="fixture")]
        del d["program"]["modifications"]["fixture variant"]["failure_mp"]
        sref={"id":spell["id"],"version":2}
        origin=k.lookup(self.db,"fixture.origin");origin["version"]=2
        origin["data"]["spells"]=[sref]
        author.author_import(self.db,[spell,origin])
        self.make(spells=[sref],origin={"id":origin["id"],"version":2})
        req=dict(actor="pc",spell=sref,distance_m=0,requirements=[])
        self.assertEqual(e.cast_quote(self.db,{**req,"overcast":"greater"})["price_mp"],2)
        failed=self.cast(sref,faces=[1],modification="fixture variant",binary="threshold",harm=base.HARM)
        self.assertFalse(failed["applied"])
        self.assertEqual(failed["payment"]["mp"],1)

    def test_learning_bonus_exact_all_current_counts(self):
        import copy
        from engine import adjudication as adj,author
        from engine.resolution import CURRENTS
        self.make()
        for n in range(1,9):
            spell=copy.deepcopy(k.lookup(self.db,base.HYBRID["id"]))
            spell["id"]=f"test.hybrid{n}";spell["data"]["currents"]=list(CURRENTS[:n])
            author.author_import(self.db,[spell]);ref={"id":spell["id"],"version":1}
            for degree,amount in [("success",0),("exceptional success",3),("extraordinary success",5)]:
                actor=self.actor();actor["skills"]={}
                adj.learning_bonus(self.db,actor,ref,degree)
                self.assertEqual({7*p["earned_units"]+p.get("sevenths",0) for p in actor["skills"].values()},
                                 {amount*3600*7//n})
                self.assertNotIn("mastery",actor)

    def test_overkill_exact_and_last_hp_zero_ceiling(self):
        from engine import encounter as e
        self.make();self.make("npc")
        self.harm(36,overkill=True)
        self.assertEqual(self.actor("npc")["life"],"dead")
        actor=self.actor();actor.update(vitality=20);actor["resources"].update(hp=4,mp=0)
        e.save(self.db,"pc",actor)
        result=self.cast(faces=[8])
        self.assertEqual((result["healed"],self.actor()["resources"]["hp"],self.actor()["life"]),(0,0,"stable"))
        portable.validate(self.db)
        self.op(dict(op="rest",actor="pc",seconds=28800,safe=True))
        self.assertGreater(self.actor()["resources"]["hp"],0)

    def test_multisource_release_assistance_source_loss(self):
        from engine import adjudication as adj
        for name in ("pc","npc","helper","second"): self.make(name)
        for source in ("pc","second"): adj.condition(self.db,"npc",source,"restrained","grapple")
        self.op(dict(op="release_condition",actor="pc",target="npc",condition="restrained",reason="let go",public=True))
        self.assertEqual(self.db.execute("select source from condition_instance").fetchone()[0],"second")
        action=dict(op="release_condition",route="assist",source="second",actor="helper",target="npc",condition="restrained",reason="assist",public=True)
        with self.assertRaises(ValueError): self.op(action)
        self.assertTrue(self.op({**action,"adjacent":True},[18,2])["released"])
        adj.condition(self.db,"helper","npc","restrained","grapple")
        self.harm(24)
        self.assertFalse(self.db.execute("select 1 from condition_instance").fetchone())

    def test_malformed_survival_checkpoints(self):
        import hashlib
        import sqlite3
        from zipfile import ZipFile
        self.make();self.make("npc");self.harm(24)
        package=self.root/"snapshot.zip";portable.export(self.db,package)
        with ZipFile(package) as z: clean={name:z.read(name) for name in z.namelist()}
        changes=["update actor set document=json_set(document,'$.resources.hp',1) where id='npc'",
                 "delete from survival","update scheduled set resolved=1 where id in (select deadline from survival)",
                 "update scheduled set due=-1 where id in (select deadline from survival)",
                 "insert into scheduled values('orphan',18,'Survival deadline',0,0,0)",
                 "update actor set document=json_set(document,'$.resources.hp',0) where id='pc'"]
        for idx,query in enumerate(changes):
            dbfile=self.root/f"corrupt-{idx}.sqlite";dbfile.write_bytes(clean["state.sqlite"])
            with sqlite3.connect(dbfile) as db: db.execute(query)
            files=dict(clean);files["state.sqlite"]=dbfile.read_bytes()
            manifest=json.loads(files["manifest.json"])
            manifest["digests"]["state.sqlite"]=hashlib.sha256(files["state.sqlite"]).hexdigest()
            files["manifest.json"]=k.encode(manifest).encode()
            dest=self.root/f"bad-{idx}.zip"
            with ZipFile(dest,"w") as z:
                for name,body in files.items(): z.writestr(name,body)
            with self.subTest(query=query),self.assertRaises(ValueError): portable.restore(dest,self.root/f"out-{idx}")

    def test_use_award_split_and_replay_separate_from_mastery(self):
        self.make()
        self.op(dict(op="award_current",actor="pc",spell=base.HYBRID,source="one",reason="meaningful",difficulty="challenging",public=True))
        actor=self.actor();self.assertNotIn("mastery",actor)
        self.assertEqual([actor["skills"][x]["earned_units"] for x in ("Arcane","Frost")],[5400,5400])
        import sqlite3
        with self.assertRaisesRegex(ValueError,"award source already used"):
            self.op(dict(op="award_current",actor="pc",spell=base.HYBRID,source="one",reason="again",difficulty="challenging",public=True))

    def test_failed_roll_hidden_fields_and_concealed_attack(self):
        self.make();self.make("npc")
        action=dict(op="cast",actor="pc",target="npc",spell=base.DART,distance_m=0,
                    requirements=base.c.record(self.db,base.DART,{"spell"})["program"]["requirements"],public=True,vitality=False,harm=base.HARM)
        hit=self.op({**action,"roll_visibility":{"0":"secret_dc"}},[18,2])
        self.assertNotIn("dc",hit["rolls"][0]);self.assertNotIn("margin",hit["rolls"][0])
        self.assertEqual(hit["rolls"][1]["faces"],[2])
        self.assertEqual(self.op({**action,"public":False},[1]),{"concealed":True})

    def test_safe_nonlethal_and_ordinary_heal_cannot_revive_dead(self):
        self.make();self.make("npc")
        self.harm(24,lethal=False)
        self.assertEqual(self.actor("npc")["life"],"stable")
        self.assertFalse(self.db.execute("select 1 from survival").fetchone())
        self.cast(target="npc",faces=[1])
        self.assertEqual(self.actor("npc")["life"],"alive")
        self.harm(40,overkill=True)
        with self.assertRaises(ValueError): self.cast(target="npc")

    def test_capacity_clamp_to_zero_without_damage(self):
        from engine import encounter as e
        self.make()
        actor=self.actor()
        actor["modifiers"]["fixture.ward"]={"VIT":2}
        actor.update(vitality=24);actor["resources"]["hp"]=8
        e.save(self.db,"pc",actor)
        self.op(dict(op="fixture_modifier",actor="pc",source="fixture.ward",adjustment={}))
        state=self.actor()
        self.assertEqual((state["life"],state["resources"]["hp"],state.get("injuries",[])),("stable",0,[]))
        self.assertFalse(self.db.execute("select 1 from survival").fetchone())
