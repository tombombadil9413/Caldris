"""Corrective gate. The migration fixture runs the actual archived schema-six engine."""
import json
import sqlite3
import subprocess
import sys
import test_m5
from engine import accounts, characters, encounter, kernel, liabilities, portable, social
from test_m4 import ROOT, records, draft, ref
from test_m5 import Fixture


class Eligibility(Fixture):
    memory = test_m5.Society.memory
    change = test_m5.Society.change

    def setUp(self):
        super().setUp()
        for key in ("hero","witness","other"):
            self.dm("persona",id=key,sheet="pc" if key=="hero" else None,profile=dict(name=key))

    def life(self, actor, status):
        sheet = self.worker(actor)
        encounter.set_life(self.db,actor,sheet,status)
        encounter.save(self.db,actor,sheet)

    def test_active_and_passive_context_before_rng(self):
        check = dict(op="character_check",actor="pc",attribute="STR",skill="Athletics",dc=10,modifier=0,
                     stakes="test",public=True)
        passive = dict(check,context="resistance",circumstances="involuntary")
        for status in ("stable","dying"):
            self.life("pc",status)
            with self.assertRaises(ValueError):
                self.batch(check)
            with self.assertRaises(ValueError):
                self.batch(passive,dm=False)
            self.batch(passive,faces=[10])
        self.assertEqual(self.db.execute("SELECT count(*) FROM dice").fetchone()[0],2)

    def test_concessions_and_communication(self):
        self.make("npc")
        request = dict(op="social_request",actor="pc",target="witness",reason="Test",public=True,feasibility="acceptable")
        with self.assertRaises(ValueError):
            self.batch(request)
        self.dm("attend",id="witness",place=self.worker()["place"]["id"],basis="verified meeting")
        self.assertTrue(self.batch(request)[0]["accepted"])
        self.dm("persona",id="witness",sheet="npc",profile=dict(name="Test"))
        self.assertTrue(self.batch(request)[0]["accepted"])
        from engine import world
        from test_m6 import pack
        world.install(self.db,pack())
        self.dm("locate_fixture",actor="npc",place="a")
        with self.assertRaises(ValueError):
            self.batch(request)
        remote = dict(request,channel="magic",opportunity="working link")
        self.assertTrue(self.batch(remote)[0]["accepted"])
        self.life("npc","stable")
        with self.assertRaises(ValueError):
            self.batch(remote)
        self.assertTrue(self.batch(dict(remote,conscious_exception="conscious nod"))[0]["accepted"])
        self.life("npc","dead")
        for feasibility in ("acceptable","negotiable"):
            with self.assertRaises(ValueError):
                self.batch(dict(remote,feasibility=feasibility))
        self.assertFalse(self.db.execute("SELECT 1 FROM dice").fetchone())

    def test_clamping_both_bounds_order_stimulus_and_tamper(self):
        def event(key,deltas,band="meaningful"):
            self.batch(self.memory(event=key),self.change(event=key,stimulus=key,magnitude=band,delta=deltas))
        event("z",dict(affection=98,trust=-98,respect=99,fear=1),"transformative")
        event("b",dict(affection=5,trust=-5,respect=5,fear=-5))
        def read(key):
            return json.loads(self.db.execute("SELECT change FROM influence WHERE event=?", (key,)).fetchone()[0])
        self.assertEqual(read("b")["applied"],dict(affection=2,trust=-2,respect=1,fear=-1))
        event("c",dict(fear=-3))
        self.assertEqual(read("c")["applied"]["fear"],0)
        with self.assertRaises(sqlite3.IntegrityError):
            self.batch(self.memory(event="d"),self.change(event="d",stimulus="c"))
        event("a",dict(affection=-5,fear=5))
        self.assertEqual(read("a")["result"]["affection"],95)
        event("e",dict(fear=200,affection=-200,respect=-200,trust=200),"transformative")
        self.assertEqual(read("e")["result"],dict(affection=-100,respect=-100,trust=100,fear=100))
        self.restore()
        self.db.execute("UPDATE influence SET change=json_set(change,'$.applied.fear',1) WHERE event='c'")
        with self.assertRaises(ValueError):
            portable.validate(self.db)

    def test_disguise_knowledge_and_declared_transmission(self):
        self.batch(self.memory(fact="mask"))
        message = self.memory(observer="other",certainty="reported",from_observer="witness",
                              from_event="a",fact="a disguise")
        with self.assertRaises(ValueError):
            self.batch(message)
        data = message["memory"]
        data["transmission"] = dict(mode="faithful_paraphrase",opportunity="meeting",source_fact="unrelated")
        with self.assertRaises(ValueError):
            self.batch(message)
        data["transmission"]["source_fact"] = "mask"
        self.batch(message)
        self.assertIsNone(social.dm_context(self.db,dict(observer="hero",event="a"))["memory"])
        self.assertIn("a disguise",kernel.encode(social.dm_context(self.db,dict(observer="other"))["recent"]))
        data["transmission"].update(mode="distorted",distortion="incorrect color")
        with self.assertRaises(ValueError):
            self.batch(dict(message,event="rumor"))
        data.update(certainty="rumored",fact="blue")
        self.batch(dict(message,event="rumor"))
        self.restore()

    def test_departure_authority_and_history(self):
        self.dm("faction",id="guild",profile=dict.fromkeys(social.FACTION,"Test"))
        terms = dict(op="membership",faction="guild",member="hero",rank="member",title="Test",basis="Service",voluntary=True)
        with self.assertRaises(ValueError):
            self.batch(dict(terms,voluntary=False,authority="guild"))
        self.batch(terms,dict(terms,transition="leave",rank="former"),terms)
        expel = dict(terms,rank="former",transition="expel",voluntary=False,basis="Violation")
        with self.assertRaises(ValueError):
            self.batch(dict(expel,authority="other"))
        self.batch(dict(expel,authority="guild"))
        self.restore()
        self.assertEqual(self.db.execute("SELECT count(*) FROM membership_log").fetchone()[0],4)


class Correction(Fixture):
    def migrated(self):
        dest = self.root/"m5"
        portable.restore(ROOT/"checkpoint/Caldris-6.0-master-M5-staging.zip",dest)
        script = """
import json,sys
from engine import kernel as k,author,liabilities,characters,encounter,portable
records,doc=json.load(sys.stdin)
k.init("db",True)
db=k.connect("db")
author.author_import(db,records)
def run(op,**kw):
    rev=k.state(db)["revision"]
    req=dict(id="legacy"+str(rev),expected_revision=rev,actions=[dict(op=op,**kw)])
    return k.transact(db,req,dm=True)
for actor in ("pc","npc"):
    run("edit_draft",actor=actor,changes=doc)
    run("confirm_draft",actor=actor,draft_revision=k.state(db)["revision"],confirm=True)
for key,owner in (("bank","npc"),("workshop","pc")):
    run("open_account",id=key,owner=owner,kind="business",region="r",policy="fixture")
run("deposit",actor="pc",account="workshop",amount=characters.load(db,"pc")["copper"])
for key,sheet in (("hero","pc"),("w","npc")):
    run("persona",id=key,sheet=sheet,profile=dict(name=key))
run("remember",observer="w",event="a",memory=dict(participants=["w","hero"],fact="test",certainty="firsthand",source="test",significance="test",consequences="test",confidential=True))
run("relate",observer="w",subject="hero",event="a",change=dict(kind="event",magnitude="meaningful",delta=dict(trust=5),reason="test"))
for i in range(20):
    key="x"+str(i)
    db.execute("INSERT INTO actor SELECT ?,document FROM actor WHERE id='npc'",(key,))
    db.execute("INSERT INTO settlement_remainder VALUES('pc',?,500000,0)",(key,))
    liabilities.update_pair(db,"pc",key,0,liabilities.SCALE//2)
    db.execute("INSERT INTO account_carry VALUES('bank',?,?)",(key,-liabilities.SCALE//2))
    liabilities.update_pair(db,key,"bank",0,-liabilities.SCALE//2,True)
portable.validate(db)
"""
        data = draft() | dict(gear=[dict(entry=ref("material"),count=15)])
        subprocess.run([sys.executable,"-c",script],input=json.dumps([records(),data]),cwd=dest,text=True,check=True)
        old = dest/"db"
        before = old.read_bytes()
        characters.migrate(old,self.root/"upgraded",6)
        self.assertEqual(before,old.read_bytes())
        self.db = kernel.connect(self.root/"upgraded")
        self.addCleanup(self.db.close)

    def test_populated_migration_recovery_sale_fees_and_replay(self):
        self.migrated()
        self.assertEqual(accounts.finances(self.db,"pc")["reserved_copper"],10)
        self.assertEqual(accounts.finances(self.db,"npc","bank")["reserved_copper"],10)
        self.offer(side="bid",channel="merchant",modifier=75,fee=1,fee_account="workshop",limit=dict(count=15))
        before = self.worker("npc")["copper"]
        start = accounts.finances(self.db,"pc","workshop")["balance"]
        for i in range(6):
            query = self.trade(count=2,delivery="out"+str(i),reverse=True)
            action = dict(op="trade",public=True,accepted_copper=3,accepted_fees=1,**query)
            req = dict(id="sale"+str(i),expected_revision=kernel.state(self.db)["revision"],actions=[action])
            receipt = kernel.transact(self.db,req)
            self.assertEqual(receipt["outcomes"][0]["balance"]["spendable_copper"],max(0,2*i-8))
            if i==1:
                self.restore()
            self.assertEqual(receipt,kernel.transact(self.db,req))
            if i<5:
                with self.assertRaises(ValueError):
                    self.tx("deposit",account="workshop",amount=1,public=None)
        self.assertEqual(self.worker("npc")["copper"],before-18)
        self.assertEqual(accounts.finances(self.db,"pc","workshop")["balance"],start+6)
        self.tx("deposit",account="workshop",amount=2,public=None)
        self.assertEqual(self.worker()["copper"],10)
        portable.validate(self.db)

    def test_business_recovery_and_overdraft_rollback(self):
        self.migrated()
        self.tx("withdraw",account="workshop",amount=40,public=None)
        self.offer(account="bank",modifier=100)
        self.offer(id="over",account="bank",side="bid",channel="merchant",modifier=75)
        for i in range(6):
            self.tx("trade",accepted_copper=2,**self.trade(delivery="lot"+str(i)))
            self.assertEqual(accounts.finances(self.db,"npc","bank")["balance"],2*(i+1))
            if i<5:
                before=list(self.db.iterdump())
                with self.assertRaises(ValueError):
                    self.tx("trade",accepted_copper=2,**self.trade(reverse=True,offer="over"))
                self.assertEqual(before,list(self.db.iterdump()))
        self.tx("withdraw",actor="npc",account="bank",amount=2,public=None)
        self.restore()
        self.assertEqual(accounts.finances(self.db,"npc","bank")["spendable_copper"],0)

    def carry(self, value, customer="pc"):
        self.db.execute("INSERT INTO account_carry VALUES('bank',?,?)",(customer,value))
        liabilities.update_pair(self.db,customer,"bank",0,value,True)

    def settle(self,method="nearest",customer="pc"):
        preview = accounts.preview_settlement(self.db,customer,"account","bank",method)
        return dict(op="final_settlement",preview=preview,agreement="signed terms",customer_consent=True,counterparty_consent=True)

    def test_terminal_half_ties_bilateral_rollback_and_closure(self):
        self.books()
        self.carry(liabilities.SCALE//2)
        plan = self.settle()
        self.assertEqual(plan["preview"]["coins"],1)
        with self.assertRaises(ValueError):
            self.batch(dict(plan,counterparty_consent=False))
        with self.assertRaises(ValueError):
            self.batch(plan,plan)
        req = dict(id="payment",expected_revision=kernel.state(self.db)["revision"],actions=[plan])
        self.assertEqual(kernel.transact(self.db,req,dm=True),kernel.transact(self.db,req,dm=True))
        self.assertEqual(accounts.finances(self.db,"npc","bank")["balance"],1)
        self.make("third")
        self.carry(-liabilities.SCALE//2,"third")
        reverse=self.settle(customer="third")
        self.assertEqual(reverse["preview"]["coins"],-1)
        self.batch(reverse)
        self.dm("close_account",id="bank",owner="npc",reason="agreed")
        self.restore()
        self.assertEqual(self.db.execute("SELECT count(*) FROM reconciliation").fetchone()[0],2)

    def test_legacy_multiple_creditors_and_exact_adjustment(self):
        self.migrated()
        plan = self.settle("forgive","x1")
        self.batch(plan)
        self.assertEqual(liabilities.totals(self.db,"account","bank")[0],19*liabilities.SCALE//2)
        self.assertEqual(liabilities.totals(self.db,"actor","x1")[1],liabilities.SCALE//2)
        pair=accounts.preview_settlement(self.db,"x1","actor","pc","forgive")
        self.batch(dict(plan,preview=pair))
        self.assertEqual(liabilities.totals(self.db,"actor","x1")[1],0)
        self.restore()

    def test_arrears_payment_discharge_and_replacement(self):
        self.books(1)
        self.batch(self.contract(periods=3))
        self.tx("advance",actor=None,public=None,seconds=30)
        self.tx("answer",actor=None,public=None,id=kernel.state(self.db)["waiting"],choice="Discuss")
        self.assertEqual(accounts.finances(self.db,"pc","workshop")["obligations"][0]["remaining"],3)
        self.tx("deposit",account="workshop",amount=15,public=None)
        self.tx("advance",actor=None,public=None,seconds=20)
        payment=dict(op="resolve_default",id="secret-rent",resolution="agreed",authority="pc",disposition="payment",periods=1)
        self.batch(payment)
        self.assertEqual(accounts.finances(self.db,"pc","workshop")["obligations"][0]["remaining"],2)
        replacement=self.contract(id="new",due=35,periods=2)
        self.dm("resolve_default",id="secret-rent",resolution="new terms",authority="npc",disposition="renegotiate",replacement=replacement)
        self.tx("advance",actor=None,public=None,seconds=15)
        self.assertEqual(accounts.finances(self.db,"npc","bank")["balance"],15)
        self.restore()
        self.assertEqual(self.db.execute("SELECT unpaid FROM disposition WHERE replacement='new'").fetchone()[0],2)

    def test_pages_and_derived_audit(self):
        self.books()
        for i in range(4):
            self.batch(self.contract(id=str(i)))
            self.tx("deposit",public=None,account="workshop",amount=1)
        first = accounts.finances(self.db,"pc","workshop",before=0,limit=2)
        second = accounts.finances(self.db,"pc","workshop",before=first["next_before"],after=first["next_due"],limit=2)
        for table,key in (("obligations","id"),("history","seq")):
            self.assertEqual(len({r[key] for page in (first,second) for r in page[table]}),4)
        self.db.execute("UPDATE cashflow SET amount='1'")
        with self.assertRaises(ValueError):
            portable.validate(self.db)


    def test_period_splits_aggregate_and_default_payment_replay(self):
        self.books()
        self.batch(self.contract(periods=10))
        self.tx("advance",actor=None,public=None,seconds=100)
        def cashflow(a,b):
            return accounts.finances(self.db,"pc","workshop",period=[a,b])["net"]
        self.assertEqual([cashflow(0,11),cashflow(11,91),cashflow(91,101)],[-5,-40,-5])
        self.batch(self.contract(id="arrears",amount=460,due=101,periods=1))
        self.tx("advance",actor=None,public=None,seconds=1)
        self.tx("answer",actor=None,public=None,id=kernel.state(self.db)["waiting"],choice="review")
        self.tx("deposit",account="workshop",amount=10,public=None)
        payment=dict(op="resolve_default",id="arrears",resolution="paid",authority="pc",disposition="payment",periods=1)
        request=dict(id="arrears-paid",expected_revision=kernel.state(self.db)["revision"],actions=[payment])
        receipt=kernel.transact(self.db,request,dm=True)
        self.restore()
        self.assertEqual(receipt,kernel.transact(self.db,request,dm=True))
        self.assertEqual(cashflow(101,102),-460)

    def test_manager_operates_same_stock_and_book(self):
        self.books()
        self.make("manager")
        with self.assertRaises(ValueError):
            self.offer(account="bank",operator="manager")
        self.dm("assign_manager",id="bank",owner="npc",manager="manager")
        self.offer(account="bank",operator="manager",modifier=100)
        stock = self.worker("manager")["gear"]
        result = self.tx("trade",accepted_copper=2,**self.trade())
        self.assertEqual((result["stock_owner"],result["cash_account"]),("npc","bank"))
        self.assertEqual(self.worker("manager")["gear"],stock)
        self.assertEqual(accounts.finances(self.db,"npc","bank")["balance"],2)
