"""Schema 8 review probes. Only synthetic data is installed."""
import json
from fractions import Fraction
from test_m3 import HARM
from test_m4 import draft, ref
from test_m5 import Fixture
from test_m6 import pack
from engine import (accounts, adjudication, atlas, author, commerce, encounter, equipment,
                    kernel, portable, scope, social, stories, world)


def ready():
    x=pack()
    x["route"][0]["direction"]="both"
    x["calendar"][0].update(weekdays=["A","B","C"],anchor=dict(year=9,month=1,day=30,second=86399,weekday=2))
    x["quest"][0]["deadline"]["trigger"]="absolute"
    x["milestone"][0].update(trigger="absolute",effect=dict(kind="private"),scope="b")
    return x


def origin(db):
    data=kernel.lookup(db,"fixture.origin")
    data.update(version=2)
    data["data"].update(places=[dict(id="a",version=1)],spells=[])
    return data


class Review(Fixture):
    def tick(self,n):
        return self.tx("advance",actor=None,public=None,seconds=n)

    def third(self):
        self.make("employee")
        self.dm("open_account",id="staff",owner="employee",kind="personal",region="port",policy="Fixture")

    def settle(self,**terms):
        pending=self.db.execute("SELECT id FROM pending ORDER BY at,id LIMIT 1").fetchone()[0]
        guard=scope.guard(self.db)
        req=dict(id="settle-"+str(guard["revision"]),expected_revision=guard["revision"],guard=guard,
                 actions=[dict(op="settle_pending",id=pending,basis="reviewed",guard=guard,**terms)])
        with self.assertRaises(ValueError):
            kernel.transact(self.db,req)
        result=kernel.transact(self.db,req,dm=True)
        self.assertEqual(kernel.transact(self.db,req,dm=True),result)
        return result

    def test_receipts_fund_payments_before_default(self):
        self.books(200)
        self.third()
        for i,key in enumerate(("wages","renamed")):
            at=60*(i+1)
            legs=[self.contract(id="in"+key,amount=100,category="service",periods=1,due=at),
                  self.contract(id=key,debit="bank",credit="staff",amount=100,category="wages",periods=1,due=at)]
            self.batch(*(legs if i else reversed(legs)))
            self.assertFalse(self.tick(60)["decision_required"])
            self.assertEqual(int(accounts.account(self.db,"staff")["balance"]),100*(i+1))
        self.assertEqual([r[0] for r in self.db.execute("SELECT source FROM posting WHERE at>0 ORDER BY seq")],
                         ["inwages","wages","inrenamed","renamed"])
        self.restore()

    def test_competing_payments_durable_private_order(self):
        self.books(100)
        self.third()
        self.batch(self.contract(id="one",periods=1,amount=80),self.contract(id="two",credit="staff",periods=1,amount=80))
        result=self.tick(60)
        self.assertEqual(result["seconds"],10)
        self.assertNotIn("staff",kernel.encode(result))
        self.assertEqual(int(accounts.account(self.db,"workshop")["balance"]),100)
        self.restore()
        with self.assertRaises(ValueError):
            self.tick(1)
        with self.assertRaises(ValueError):
            self.settle(order=["one","one"])
        self.settle(order=["two","one"])
        self.assertEqual(int(accounts.account(self.db,"staff")["balance"]),80)
        self.assertEqual(int(accounts.account(self.db,"bank")["balance"]),0)
        self.assertEqual(self.db.execute("SELECT status FROM obligation WHERE id='one'").fetchone()[0],"default")
        portable.validate(self.db)

    def test_explicit_priority_and_circular_promises(self):
        self.books(50)
        self.third()
        self.batch(self.contract(id="a",amount=50,periods=1,priority=5),self.contract(id="z",credit="staff",amount=50,periods=1,priority=1))
        notice=self.tick(10)
        self.assertEqual(int(accounts.account(self.db,"staff")["balance"]),50)
        self.tx("answer",actor=None,public=None,id=notice["notices"][0]["id"],choice="ack")
        self.batch(self.contract(id="out",due=20,periods=1),self.contract(id="back",due=20,debit="bank",credit="workshop",periods=1))
        self.tick(10)
        self.assertEqual(self.db.execute("SELECT count(*) FROM obligation WHERE status='default'").fetchone()[0],3)
        portable.validate(self.db)

    def test_exact_damage_and_immunity(self):
        def part(k,n,*traits):
            return dict(type=k,raw=n,armor=True,traits=list(traits))
        parts=[part("a",1,"resistant"),part("b",1,"vulnerable"),part("c",500,"immune")]
        for dr in range(4):
            exact=adjudication.mitigation(parts,dr,0)
            self.assertEqual(exact,list(reversed(adjudication.mitigation(parts[::-1],dr,0))))
            self.assertEqual(exact[-1],0)
            self.assertEqual(int(sum(exact)),max(0,2-dr))
        self.assertEqual(adjudication.mitigation(parts,1,0)[:2],[Fraction(1,4),Fraction(3,4)])
        self.assertEqual(adjudication.mitigation(parts,2,1),adjudication.mitigation(parts,1,0))
        self.make("npc")
        action=dict(target="npc",reason="test",category="traumatic",harm=HARM)
        hit=dict(type="physical",count=0,sides=4,flat=1,armor=True,traits=["resistant"])
        self.assertEqual(self.tx("trauma",**action,components=[hit,hit])["damage"],1)
        self.assertEqual(sum(self.tx("trauma",**action,components=[hit])["damage"] for _ in range(2)),0)

    def test_equipped_armor_applied_once(self):
        self.make("npc")
        armor=kernel.lookup(self.db,"fixture.armor")
        armor["version"]=2
        armor["data"].update(min_str=0,dr=3)
        author.author_import(self.db,[armor])
        actor=self.worker("npc")
        actor["gear"].append(dict(entry=dict(id="fixture.armor",version=2),count=1,location="torso"))
        actor["carried_g"]=equipment.mass(self.db,actor)
        encounter.save(self.db,"npc",actor)
        raw=dict(count=0,sides=4,flat=4)
        for dr in (0,3):
            for terms in (raw,dict(components=[dict(raw,type="physical",armor=True,traits=[])])):
                self.assertEqual(self.tx("trauma",target="npc",category="traumatic",reason="test",harm=dict(HARM,dr=dr),**terms)["damage"],1)
        self.restore()

    def test_combined_identity_and_baseline(self):
        x=ready()
        o=origin(self.db)
        for k,v in (("missing",1),("a",2),("n",1)):
            o["data"]["places"]=[dict(id=k,version=v)]
            with self.assertRaises(ValueError):
                world.install(self.db,x,catalogue=[o])
            self.assertFalse(self.db.execute("SELECT 1 FROM canon").fetchone())
        world.install(self.db,x,catalogue=[origin(self.db)])
        with self.assertRaises(ValueError):
            author.author_import(self.db,[dict(kernel.lookup(self.db,"fixture.place"),id="a")])
        stamp=scope.guard(self.db)
        info=dict(edition=1,review=x["review"],origins=[dict(id="fixture.origin",version=2)],
                  manifest=scope.digest(json.loads(self.db.execute("SELECT manifest FROM baseline").fetchone()[0])))
        self.assertTrue(scope.readiness(self.db,info)["ready"])
        with self.assertRaises(ValueError):
            scope.readiness(self.db,dict(info,manifest="stale"))
        material=kernel.lookup(self.db,"fixture.material")
        material["version"]=2
        material["data"]["price_c"]=99
        author.author_import(self.db,[material])
        x.update(revision=2)
        with self.assertRaises(ValueError):
            world.install(self.db,x,expected=stamp)
        world.install(self.db,x,expected=scope.guard(self.db))
        for rev in (1,2):
            target=self.root/str(rev)
            world.branch(self.db,target,rev)
            other=kernel.connect(target)
            self.addCleanup(other.close)
            self.assertEqual(kernel.lookup(other,"fixture.material")["version"],rev)
            self.assertEqual(other.execute("SELECT count(*) FROM occurrence").fetchone()[0],1)
        self.restore()

    def test_calendar_containment_and_conditional_commitment(self):
        x=ready()
        x["place"][1].update(parent="a",category="building")
        x["place"][0]["parent"]="b"
        with self.assertRaises(ValueError):
            world.validate(x)
        del x["place"][0]["parent"]
        x["quest"][0]["deadline"]=dict(kind="relative",trigger="acceptance",duration=5,ending="late")
        x["milestone"][0].update(trigger="conditional",at=1,effect=dict(kind="feature",feature="access",value="closed"))
        world.install(self.db,x)
        self.dm("story",id="q",transition="discover",basis="test")
        self.tick(86401)
        self.assertEqual(atlas.calendar(self.db,"clock"),dict(year=10,month="M1",day=2,season="S1",seconds=0,weekday="A",festivals=["F1"]))
        self.assertIsNone(stories.arc(self.db,"q")["due"])
        self.assertTrue(atlas.accessible(self.db,"b"))
        self.dm("trigger_milestone",id="meeting",basis="test")
        self.assertFalse(atlas.accessible(self.db,"b"))
        self.dm("story",id="q",transition="accept",basis="test",participates=True)
        self.restore()
        self.tick(5)
        self.assertEqual(stories.arc(self.db,"q")["ending"],"late")
        portable.validate(self.db)

    def test_before_decision_idempotence_dependency_and_past(self):
        x=ready()
        m=x["milestone"][0]
        m.update(id="z",effect=dict(kind="feature",feature="access",value="closed"))
        x["milestone"].append(dict(m,id="early",after=["z"],effect=dict(kind="feature",feature="access",value="open")))
        m["after"]=["early"]
        with self.assertRaises(ValueError):
            world.validate(x)
        del m["after"]
        world.install(self.db,x)
        world.install(self.db,x)
        self.tx("schedule",actor=None,id="aaa",due=60,notice="pause",decision=True)
        self.assertTrue(self.tick(61)["decision_required"])
        self.assertEqual([r[0] for r in self.db.execute("SELECT json_extract(terms,'$.id') FROM occurrence ORDER BY id")],["early","z"])
        self.assertTrue(atlas.accessible(self.db,"b"))
        self.tx("answer",actor=None,public=None,id="aaa",choice="test")
        self.tick(10)
        x["revision"]=2
        x["milestone"].append(dict(m,id="past",at=9,effect=dict(kind="private")))
        with self.assertRaises(ValueError):
            world.install(self.db,x,expected=scope.guard(self.db))
        x["milestone"][-1]["past"]="adjudicate"
        world.install(self.db,x,expected=scope.guard(self.db))
        self.settle(effect=dict(feature="access",value="closed"))
        self.assertEqual(tuple(self.db.execute("SELECT at,settled FROM occurrence WHERE id='past'").fetchone()),(9,70))
        self.restore()

    def test_disclosure_filtered_paging_rollback_and_rebuild(self):
        x=pack()
        x["route"]+=[dict(x["route"][0],id=k) for k in ("hidden","z")]
        world.install(self.db,x)
        self.dm("locate_fixture",actor="pc",place="a")
        def grant(k,*facts):
            self.dm("discover",viewer="pc",id=k,degree="documented",basis="chart",facts=list(facts))
        for k in ("b","ab","grid"):
            self.dm("discover",viewer="pc",id=k,degree="rumored",basis="rumor")
        for layer in ("grid","unknown"):
            with self.assertRaisesRegex(ValueError,"no visible geometry"):
                atlas.render(self.db,layer,["a","b","ab"],"pc")
        self.assertFalse(atlas.routes(self.db,"a","pc"))
        grant("ab","connection")
        grant("z","connection")
        page=atlas.route_page(self.db,"a","pc",limit=1)
        self.assertNotIn("distance_m",page["routes"][0])
        self.assertNotIn("hidden",kernel.encode(page))
        self.assertEqual(atlas.route_page(self.db,"a","pc",after=page["next"],limit=1)["routes"][0]["id"],"z")
        with self.assertRaises(ValueError):
            self.batch(dict(op="discover",viewer="pc",id="hidden",degree="surveyed",basis="chart"),
                       dict(op="discover",viewer="pc",id="missing",degree="documented",basis="invalid"))
        self.assertEqual(page,atlas.route_page(self.db,"a","pc",limit=1))
        grant("ab","distance")
        self.assertEqual(atlas.routes(self.db,"a","pc")[0]["distance_m"],30000)
        with self.assertRaises(ValueError):
            atlas.route_page(self.db,"a","pc",after=page["next"],limit=1)
        self.db.execute("DELETE FROM exits")
        with self.assertRaises(ValueError):
            portable.validate(self.db)
        atlas.rebuild(self.db)
        portable.validate(self.db)

    def test_divergent_restore_and_overlay(self):
        world.install(self.db,pack())
        self.dm("introduce",id="n")
        self.dm("introduce",id="n")
        self.assertEqual(self.db.execute("SELECT count(*) FROM persona").fetchone()[0],1)
        ctx=social.dm_context(self.db,dict(observer="n"))
        self.assertIsNone(ctx["presence"])
        self.assertEqual(ctx["beliefs"][0]["certainty"],"reported")
        self.dm("attend",id="n",place="a",basis="test")
        self.dm("milestone",id="meeting",basis="test")
        self.assertTrue(social.dm_context(self.db,dict(observer="n",cached=ctx["cache"]))["agenda"])
        portable.export(self.db,self.root/"base.zip")
        for i,value in enumerate(("accepted","refused")):
            if i:
                portable.restore(self.root/"base.zip",self.root/"again")
                self.db=kernel.connect(self.root/"again/state.sqlite")
                self.addCleanup(self.db.close)
            self.dm("persona",id="n",profile=dict(voice=value,secrets=None))
            self.tx("observe",actor=None,scope="a",id="mark",body=value,source="test",certainty="firsthand")
            dm=social.dm_context(self.db,dict(observer="n",cached=private if i else None))
            public=kernel.context(self.db,dict(scope="a",cached=player if i else None))
            self.assertEqual(dm["profile"]["voice"],value)
            self.assertIsNone(dm["profile"]["secrets"])
            self.assertEqual(public["observations"][0]["body"],value)
            private,player=dm["cache"],public["cache"]
            portable.validate(self.db)


    def test_ward_typed_and_scalar(self):
        self.make("npc")
        self.db.execute("INSERT INTO scheduled VALUES('ward',100,'private',0,0,0)")
        self.db.execute("INSERT INTO effect VALUES('ward','pc','npc','fixture.spell',1,'ward:physical',3,0,'ward')")
        raw=dict(count=0,sides=4,flat=5)
        for terms in (raw,dict(components=[dict(raw,type="physical",armor=True,traits=[])])):
            self.assertEqual(self.tx("trauma",target="npc",category="traumatic",reason="test",harm=HARM,**terms)["damage"],2)
        self.tick(100)
        self.assertEqual(self.tx("trauma",target="npc",category="traumatic",reason="test",harm=HARM,**raw)["damage"],5)

    def test_same_instant_incapacity_before_arrival(self):
        from test_m41_directive import Capacity
        x=pack()
        x["route"][0]["distance_m"]=208
        world.install(self.db,x)
        self.dm("locate_fixture",actor="pc",place="a")
        Capacity.setup_bands(self)
        Capacity.equip(self,2,[20])
        Capacity.equip(self,3,[20])
        self.tick(600-atlas.plan(self.db,"pc","ab","walk")["seconds"])
        self.dm("travel",actor="pc",route="ab",mode="walk",background=True)
        event=self.db.execute("SELECT event FROM journey").fetchone()[0]
        self.tx("advance",actor=None,public=None,seconds=600-kernel.state(self.db)["seconds"],faces=[1,6,6,6,6,1])
        self.assertEqual(self.worker()["life"],"dying")
        self.assertEqual(atlas.presence(self.db,"pc")["status"],"paused")
        self.restore()
        stories.due(self.db,event)
        self.tick(18)
        self.assertEqual(self.worker()["life"],"dead")
        self.assertEqual(atlas.presence(self.db,"pc")["kind"],"travel")
        portable.validate(self.db)

    def test_bounded_continuation_restore(self):
        self.db.executemany("INSERT INTO scheduled VALUES(?,1,'index',0,0,0)",[(f"t{i}",) for i in range(300)])
        self.assertEqual(self.tick(5)["seconds"],1)
        self.assertEqual(self.db.execute("SELECT count(*) FROM scheduled WHERE resolved=0").fetchone()[0],44)
        self.restore()
        self.settle()
        self.assertFalse(self.db.execute("SELECT 1 FROM scheduled WHERE resolved=0").fetchone())
        self.assertEqual(self.tick(4)["seconds"],5)

    def test_integration_private_interruption(self):
        # Use an edition origin for both actual actors, with no duplicate geography.
        x=ready()
        x["route"][0]["distance_m"]=100
        world.install(self.db,x,catalogue=[origin(self.db)])
        for name in ("hero","seller"):
            doc=dict(draft(),origin=dict(id="fixture.origin",version=2),place=dict(id="a",version=1),spells=[],
                     relationships=[dict(npc=dict(id="n",version=1),connection="known")],
                     gear=[dict(entry=ref("equipment"),count=1),dict(entry=ref("material"),count=15)])
            self.tx("edit_draft",actor=name,changes=doc,public=None)
            self.tx("confirm_draft",actor=name,draft_revision=kernel.state(self.db)["revision"],confirm=True,public=None)
        self.dm("introduce",id="n",sheet="seller")
        self.assertEqual(scope.context(self.db,"hero")["people"][0]["id"],"n")
        self.assertFalse(self.db.execute("SELECT 1 FROM content WHERE id IN ('a','b','n')").fetchone())
        for name,key in (("hero","workshop"),("seller","bank")):
            self.dm("open_account",id=key,owner=name,kind="business",region="port",policy="test")
        self.third()
        self.tx("deposit",actor="hero",public=None,account="workshop",amount=100)
        self.dm("register_property",id="shop",owner="seller",kind="commercial",place=dict(id="a",version=1))
        self.dm("lease_property",id="shop",owner="seller",tenant="hero",
                contract=self.contract(id="rent",amount=100,periods=1,due=60))
        self.batch(self.contract(id="wages",debit="bank",credit="staff",category="wages",amount=100,periods=1,due=60))
        self.offer(merchant="seller")
        query=dict(self.trade(),actor="hero",buyer="hero",seller="seller")
        price=commerce.market_quote(self.db,query)["settled_copper"]
        self.tx("trade",accepted_copper=price,**query)
        self.tx("learn_recipe",actor="hero",recipe=ref("recipe"),source="test")
        self.tx("start_project",actor="hero",project="p",recipe=ref("recipe"),station="fixture.equipment",quality="standard",batch=1)
        self.dm("journal_entry",viewer="hero",id="a",observed="Departed",basis="test")
        self.dm("travel",actor="seller",route="ab",mode="walk",background=True)
        before=scope.guard(self.db)
        for action in (dict(op="start_battle",actors=["hero","seller"],public=True),
                       dict(op="transfer_item",actor="hero",lot="fixture.material",count=1,new_lot="bad",target="seller",public=True),
                       dict(op="move_item",actor="seller",lot="fixture.material",count=1,location="ground/a",public=True)):
            with self.assertRaises(ValueError):
                self.batch(action,dm=False)
            self.assertEqual(scope.guard(self.db),before)
        with self.assertRaises(ValueError):
            commerce.market_quote(self.db,query)
        self.assertFalse(self.db.execute("SELECT 1 FROM dice").fetchone())
        result=self.dm("travel",actor="hero",route="ab",mode="walk")
        self.assertEqual(result["seconds"],60)
        self.assertFalse(result["arrived"])
        self.assertFalse(result["notices"])
        self.assertEqual(stories.arc(self.db,"q")["ending"],"late")
        self.assertEqual(atlas.presence(self.db,"hero")["status"],"paused")
        self.assertEqual(atlas.presence(self.db,"seller")["status"],"moving")
        self.assertEqual([r[0] for r in self.db.execute("SELECT source FROM posting WHERE at=60 ORDER BY seq")],["rent","wages"])
        self.assertEqual(int(accounts.account(self.db,"staff")["balance"]),100)
        self.restore()
        original=self.db
        world.branch(original,self.root/"fork")
        for returning in (False,True):
            if returning:
                self.db=kernel.connect(self.root/"fork")
                self.addCleanup(self.db.close)
                self.assertNotEqual(kernel.state(self.db)["save_uid"],kernel.state(original)["save_uid"])
            private=scope.context(self.db,"hero")
            self.assertEqual(private["pending"][0]["at"],60)
            with self.assertRaises(ValueError):
                self.tick(1)
            self.settle(effect=dict(feature="access",value="closed"))
            self.assertFalse(atlas.accessible(self.db,"b"))
            self.tick(10)
            self.assertEqual(atlas.presence(self.db,"hero")["elapsed"],60)
            with self.assertRaises(ValueError):
                self.tx("queue_project",actor="hero",project="p",seconds=10)
            self.dm("resume_travel",actor="hero",generation=1,basis="test",returning=returning)
            self.tick(60 if returning else 228)
            self.assertEqual(kernel.state(self.db)["seconds"],130 if returning else 298)
            if returning:
                self.assertEqual(atlas.presence(self.db,"hero")["place"],"a")
                self.tx("queue_project",actor="hero",project="p",seconds=10)
                self.tick(10)
                self.assertEqual(self.worker("hero")["projects"]["p"]["worked"],10)
            else:
                self.assertEqual(atlas.presence(self.db,"hero")["reason"],"access")
                self.assertEqual(atlas.presence(self.db,"seller")["reason"],"access")
            self.assertEqual(equipment.lot(self.worker("hero"),"received")["count"],1)
            self.assertEqual(equipment.lot(self.worker("seller"),"fixture.material")["count"],14)
            self.assertEqual(social.dm_context(self.db,dict(observer="n"))["beliefs"][0]["fact"],"private-fact")
            journal=stories.journal(self.db,"hero")
            self.assertEqual([j["observed"] for j in journal],["Departed"])
            self.assertEqual(self.db.execute("SELECT count(*) FROM resolution_log").fetchone()[0],1)
            self.assertEqual(self.db.execute("SELECT count(*) FROM posting WHERE category='wages'").fetchone()[0],1)
            for secret in ("access","hidden","meeting","private-fact"):
                self.assertNotIn(secret,kernel.encode([result,journal,kernel.context(self.db,dict(scope="a",viewer="hero"))]))
            portable.validate(self.db)


    def test_old_engine_populated_migration(self):
        import subprocess
        import sys
        from test_m4 import records,ROOT
        from engine import characters
        dest=self.root/"old"
        portable.restore(ROOT/"checkpoint/Caldris-6.0-master-M6-staging.zip",dest)
        script="""
import json,sys
from pathlib import Path
from engine import kernel as k,author,portable,world,commerce,liabilities
records,doc,x=json.load(sys.stdin)
k.init(Path("old.db"),True)
db=k.connect("old.db")
author.author_import(db,records)
world.install(db,x)
def run(op,**kw):
    rev=k.state(db)["revision"]
    return k.transact(db,dict(id="old"+str(rev),expected_revision=rev,actions=[dict(op=op,**kw)]),dm=True)
for who in ("pc","npc"):
    run("edit_draft",actor=who,changes=doc)
    run("confirm_draft",actor=who,draft_revision=k.state(db)["revision"],confirm=True)
run("open_account",id="till",owner="pc",kind="business",region="r",policy="fixture")
run("deposit",actor="pc",account="till",amount=20)
run("open_offer",id="offer",merchant="npc",entry=dict(id="fixture.material",version=1),side="ask",quality="standard",
    channel="retail",availability=100,conditions=100,modifier=110,limit=dict(count=10),reason="ordinary")
run("trade",actor="pc",buyer="pc",seller="npc",lines=[dict(lot="fixture.material",new_lot="received",count=1,offer="offer")],accepted_copper=2,public=True)
run("locate_fixture",actor="pc",place="a")
run("milestone",id="meeting",basis="test",prompt="Review")
run("travel",actor="pc",route="ab",mode="walk")
assert k.state(db)["waiting"]
portable.validate(db)
"""
        doc=draft() | dict(gear=[dict(entry=ref("material"),count=10)])
        subprocess.run([sys.executable,"-B","-c",script],input=json.dumps([records(),doc,pack()]),cwd=dest,text=True,check=True)
        old=dest/"old.db"
        original=old.read_bytes()
        characters.migrate(old,self.root/"copy",7)
        self.assertEqual(original,old.read_bytes())
        self.db=kernel.connect(self.root/"copy")
        self.addCleanup(self.db.close)
        previous=kernel.connect(old,7)
        self.addCleanup(previous.close)
        for table in ("content","head","transaction_log","settlement_remainder","account","posting","actor","offer","state","canon","edition"):
            sql="SELECT * FROM "+table+" ORDER BY rowid"
            self.assertEqual(list(previous.execute(sql)),list(self.db.execute(sql)))
        self.assertLess(self.db.execute("SELECT microcopper FROM settlement_remainder").fetchone()[0],0)
        q,out=self.db.execute("SELECT request,result FROM transaction_log ORDER BY revision DESC LIMIT 1").fetchone()
        self.assertEqual(kernel.transact(self.db,json.loads(q),dm=True),json.loads(out))
        self.assertEqual(atlas.presence(self.db,"pc")["status"],"legacy")
        with self.assertRaises(ValueError):
            world.branch(self.db,self.root/"unknown",1)
        # M7: the delivered legacy milestone is reviewed before the old player decision is answered.
        review=dict(op="settle_pending",id="migration/meeting",guard=scope.guard(self.db),basis="test",
                    classification="informational",evidence="Prompt only",reviewer="dm")
        self.batch(review)
        self.tx("answer",actor=None,public=None,id=kernel.state(self.db)["waiting"],choice="test")
        with self.assertRaises(ValueError):
            self.dm("resume_travel",actor="pc",generation=1,basis="no terms")
        self.dm("verify_travel",actor="pc",started=0,weather_percent=100,pace="standard",basis="original receipt")
        self.assertEqual(atlas.presence(self.db,"pc")["elapsed"],60)
        self.dm("resume_travel",actor="pc",generation=1,basis="test")
        self.tick(86340)
        self.assertEqual(atlas.presence(self.db,"pc")["place"],"b")
        self.restore()

    def test_departure_masks_canon_and_linked_sheet_has_actual_location(self):
        world.install(self.db,pack())
        self.dm("introduce",id="n")
        self.assertEqual(social.dm_context(self.db,dict(observer="n"))["affiliations"],["group"])
        self.dm("membership",faction="group",member="n",rank="member",title="test",basis="invited",voluntary=True)
        ctx=social.dm_context(self.db,dict(observer="n"))
        self.dm("membership",faction="group",member="n",rank="former",transition="leave",title="test",basis="left",voluntary=True)
        current=social.dm_context(self.db,dict(observer="n",cached=ctx["cache"]))
        self.assertFalse(current["affiliations"])
        self.assertEqual(current["memberships"][0]["rank"],"former")
        self.make("npc")
        self.dm("introduce",id="n",sheet="npc")
        self.assertEqual(social.dm_context(self.db,dict(observer="n"))["presence"]["place"],"fixture.place")
        self.restore()

    def test_site_closure_stops_work_and_guard_rejects_divergence(self):
        world.install(self.db,pack())
        self.dm("locate_fixture",actor="pc",place="a")
        self.tx("learn_recipe",source="test",recipe=ref("recipe"))
        self.tx("start_project",project="p",recipe=ref("recipe"),station="fixture.equipment",quality="standard",batch=1)
        self.tx("queue_project",project="p",seconds=60)
        self.tick(12)
        g=scope.guard(self.db)
        self.restore()
        q=dict(id="stale",expected_revision=g["revision"],guard=g,actions=[dict(op="advance",seconds=100)])
        with self.assertRaises(ValueError):
            kernel.transact(self.db,q)
        self.dm("local_change",id="a",feature="access",value="closed",basis="test")
        self.tick(60)
        self.assertEqual(self.worker()["projects"]["p"]["worked"],12)
        with self.assertRaises(ValueError):
            self.tx("queue_project",project="p",seconds=1)
        portable.validate(self.db)

    def test_convoy_requires_matching_progress_and_explicit_capability(self):
        x=pack()
        world.install(self.db,x)
        self.make("npc")
        for who in ("pc","npc"):
            self.dm("locate_fixture",actor=who,place="a")
            self.dm("travel",actor=who,route="ab",mode="wagon",background=True,party="convoy",onboard={"rest":"safe berth"})
        self.tx("transfer_item",target="npc",lot="fixture.material",count=1,new_lot="gift")
        self.tx("rest",public=None,seconds=10,safe=True)
        self.dm("pause_travel",actor="npc",basis="test")
        self.tick(1)
        with self.assertRaises(ValueError):
            self.tx("transfer_item",target="npc",lot="fixture.material",count=1,new_lot="bad")
        portable.validate(self.db)


    def test_source_pin_and_communication_opportunity(self):
        world.install(self.db,pack())
        self.dm("introduce",id="n")
        self.dm("persona",id="other",profile=dict(name="Test"))
        belief=social.dm_context(self.db,dict(observer="n"))["beliefs"][0]
        data=dict(participants=["other"],fact=belief["fact"],certainty="reported",source="n",
                  significance="test",consequences="test",confidential=True,from_canon=belief["pin"],
                  transmission=dict(mode="quotation",opportunity="meeting",source_fact=belief["fact"]))
        for bad in (dict(data,from_canon=dict(belief["pin"],version=99)),
                    dict(data,transmission=dict(data["transmission"],opportunity=""))):
            with self.assertRaises(ValueError):
                self.dm("remember",observer="other",event="test",memory=bad)
        self.dm("remember",observer="other",event="test",memory=data)
        self.restore()
        self.assertEqual(social.dm_context(self.db,dict(observer="other",event="test"))["memory"],data)
        self.assertNotIn(belief["fact"],kernel.encode(social.relationships(self.db,"pc")))

    def test_zero_deadline_and_guarded_append(self):
        x=ready()
        x["milestone"][0].update(at=0,effect=dict(kind="feature",feature="access",value="closed"))
        world.install(self.db,x)
        self.assertEqual(kernel.state(self.db)["seconds"],0)
        with self.assertRaises(ValueError):
            self.tick(1)
        self.settle()
        self.assertFalse(atlas.accessible(self.db,"b"))
        x["revision"]=2
        x["milestone"].append(dict(x["milestone"][0],id="next",at=20,effect=dict(kind="feature",feature="access",value="open")))
        world.install(self.db,x,expected=scope.guard(self.db))
        self.tick(20)
        self.assertTrue(atlas.accessible(self.db,"b"))
        self.assertEqual(self.db.execute("SELECT count(*) FROM occurrence").fetchone()[0],2)
        self.restore()


    def test_exact_arithmetic_grid(self):
        from itertools import product
        flags=([],["immune"],["resistant"],["vulnerable"])
        count=0
        for a,b,t,u,eligible in product(range(1,6),range(1,6),flags,flags,(True,False)):
            parts=[dict(type="a",raw=a,armor=True,traits=t),dict(type="b",raw=b,armor=eligible,traits=u)]
            for dr,ward,pen in product(range(5),range(3),range(3)):
                block=dr+ward
                shares=adjudication.mitigation(parts,block,pen)
                assert shares==adjudication.mitigation(parts[::-1],block,pen)[::-1]
                assert sum(adjudication.mitigation(parts,block+1,pen))<=sum(shares)
                assert sum(adjudication.mitigation(parts,block,pen+1))>=sum(shares)
                if a>1:
                    split=[dict(parts[0],raw=1),dict(parts[0],raw=a-1),parts[1]]
                    fractions=adjudication.mitigation(split,block,pen)
                    assert sum(fractions[:2])==shares[0] and fractions[2]==shares[1]
                count+=1
        self.assertEqual(count,36000)
