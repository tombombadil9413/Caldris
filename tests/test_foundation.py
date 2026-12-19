import concurrent.futures
import copy
import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from engine import kernel as k, portable, author, resolution as rules, geography
from authoring.make_templates import examples

class Faces:
    def __init__(self,*faces): self.values=iter(faces)
    def randint(self,*args): return next(self.values)

def terms(**extra):
    return {"op":"check","kind":"skill","attribute":"AGI","proficiency":2,"attribute_modifier":1,"modifier":0,"dc":15,"public":True,"stakes":"Recognize the synthetic sample",**extra}

def observe(id="seen",scope="a",visible=True):
    return {"op":"observe","id":id,"scope":scope,"body":"Test observation "+id,"source":"Synthetic scene","certainty":"firsthand","public":visible}

class Foundation(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.path=self.root/"f.sqlite"
        k.init(self.path,True)
        self.db=k.connect(self.path)
        self.addCleanup(self.db.close)

    def tx(self,id,rev,*actions,rng=None):
        return k.transact(self.db,dict(id=id,expected_revision=rev,actions=list(actions)),rng)

    def test_degree_boundaries_and_naturals(self):
        for m,i in [(-12,0),(-10,0),(-9,1),(-5,1),(-4,2),(-1,2),(0,3),(4,3),(5,4),(9,4),(10,5)]:
            for face,shift in [(1,-1),(10,0),(20,1)]:
                self.assertEqual(rules.outcome(face,20+m,20,"skill")["degree"],rules.DEGREES[min(5,max(0,i+shift))])
        self.assertFalse(rules.outcome(20,20,22,"attack")["hit"])
        self.assertTrue(rules.outcome(1,15,15,"attack")["hit"])
        self.assertTrue(rules.outcome(20,22,22,"attack")["double_base_dice"])

    def test_dice_replay_and_audit(self):
        for i,(adv,dis,faces,chosen) in enumerate([(True,False,[2,16],16),(False,True,[2,16],2),(True,True,[8],8)]):
            a=terms(advantage=adv,disadvantage=dis)
            first=self.tx(str(i),i,a,rng=Faces(*faces))
            self.assertEqual(first["outcomes"][0]["selected"],chosen)
            self.assertEqual(first,self.tx(str(i),i,a,rng=Faces()))
            row=self.db.execute("select terms,result from dice where action=?",(str(i),)).fetchone()
            self.assertEqual(json.loads(row[0]),a)
            self.assertEqual(json.loads(row[1])["faces"],faces)
            self.assertRaises(ValueError,self.tx,str(i),i,terms(dc=40))

    def test_rollback_including_dice(self):
        self.assertRaises(sqlite3.IntegrityError,self.tx,"bad",0,terms(),observe(),observe(),rng=Faces(13))
        for table in ["observation","transaction_log","dice","scope_version"]:
            self.assertEqual(self.db.execute("select count(*) from "+table).fetchone()[0],0)
        self.assertEqual(k.state(self.db)["revision"],0)
        self.assertRaises(ValueError,self.tx,"stale",2,observe())

    def test_concurrent_retry(self):
        q=dict(id="one",expected_revision=0,actions=[terms()])
        def worker(_):
            db=k.connect(self.path)
            try: return k.transact(db,q)
            finally: db.close()
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            answers=list(pool.map(worker,range(10)))
        self.assertTrue(all(a==answers[0] for a in answers))
        self.assertEqual(self.db.execute("select count(*) from dice").fetchone()[0],1)

    def test_scope_cache_and_secrecy(self):
        out=self.tx("a",0,observe(),observe("secret","a",False),terms(public=False))
        self.assertEqual(out["outcomes"][-1],{"concealed":True})
        v=k.context(self.db,{"scope":"a"})
        self.assertEqual([x["id"] for x in v["observations"]],["seen"])
        self.tx("b",1,observe("side","b"))
        self.assertTrue(k.context(self.db,{"scope":"a","cached":v["cache"]})["unchanged"])
        self.assertEqual(len(k.context(self.db,{"scope":"a","audience":"dm"})["observations"]),2)
        self.tx("c",2,observe("more"))
        self.assertNotIn("unchanged",k.context(self.db,{"scope":"a","cached":v["cache"]}))

    def test_scheduled_skip_and_decision(self):
        def event(id,due,decision=False,public=True):
            return dict(op="schedule",id=id,due=due,notice="Synthetic "+id,decision=decision,public=public)
        self.tx("prepare",0,event("quiet",6,public=False),event("choose",60,True),event("later",61))
        skip=dict(op="advance",seconds=86400*6)
        result=self.tx("skip",1,skip)["outcomes"][0]
        self.assertEqual(result["seconds"],60)
        self.assertEqual([e["id"] for e in result["notices"]],["choose"])
        self.assertRaises(ValueError,self.tx,"no",2,skip)
        self.tx("answer",2,dict(op="answer",id="choose",choice="Stay"),skip)
        self.assertEqual(self.db.execute("select sum(resolved) from scheduled").fetchone()[0],3)
        self.assertEqual(k.state(self.db)["seconds"],60+86400*6)

    def test_authoring_revision_and_map(self):
        pack=examples()
        author.author_import(self.db,pack)
        author.author_import(self.db,pack)
        self.assertEqual(self.db.execute("select count(*) from content").fetchone()[0],len(pack))
        q={"routes":[dict(id="fixture.route",version=1)],"from":"fixture.place","to":"fixture.place-b","mode":"walk"}
        self.assertEqual(geography.preview(self.db,q)["distance_m"],2000)
        self.assertEqual(geography.preview(self.db,{**q,"mode":"ship"})["route"],[])
        self.assertIn("<svg",geography.preview(self.db,q)["svg"])
        a=copy.deepcopy(pack[0]);a["data"]["currents"]=["Ninth"]
        self.assertRaises(ValueError,author.author_import,self.db,[a])
        a=copy.deepcopy(pack[0]);a["name"]="Changed"
        self.assertRaises(ValueError,author.author_import,self.db,[a])
        a["version"]=2
        b=copy.deepcopy(a);b["id"]="fixture.bad";b["version"]=1;b["dependencies"]=[{"id":"missing","version":1}]
        self.assertRaises(ValueError,author.author_import,self.db,[a,b])
        self.assertEqual(k.lookup(self.db,a["id"])["version"],1)
        author.author_import(self.db,[a])
        self.assertEqual(k.lookup(self.db,a["id"],1),pack[0])
        self.assertEqual(k.lookup(self.db,a["id"]),a)

    def test_snapshot_is_portable_and_rejects_corruption(self):
        self.tx("one",0,terms())
        q=self.root/"save.zip"
        receipt=portable.export(self.db,q)
        self.assertEqual(receipt["sha256"],portable.sha(q.read_bytes()))
        self.assertRaises(ValueError,portable.export,self.db,q)
        dest=self.root/"fresh"
        portable.restore(q,dest)
        status=json.loads(subprocess.check_output([sys.executable,str(dest/"caldris.py"),"--db",str(dest/"state.sqlite"),"status"],cwd=self.root))
        self.assertEqual(status,k.state(self.db))
        db=k.connect(dest/"state.sqlite")
        try:
            self.assertEqual(k.transact(db,dict(id="one",expected_revision=0,actions=[terms()]),rng=Faces()),self.tx("one",0,terms(),rng=Faces()))
        finally: db.close()
        with ZipFile(q) as src,ZipFile(self.root/"bad.zip","w") as dst:
            for n in src.namelist(): dst.writestr(n,b"changed" if n=="resume.json" else src.read(n))
        self.assertRaises(ValueError,portable.restore,self.root/"bad.zip",self.root/"absent")
        self.assertFalse((self.root/"absent").exists())

    def test_staging_guard(self):
        path=self.root/"blank"
        k.init(path)
        db=k.connect(path)
        try:
            self.assertRaises(ValueError,k.transact,db,dict(id="blocked",expected_revision=0,actions=[terms()]))
            self.assertEqual(k.state(db)["revision"],0)
        finally: db.close()

    def test_approved_formula_previews(self):
        stats={a:0 for a in rules.ATTRIBUTES}
        for level in range(1,31):
            self.assertEqual(rules.preview(stats,250*level*(level-1),0)["level"],level)
        for i,t in enumerate(rules.SKILL_THRESHOLDS):
            self.assertEqual(rules.preview(stats,0,t)["sxp_rank"],i)
        for v in range(-3,8):
            p=rules.preview(dict.fromkeys(stats,v),0,0)
            self.assertEqual(p["hp_max"],max(8,24+4*v))
            self.assertEqual(p["kindled_mp_max"],max(0,12+4*v))
            self.assertEqual(p["sp_max"],max(3,12+3*v))
            self.assertEqual(p["base_arcane_capacity"],max(2,10+3*v))

    def test_generic_dice_and_stale_retry(self):
        a={"op":"dice","count":2,"sides":8,"flat":4,"reason":"Synthetic healing magnitude","public":True}
        r=self.tx("heal",0,a,rng=Faces(3,7))
        self.assertEqual(r["outcomes"][0]["total"],14)
        self.assertEqual(r,self.tx("heal",0,a,rng=Faces()))

    def test_creation_budget_amendment(self):
        base=dict(level=1,stats=dict.fromkeys(rules.ATTRIBUTES,0),aptitude="Unkindled",affinities=[],skill_ranks={"Medicine":3},spent_c=100)
        for level in range(1,5):
            v=rules.creation_budget(**dict(base,level=level))
            self.assertEqual((v["perk_points_available"],v["remaining_copper"],v["skill_points_remaining"]),(level+2,4900,6))
        self.assertRaises(ValueError,rules.creation_budget,**dict(base,skill_ranks={"Arcane":1}))
        self.assertRaises(ValueError,rules.creation_budget,**dict(base,spent_c=5001))
        for aff,pts in [(["Arcane"],4),(["Storm","Frost"],2)]:
            v=rules.creation_budget(**dict(base,aptitude="Kindled",affinities=aff))
            self.assertEqual(v["spell_points_available"],pts)

    def test_due_batches_across_page_boundary(self):
        for group in range(3):
            self.tx(f"queue-{group}",group,*[
                dict(op="schedule",id=f"event-{group}-{i:02}",due=100,
                     notice="Synthetic",decision=False,public=True) for i in range(50)])
        result=self.tx("skip",3,dict(op="advance",seconds=100))["outcomes"][0]
        self.assertEqual(len({e["id"] for e in result["notices"]}),150)
        self.assertTrue(all(e["at"]==100 for e in result["notices"]))
        self.assertEqual(len(self.tx("again",4,dict(op="advance",seconds=0))["outcomes"][0]["notices"]),0)

    def test_manifest_identity_and_unavailable_storage(self):
        path=self.root/"ok.zip"
        portable.export(self.db,path)
        with ZipFile(path) as src, ZipFile(self.root/"changed.zip","w") as dst:
            for name in src.namelist():
                data=src.read(name)
                if name=="manifest.json":
                    data=json.dumps({**json.loads(data),"save_uid":"different"}).encode()
                dst.writestr(name,data)
        self.assertRaises(ValueError,portable.restore,self.root/"changed.zip",self.root/"restored")
        self.assertRaises(OSError,portable.export,self.db,self.root/"missing"/"out.zip")
        self.assertEqual(k.state(self.db)["revision"],0)
