import json
import subprocess
import sys
from engine import scope, atlas, characters, kernel, portable, stories, world, catalogue_integration
from test_m5 import Fixture, ROOT


def pack():
    return json.loads((ROOT/"authoring/m6/synthetic.json").read_text())


class Contracts(Fixture):
    def test_schema_and_standalone_cli(self):
        path = ROOT/"authoring/m6"
        self.assertEqual(json.loads((path/"world.schema.json").read_text()),world.SCHEMA)
        report = json.loads(subprocess.check_output([sys.executable,str(ROOT/"caldris.py"),
                                                    "world-check","@"+str(path/"synthetic.json")],cwd=self.root))
        self.assertFalse(report["campaign_active"])
        self.assertEqual([sum(report["tranches"][k]["target"]) for k in ("world","character","adaptive")],[33,16,17])
        for secret in ("hidden","truth","motive","meeting"):
            self.assertNotIn(secret,kernel.encode(report))

    def test_invalid_world_is_atomic(self):
        for k,field,value in [("route","distance_m",0),("route","origin","missing"),("route","modes",["fly"]),
                              ("route","geometry",[[0,0],[1,1]]),("npc","ancestry","new"),
                              ("quest","review",{}),("quest","tier",True),("calendar","day_seconds",123),
                              ("region","parent","area"),("history","year",1),("milestone","scope","q"),
                              ("quest","dependencies",[dict(quest="q",ending="end")]),
                              ("quest","deadline",dict(kind="fixed",at=20,ending="missing"))]:
            with self.subTest(k=k,field=field),self.assertRaises(ValueError):
                x = pack()
                x[k][0][field] = value
                world.install(self.db,x)
        x = pack()
        x["stage"] = "draft"
        world.validate(x)
        with self.assertRaises(ValueError):
            world.install(self.db,x)
        self.assertFalse(self.db.execute("SELECT 1 FROM edition").fetchone())

    def test_append_only_editions_baseline_continuation_and_fork(self):
        x = pack()
        world.install(self.db,x)
        self.dm("local_change",id="a",feature="door",value="opened",basis="test")
        self.dm("deadline",id="q")
        self.advance(10)
        x["revision"] += 1
        x["quest"].append(dict(x["quest"][0],id="new",tranche="adaptive",checkpoint="Test change"))
        world.install(self.db,x,expected=scope.guard(self.db))
        world.install(self.db,x)
        x["revision"] += 1
        x["quest"][0]["truth"] = "retcon"
        with self.assertRaises(ValueError):
            world.install(self.db,x,expected=scope.guard(self.db))
        uid = kernel.state(self.db)["save_uid"]
        for edition in (1,None):
            dest = self.root/str(edition)
            state = world.branch(self.db,dest,edition)
            self.assertNotEqual(state["save_uid"],uid)
            db = kernel.connect(dest)
            self.addCleanup(db.close)
            self.assertEqual(state["seconds"],0 if edition else 10)
            self.assertEqual(len(stories.context(db,"a")["features"]),0 if edition else 1)
            self.assertEqual(db.execute("SELECT count(*) FROM arc").fetchone()[0],1 if edition else 2)
            self.assertEqual(db.execute("SELECT count(*) FROM actor").fetchone()[0],0 if edition else 1)
        self.restore()
        self.assertEqual(kernel.state(self.db)["save_uid"],uid)

    def advance(self,seconds):
        return self.tx("advance",actor=None,public=None,seconds=seconds)

    def test_directed_travel_weather_and_calendar(self):
        x = pack()
        x["route"][0].update(terrain="forest",modes=list(world.SPEED)+list(world.VESSELS))
        world.install(self.db,x)
        self.dm("locate_fixture",actor="pc",place="a")
        for mode,speed in world.SPEED.items():
            result = atlas.plan(self.db,"pc","ab",mode)
            self.assertEqual(result["seconds"],(30*86400*100+speed*70-1)//(speed*70))
        self.dm("local_change",id="area",feature="weather",value=50,until=86400,basis="Test")
        with self.assertRaises(ValueError):
            atlas.plan(self.db,"pc","ab","walk")
        with self.assertRaises(ValueError):
            atlas.plan(self.db,"pc","ab","river",50,101)
        self.assertGreater(atlas.plan(self.db,"pc","ab","river",50,75)["seconds"],0)
        self.advance(86400)
        self.assertEqual(atlas.calendar(self.db,"clock")["festivals"],["F1"])
        result = self.dm("travel",actor="pc",route="ab",mode="walk",pace="accelerated")
        self.assertTrue(result["arrived"])
        self.assertEqual(self.worker()["place"]["id"],"b")
        with self.assertRaises(ValueError):
            self.dm("travel",actor="pc",route="ab",mode="walk")
        self.restore()

    def test_map_escaping_and_observer_scope(self):
        x = pack()
        x["place"][0]["name"] = "<test&>"
        x["route"][0]["direction"] = "both"
        world.install(self.db,x)
        self.dm("locate_fixture",actor="pc",place="a")
        for key in ("grid","a"):
            self.dm("discover",viewer="pc",id=key,degree="surveyed",basis="map")
        items=["area","a","b","ab"]
        svg = atlas.render(self.db,"grid",items,"pc")
        self.assertIn("&lt;test&amp;&gt;",svg)
        self.assertNotIn("Test b",svg)
        self.assertNotIn("polyline",svg)
        self.assertEqual(atlas.routes(self.db,"a","pc"),[])
        for key in ("ab","b"):
            self.dm("discover",viewer="pc",id=key,degree="documented",basis="map",facts=["connection","geometry"] if key=="ab" else ["name","point"])
        self.assertEqual(atlas.routes(self.db,"b","pc")[0]["destination"],"a")
        self.assertIn("polyline",atlas.render(self.db,"grid",items,"pc"))
        with self.assertRaises(ValueError):
            atlas.plan(self.db,"pc","ab","walk",pace="established")

    def test_interruption_order_secrecy_and_resume(self):
        world.install(self.db,pack())
        self.dm("locate_fixture",actor="pc",place="a")
        self.dm("deadline",id="q")
        self.dm("milestone",id="meeting",basis="test",prompt="Pause here")
        self.assertEqual(stories.arc(self.db,"q")["status"],"dormant")
        result = self.dm("travel",actor="pc",route="ab",mode="walk")
        self.assertFalse(result["arrived"])
        self.assertTrue(result["decision_required"])
        self.assertEqual(result["seconds"],60)
        self.assertEqual(stories.arc(self.db,"q")["ending"],"late")
        self.assertEqual(self.worker()["place"]["id"],"a")
        self.assertEqual(stories.journal(self.db,"pc"),[])
        self.assertNotIn("hidden",kernel.encode(result))
        self.assertNotIn("meeting",kernel.encode(result))
        self.restore()
        self.tx("answer",actor=None,public=None,id=result["notices"][0]["id"],choice="Proceed")
        self.dm("resume_travel",actor="pc",generation=1,basis="continue")
        self.advance(86340)
        self.assertEqual(self.worker()["place"]["id"],"b")
        portable.validate(self.db)

    def test_background_actor_and_canon_corruption(self):
        world.install(self.db,pack())
        self.make("npc")
        self.dm("locate_fixture",actor="npc",place="a")
        self.dm("travel",actor="npc",route="ab",mode="walk",background=True)
        self.assertEqual(kernel.state(self.db)["seconds"],0)
        self.advance(86400)
        self.assertEqual(self.worker("npc")["place"]["id"],"b")
        portable.validate(self.db)
        self.db.execute("DELETE FROM edge")
        with self.assertRaises(ValueError):
            portable.validate(self.db)

    def test_dependencies_independent_stages_and_journal(self):
        x = pack()
        x["quest"].append(dict(x["quest"][0],id="other",dependencies=[dict(quest="q",ending="end")]))
        world.install(self.db,x)
        self.dm("story",id="other",transition="develop",stage="phase",basis="independent event")
        self.assertEqual(stories.arc(self.db,"other")["status"],"dormant")
        self.dm("story",id="other",transition="discover",basis="observed")
        for choice in (True,False):
            with self.assertRaises(ValueError):
                self.dm("story",id="other",transition="accept",participates=choice,basis="test")
        self.dm("story",id="q",transition="resolve",ending="end",basis="independent resolution")
        self.dm("story",id="other",transition="accept",participates=True,basis="choice")
        self.dm("story",id="other",transition="develop",stage="phase",basis="test")
        self.assertEqual(stories.arc(self.db,"other")["status"],"developing")
        with self.assertRaises(ValueError):
            self.dm("journal_entry",viewer="pc",id="other",observed="Test",basis="test",known_deadline=59)
        self.dm("journal_entry",viewer="pc",id="other",observed="Test",basis="test",known_deadline=60,clue="signal")
        self.advance(60)
        self.assertEqual(stories.arc(self.db,"other")["ending"],"late")
        self.assertEqual(stories.journal(self.db,"pc"),[dict(seq=1,at=0,observed="Test",known_due=60)])
        self.restore()

    def test_deadline_conventions(self):
        x = pack()
        for rule in ("none","flexible","conditional","immediate"):
            spec = dict(kind=rule)
            if rule != "none":
                spec.update(ending="late")
            if rule in ("flexible","conditional"):
                spec.update(condition="Test")
            x["quest"].append(dict(x["quest"][0],id=rule,deadline=spec))
        world.install(self.db,x)
        for rule in ("none","flexible","conditional"):
            with self.assertRaises(ValueError):
                self.dm("deadline",id=rule)
        for rule in ("flexible","conditional"):
            self.dm("deadline",id=rule,condition="test occurred")
        self.dm("deadline",id="immediate")
        self.assertEqual(self.db.execute("SELECT count(*) FROM arc WHERE ending='late'").fetchone()[0],3)
        portable.validate(self.db)

    def test_original_catalogue_population(self):
        portable.restore(ROOT/"checkpoint/Caldris-6.0-master-M5-staging.zip",self.root/"old")
        characters.migrate(self.root/"old/state.sqlite",self.root/"new",6)
        db = kernel.connect(self.root/"new")
        self.addCleanup(db.close)
        original = set(map(tuple,db.execute("SELECT * FROM content")))
        self.assertEqual(len(original),1316)
        catalogue_integration.import_population(db,ROOT/"review/Caldris-Final-Catalogue-Additions-v0.1.zip")
        self.assertTrue(original <= set(map(tuple,db.execute("SELECT * FROM content"))))
        self.assertEqual(db.execute("SELECT count(*) FROM head").fetchone()[0],1420)
        self.assertEqual(portable.validate(db)["mode"],"staging")
        db.execute("UPDATE content SET body=json_set(body,'$.data.traits[0]','fake') WHERE id='ancestry.human'")
        with self.assertRaises(ValueError):
            portable.validate(db)


    def test_introduce_only_selected_npc(self):
        from engine import social
        world.install(self.db,pack())
        self.assertFalse(self.db.execute("SELECT 1 FROM persona").fetchone())
        self.dm("introduce",id="n")
        self.assertEqual(social.dm_context(self.db,dict(observer="n"))["profile"]["secrets"],"hidden-secret")
        self.assertEqual(social.relationships(self.db,"pc")["observations"],[])
        self.restore()
