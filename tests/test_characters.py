import copy
import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from authoring.character_example import content, draft, ref
from engine import author, characters as c, kernel as k, portable
from engine.resolution import ATTRIBUTES, CURRENTS, SKILL_THRESHOLDS


class Characters(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.path=self.root/"fixture.db"
        k.init(self.path,True)
        self.db=k.connect(self.path)
        self.addCleanup(self.db.close)
        author.author_import(self.db,content())

    def tx(self,op,**kw):
        rev=k.state(self.db)["revision"]
        return k.transact(self.db,{"id":f"action-{rev}","expected_revision":rev,
                                  "actions":[dict(op=op,actor="test",**kw)]})["outcomes"][0]

    def create(self,**kw):
        doc={**draft(),**kw}
        self.tx("edit_draft",changes=doc)
        rev=c.draft_view(self.db,"test")["draft_revision"]
        self.tx("confirm_draft",draft_revision=rev,confirm=True)
        return c.sheet(self.db,"test")

    def cli(self,*args,db=None):
        return json.loads(subprocess.check_output([sys.executable,str(ROOT/"caldris.py"),"--db",
                          str(db or self.path),*args],cwd=self.root))

    def test_edit_review_confirm_cli_and_restore(self):
        self.tx("edit_draft",changes={"level":2})
        partial=self.cli("draft-view","test")
        self.assertFalse(partial["confirmable"])
        self.assertRaises(ValueError,c.load,self.db,"test")
        self.tx("edit_draft",changes=draft())
        self.assertRaises(ValueError,self.tx,"confirm_draft",draft_revision=1,confirm=True)
        self.assertRaises(ValueError,self.tx,"confirm_draft",draft_revision=2,confirm=False)
        self.assertTrue(self.cli("draft-view","test")["confirmable"])
        request={"id":"confirm","expected_revision":2,"actions":[dict(op="confirm_draft",actor="test",draft_revision=2,confirm=True)]}
        self.assertEqual(self.cli("transact",json.dumps(request)),self.cli("transact",json.dumps(request)))
        sheet=self.cli("sheet","test")
        self.assertEqual((sheet["copper"],sheet["carried_g"],sheet["carry_kg"]),(4900,800,45))
        self.assertEqual(sheet["resources"],{"hp":24,"mp":12,"sp":12})
        self.assertEqual(sheet["spellbook"][0]["mastery"],"Learned")
        self.cli("export",str(self.root/"saved.zip"))
        self.cli("restore",str(self.root/"saved.zip"),str(self.root/"restored"))
        restored=json.loads(subprocess.check_output([sys.executable,"caldris.py","--db","state.sqlite","sheet","test"],cwd=self.root/"restored"))
        self.assertEqual(restored,sheet)

    def test_starting_content_constraints(self):
        for change in ({"stats":dict.fromkeys(ATTRIBUTES,4)},{"skills":{}},{"gear":[{"entry":ref("equipment"),"count":51}]},
                       {"spells":[ref("spell")]*2},{"aptitude":"Unkindled","affinities":[]},
                       {"place":ref("place-b")},{"skill_ranks":{"invented":1}},
                       {"perks":[ref("spell")]},{"relationships":[{"npc":ref("place"),"connection":"synthetic"}]}):
            with self.subTest(change=change),self.assertRaises(ValueError):
                c.starting_actor(self.db,{**draft(),**change})
        for start in range(1,5):
            for affinity,apt,points in [([],"Unkindled",0),(["Arcane"],"Kindled",4),(["Flame","Storm"],"Kindled",2)]:
                actor,summary=c.starting_actor(self.db,{**draft(),"level":start,"aptitude":apt,"affinities":affinity,"spells":[]})
                self.assertEqual(summary["spell_points_remaining"],points)
                self.assertEqual(actor["xp"],250*start*(start-1))
                self.assertEqual(summary["derived"]["perk_points"],start+1)

    def test_level_thresholds_multi_level_and_unique_awards(self):
        self.create()
        self.tx("award_xp",amount=1500,source="milestone",reason="Synthetic occupation achievement")
        s=c.sheet(self.db,"test")
        self.assertEqual((s["level"],s["xp_in_level"],s["attribute_points"],s["perk_points"]),(3,0,2,4))
        self.assertEqual(s["resources"],s["maxima"])
        self.assertRaisesRegex(ValueError,"award source already used",self.tx,"award_xp",amount=1,source="milestone",reason="retry")
        self.tx("award_xp",amount=250*30*29-1500,source="large",reason="Synthetic boundary")
        self.tx("bonus_perk",source="one-tome",category="tome_ascension",points=3)
        self.assertRaisesRegex(ValueError,"award source already used",self.tx,"bonus_perk",source="one-tome",category="tome_ascension",points=3)
        s=c.sheet(self.db,"test")
        self.assertEqual((s["level"],s["perk_points"],s["attribute_points"]),(30,34,29))
        self.tx("raise_attribute",attribute="INT",points=5)
        self.assertRaises(ValueError,self.tx,"raise_attribute",attribute="INT",points=1)

    def test_skill_awards_and_exact_time(self):
        self.create(skill_ranks={})
        for method,rate in c.TRAINING.items():
            self.tx("train",skill="Lore",source=method,method=method,seconds=600,reason="Synthetic supervised sample")
        self.assertEqual(c.load(self.db,"test")["skills"]["Lore"]["earned_units"],600*(2+3+4))
        for i in range(3):
            self.tx("award_skill",skill="Lore",difficulty="exceptional",source=f"source-{i}",reason="Meaningful fixture event")
        s=c.sheet(self.db,"test")
        self.assertEqual(s["skills"]["Lore"]["rank_range"],(1,1))
        self.assertEqual(s["xp"],0)
        self.assertRaisesRegex(ValueError,"award source already used",self.tx,"award_skill",skill="Lore",difficulty="routine",source="source-0",reason="Repeated source")
        for i,threshold in enumerate(SKILL_THRESHOLDS):
            self.assertEqual(c.rank_range({"allocated":0,"earned_units":threshold*3600}),(i,i))
        for name in CURRENTS:
            c.known_skill(self.db,name,"Kindled")
            self.assertRaises(ValueError,c.known_skill,self.db,name,"Unkindled")

    def test_trained_rank_at_exact_threshold_and_character_dice(self):
        self.create()
        terms=dict(attribute="AGI",skill="Medicine",modifier=0,dc=10,stakes="Synthetic task",public=True)
        roll=self.tx("character_check",**terms)
        self.assertEqual(roll["bonus"],1)
        self.tx("award_skill",skill="Medicine",difficulty="routine",source="a",reason="Meaningful fixture")
        self.assertEqual(c.sheet(self.db,"test")["skills"]["Medicine"]["rank_range"],(1,1))
        self.assertEqual(self.tx("character_check",**terms)["bonus"],1)
        self.assertEqual(self.db.execute("select count(*) from dice").fetchone()[0],2)

    def test_effective_modifiers_and_perk_dependencies(self):
        self.create(perks=[],stats=dict.fromkeys(ATTRIBUTES,0))
        self.tx("fixture_modifier",source="synthetic item",adjustment={"INT":8,"SPI":9,"AGI":5})
        s=c.sheet(self.db,"test")
        self.assertEqual((s["effective"]["INT"],s["maxima"]["mp"],s["arcane_capacity"],s["physical_defense"]),(8,48,10,15))
        self.assertEqual(s["resources"]["mp"],12)
        self.assertRaises(ValueError,self.tx,"buy_perk",entry=ref("perk"))
        self.tx("raise_attribute",attribute="INT",points=1)
        self.tx("buy_perk",entry=ref("perk"))
        self.assertRaises(ValueError,self.tx,"buy_perk",entry=ref("perk"))
        self.tx("fixture_modifier",source="synthetic item",adjustment={})
        self.assertEqual(c.sheet(self.db,"test")["effective"]["SPI"],0)

    def test_respec_quotes_preservation_and_encounter(self):
        original=self.create(gear=[])
        actor=c.load(self.db,"test")
        stats=dict.fromkeys(ATTRIBUTES,0)|{"INT":-2,"CHA":2}
        for plan,cost in [({"mode":"individual","remove":[ref("perk")]},5000),({"mode":"perks"},25),
                          ({"mode":"attributes","stats":actor["stats"]},50),({"mode":"complete","stats":stats},75)]:
            self.assertEqual(self.cli("respec-quote",json.dumps({"actor":"test","plan":plan}))["price_c"],cost)
        self.tx("encounter",active=True)
        self.assertRaises(ValueError,self.tx,"respec",plan={"mode":"perks"},accept_price_c=25)
        self.tx("encounter",active=False)
        plan={"mode":"complete","stats":stats}
        self.assertRaises(ValueError,self.tx,"respec",plan=plan,accept_price_c=25)
        self.tx("respec",plan=plan,accept_price_c=75)
        s=c.sheet(self.db,"test")
        self.assertEqual((s["copper"],s["perk_points"],s["perks"]),(4925,3,[]))
        for key in ("skills","spells","xp","profile","relationships","gear"):
            self.assertEqual(s[key],original[key])
        self.assertFalse(s["spellbook"][0]["natural_int_eligible"])

    def test_guard_dependent_perks_and_atomic_payment(self):
        perks=[r for r in content() if r["kind"]=="perk"]
        parent=perks[0]
        child={**copy.deepcopy(parent),"id":"fixture.child"}
        child["data"]["prerequisites"]=[ref("perk")]
        author.author_import(self.db,[child])
        self.create(perks=[ref("child"),ref("perk")])
        self.assertRaises(ValueError,self.tx,"respec",plan={"mode":"individual","remove":[ref("perk")]},accept_price_c=5000)
        self.assertRaises(ValueError,self.tx,"respec",plan={"mode":"individual","remove":[ref("child")]},accept_price_c=5000)
        self.assertEqual(c.load(self.db,"test")["copper"],4900)

    def test_rest_split_boundary_and_interrupt_training(self):
        self.create()
        for pool,n in [("hp",20),("mp",12),("sp",9)]:
            self.tx("spend_resource",pool=pool,amount=n,reason="Synthetic depletion")
        self.tx("rest",seconds=599,safe=True)
        self.assertEqual(c.load(self.db,"test")["resources"]["sp"],3)
        self.tx("rest",seconds=1,safe=True)
        self.tx("rest",seconds=3000,safe=True)
        self.assertEqual(c.load(self.db,"test")["resources"],{"hp":4,"mp":2,"sp":12})
        self.tx("rest",seconds=25200,safe=True)
        self.assertEqual(c.load(self.db,"test")["resources"],{"hp":16,"mp":12,"sp":12})
        rev=k.state(self.db)["revision"]
        k.transact(self.db,dict(id="queue",expected_revision=rev,actions=[dict(op="schedule",id="interrupt",due=28860,notice="Choose",public=True,decision=True)]))
        result=self.tx("train",skill="Arcane",source="study-1",method="study",reason="Synthetic",seconds=3600)
        self.assertTrue(result["decision_required"])
        self.assertEqual(c.load(self.db,"test")["skills"]["Arcane"]["earned_units"],60*3)
        self.assertRaises(ValueError,self.tx,"train",skill="Arcane",source="study-2",method="study",reason="Synthetic",seconds=3600)

    def test_unsettled_resource_edges_and_unkindled(self):
        s=self.create(aptitude="Unkindled",affinities=[],spells=[])
        self.assertIsNone(s["resources"]["mp"])
        self.assertRaises(ValueError,self.tx,"spend_resource",pool="mp",amount=1,reason="Synthetic")
        self.tx("fixture_modifier",source="synthetic",adjustment={"VIT":-2})
        self.assertEqual(c.load(self.db,"test")["resources"]["hp"],16)
        self.tx("fixture_modifier",source="synthetic",adjustment={})
        self.assertEqual(c.load(self.db,"test")["modifiers"],{})
        self.assertRaises(ValueError,self.tx,"spend_resource",pool="hp",amount=24,reason="M3 boundary")

    def test_migration_keeps_m1_and_rejects_wrong_input(self):
        import hashlib
        old=self.root/"old.sqlite"
        with sqlite3.connect(old) as conn:
            conn.executescript((ROOT/"engine/schema.sql").read_text())
            conn.execute("pragma application_id=1129072177")
            conn.execute("insert into state values(1,'staging',0,0,null,null,'test-original')")
        digest=hashlib.sha256(old.read_bytes()).digest()
        target=self.root/"new.sqlite"
        self.cli("migrate-m1",str(target),db=old)
        self.assertEqual(self.cli("status",db=target)["save_uid"],"test-original")
        self.assertEqual(hashlib.sha256(old.read_bytes()).digest(),digest)
        self.assertRaises(ValueError,c.migrate,old,target)
        self.assertRaises(ValueError,c.migrate,target,self.root/"wrong")

    def test_innate_minor_and_selective_randomization(self):
        records=content()
        minor=copy.deepcopy(next(r for r in records if r["kind"]=="spell"))
        minor.update(id="fixture.minor")
        minor["data"].update(tier=0,int_gate=-3,mp=0)
        origin=copy.deepcopy(next(r for r in records if r["kind"]=="origin"))
        origin["version"]=2
        origin["data"]["spells"].append(ref("minor"))
        origin["data"]["innate_minors"]=[ref("minor")]
        author.author_import(self.db,[origin,minor])
        doc={**draft(),"origin":{"id":"fixture.origin","version":2}}
        self.tx("edit_draft",changes=doc)
        result=self.tx("suggest_start",field="level")
        self.assertIn(result["suggestion"],[1,2,3,4])
        self.assertEqual(self.db.execute("select count(*) from dice").fetchone()[0],1)
        self.assertEqual(c.draft_view(self.db,"test")["document"],doc)
        self.tx("confirm_draft",draft_revision=1,confirm=True)
        self.assertIn(ref("minor"),c.load(self.db,"test")["spells"])

    def test_corrupt_saved_character_blocks_export(self):
        self.create()
        self.db.execute("update actor set document=json_set(document,'$.resources.hp',1000)")
        self.assertRaises(ValueError,portable.export,self.db,self.root/"invalid.zip")
        self.assertFalse((self.root/"invalid.zip").exists())

    def test_bonus_source_is_single_use_across_characters(self):
        self.create()
        for op in [dict(op="edit_draft",changes=draft()),dict(op="confirm_draft",draft_revision=3,confirm=True)]:
            rev=k.state(self.db)["revision"]
            k.transact(self.db,dict(id=f"two-{rev}",expected_revision=rev,actions=[{**op,"actor":"two"}]))
        self.tx("bonus_perk",category="insight",source="only-copy",points=1)
        rev=k.state(self.db)["revision"]
        with self.assertRaisesRegex(ValueError,"award source already used"):
            k.transact(self.db,dict(id="another",expected_revision=rev,actions=[dict(op="bonus_perk",actor="two",category="insight",source="only-copy",points=1)]))

    def test_individual_and_attribute_reassignment(self):
        self.create(gear=[])
        self.tx("respec",plan={"mode":"individual","remove":[ref("perk")]},accept_price_c=5000)
        s=c.sheet(self.db,"test")
        self.assertEqual((s["perk_points"],s["perks"],s["copper"]),(3,[],0))
        self.tx("buy_perk",entry=ref("perk"))
        self.assertEqual(c.sheet(self.db,"test")["perk_points"],2)

    def test_attribute_only_and_full_perk_reassignments(self):
        self.create()
        self.tx("respec",plan={"mode":"attributes","stats":dict.fromkeys(ATTRIBUTES,0)|{"INT":1,"STR":1}},accept_price_c=50)
        self.tx("respec",plan={"mode":"perks"},accept_price_c=25)
        s=c.sheet(self.db,"test")
        self.assertEqual((s["stats"]["STR"],s["perk_points"],s["copper"]),(1,3,4825))
        text=subprocess.check_output([sys.executable,str(ROOT/"caldris.py"),"--db",str(self.path),"--text","sheet","test"],text=True)
        self.assertIn("Level 1",text)
        self.assertIn("HP 24/24",text)
