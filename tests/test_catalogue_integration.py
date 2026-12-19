import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from decimal import Decimal

import test_m4 as m4
from engine import author,characters as c,commerce,equipment as eq,kernel as k,portable,quantities as q
from engine import catalogue_integration as ci
from engine.encounter import save
from test_m3 import Faces
from test_m4 import ref,ROOT

class FixedPoint(unittest.TestCase):
    setUp=m4.M4.setUp
    tx=m4.M4.tx
    make=m4.M4.make
    worker=m4.M4.worker

    def measured(self):
        mat=k.lookup(self.db,"fixture.material");mat["version"]=2;mat["data"].update(sale_unit="kg",price_c=3,mass_g=1000)
        author.author_import(self.db,[mat])
        return {"id":mat["id"],"version":2}

    def seed(self,who,ref_,whole,part=0):
        actor=self.worker(who)
        actor["gear"].append(q.put(dict(entry=ref_,lot="stock"),whole*q.SCALE+part))
        actor["carried_g"]=eq.mass(self.db,actor)
        save(self.db,who,actor)

    def project(self,kind,mat,count,part):
        recipe=k.lookup(self.db,ref(kind)["id"]);recipe["version"]=2
        recipe["data"]["inputs"]=[dict(entry=mat,count=count,micros=part)]
        author.author_import(self.db,[recipe])
        ref_={"id":recipe["id"],"version":2}
        self.tx("learn_recipe",recipe=ref_,source="synthetic instruction")
        return ref_

    def test_production_all_paths_repeat_batch_shortage_and_restore(self):
        mat=self.measured();self.seed("pc",mat,1)
        for kind in ("recipe","alchemy","enchant"):
            recipe=self.project(kind,mat,0,125000)
            if kind!="enchant":
                for i in range(2):
                    self.tx("start_project",recipe=recipe,batch=2,project=f"{kind}{i}",quality="standard",station="fixture.equipment")
        # Two craft and two alchemy batches of two consume eight eighths exactly.
        self.assertFalse(any(eq.identity(g)=="stock" for g in self.worker()["gear"]))
        recipe={"id":"fixture.enchant","version":2}
        before=list(self.db.iterdump())
        with self.assertRaises(ValueError): self.tx("start_project",recipe=recipe,batch=1,project="bind",quality="standard",station="fixture.equipment",vessel="fixture.weapon")
        self.assertEqual(before,list(self.db.iterdump()))
        self.seed("pc",mat,0,125001)
        self.tx("start_project",recipe=recipe,batch=1,project="bind",quality="standard",station="fixture.equipment",vessel="fixture.weapon")
        self.assertEqual(q.amount(eq.lot(self.worker(),"stock")),1)
        portable.export(self.db,self.root/"fixed.zip");portable.restore(self.root/"fixed.zip",self.root/"fixed")
        other=k.connect(self.root/"fixed/state.sqlite");self.addCleanup(other.close)
        self.assertEqual(c.load(other,"pc"),self.worker())

    def test_settlement_split_and_reversal_conserve_stock_cash_and_remainder(self):
        mat=self.measured();self.make("seller");self.seed("seller",mat,2)
        initial=[self.worker(w)["copper"] for w in ("pc","seller")]
        def buy(lines,price,buyer="pc",seller="seller"):
            return self.tx("purchase_materials",actor=buyer,seller=seller,lines=lines,accepted_copper=price)
        paid=0
        for i in range(10):
            lines=[dict(lot="stock",new_lot=f"delivery{i}",count=0,micros=100000)]
            _,_,quote=commerce.invoice(self.db,"pc","seller",lines)
            paid+=buy(lines,quote["settled_copper"])["settled_copper"]
        self.assertEqual(paid,3)
        self.assertEqual(q.amount(eq.lot(self.worker("seller"),"stock")),q.SCALE)
        lines=[dict(lot=f"delivery{i}",new_lot=f"returned{i}",count=0,micros=100000) for i in range(10)]
        buy(lines,3,"seller","pc")
        self.assertEqual(initial,[self.worker(w)["copper"] for w in ("pc","seller")])
        self.assertEqual(self.db.execute("select microcopper from settlement_remainder").fetchone()[0],0)
        self.assertEqual(buy([dict(lot="stock",new_lot="whole",count=1)],3)["gross_microcopper"],3*q.SCALE)

    def test_half_copper_tie_and_replay_after_restore(self):
        mat=self.measured();self.make("seller");self.seed("seller",mat,1)
        lines=[dict(lot="stock",new_lot="half",count=0,micros=500000)]
        action=dict(op="purchase_materials",actor="pc",seller="seller",lines=lines,accepted_copper=2,public=True)
        req=dict(id="invoice",expected_revision=k.state(self.db)["revision"],actions=[action])
        receipt=k.transact(self.db,req)
        portable.export(self.db,self.root/"invoice.zip");portable.restore(self.root/"invoice.zip",self.root/"resume")
        db=k.connect(self.root/"resume/state.sqlite");self.addCleanup(db.close)
        self.assertEqual(k.transact(db,req),receipt)
        lines[0]["new_lot"]="second"
        self.assertEqual(commerce.invoice(db,"pc","seller",lines)[2]["settled_copper"],1)

    def test_rollback_after_partial_debit(self):
        mat=self.measured();self.seed("pc",mat,0,250000)
        r=k.lookup(self.db,"fixture.recipe");r["version"]=2
        r["data"]["inputs"]=[dict(entry=mat,count=0,micros=125000),dict(entry=ref("shield"),count=800)]
        author.author_import(self.db,[r]);rr={"id":r["id"],"version":2}
        self.tx("learn_recipe",recipe=rr,source="test")
        before=list(self.db.iterdump())
        with self.assertRaises(ValueError):self.tx("start_project",recipe=rr,batch=1,project="bad",quality="standard",station="fixture.equipment")
        self.assertEqual(before,list(self.db.iterdump()))

    def test_material_split_transfer_and_indivisible_rejection(self):
        mat=self.measured();self.seed("pc",mat,1);self.make("seller")
        self.tx("move_item",lot="stock",count=0,micros=333333,location="pouch",new_lot="dose")
        self.tx("transfer_item",lot="dose",count=0,micros=333333,target="seller",new_lot="portion")
        self.assertEqual(q.amount(eq.lot(self.worker(),"stock")),666667)
        with self.assertRaises(ValueError):
            self.tx("move_item",lot="fixture.shield",count=0,micros=1,location="pouch",new_lot="fragment")
        for value in (0.1,Decimal("0.0000001")):
            with self.assertRaises(ValueError):q.from_source(value)

    def test_fractional_area_volume_and_creation_invoice(self):
        items=[]
        for name,unit in (("cloth","m2"),("fluid","liter")):
            mat=k.lookup(self.db,"fixture.material");mat["id"]=ref(name)["id"]
            mat["data"].update(sale_unit=unit,mass_g=100,price_c=1)
            items.append(mat)
        origin=k.lookup(self.db,"fixture.origin")
        origin["version"]=2;origin["data"]["gear"] += [ref("cloth"),ref("fluid")]
        author.author_import(self.db,[*items,origin])
        doc=m4.draft();doc.update(origin={"id":origin["id"],"version":2},gear=[
            dict(entry=ref("cloth"),count=0,micros=490000),dict(entry=ref("fluid"),count=0,micros=490000)])
        self.tx("edit_draft",actor="new",changes=doc,public=None)
        self.tx("confirm_draft",actor="new",draft_revision=k.state(self.db)["revision"],confirm=True,public=None)
        actor=self.worker("new")
        self.assertEqual((actor["copper"],actor["carried_g"]),(4999,98))
        self.assertEqual(eq.mass_micrograms(self.db,actor),98000000)
        self.assertEqual(q.amount(eq.lot(actor,"fixture.fluid")),490000)

    def test_failed_mixed_invoice_and_followup_action_roll_back_every_write(self):
        self.make("seller");mat=self.measured();self.seed("seller",mat,1)
        lines=[dict(lot="stock",new_lot="ok",count=0,micros=300000),dict(lot="fixture.material",new_lot="too-many",count=100)]
        original=list(self.db.iterdump())
        with self.assertRaises(ValueError):
            self.tx("purchase_materials",seller="seller",lines=lines,accepted_copper=1)
        self.assertEqual(list(self.db.iterdump()),original)
        valid=dict(op="purchase_materials",actor="pc",seller="seller",lines=lines[:1],accepted_copper=1,public=True)
        with self.assertRaises(ValueError):
            k.transact(self.db,dict(id="rollback",expected_revision=k.state(self.db)["revision"],actions=[valid,{"op":"invalid"}]))
        self.assertEqual(list(self.db.iterdump()),original)

    def test_purchase_half_tie_from_both_account_directions(self):
        mat=self.measured();self.make("aa");self.seed("aa",mat,1)
        lines=[dict(lot="stock",new_lot="half",count=0,micros=500000)]
        out=self.tx("purchase_materials",seller="aa",accepted_copper=2,lines=lines)
        self.assertEqual(out["remainder_microcopper"],500000)
        back=[dict(lot="half",new_lot="returned",count=0,micros=500000)]
        out=self.tx("purchase_materials",actor="aa",seller="pc",accepted_copper=2,lines=back)
        self.assertEqual(out["remainder_microcopper"],0)


class Catalogue(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=Path(tmp.name)
        portable.restore(ROOT/"checkpoint/Caldris-6.0-master-M4-staging.zip",self.root/"m4")
        self.src=self.root/"m4/state.sqlite"
        c.migrate(self.src,self.root/"new.sqlite",4)
        self.db=k.connect(self.root/"new.sqlite");self.addCleanup(self.db.close)

    def test_100_bindings_separate_costs_access_modes_and_reimport(self):
        path=ROOT/"review/Caldris-Enchantments-v0.1.zip"
        for _ in range(2): self.assertEqual(ci.import_enchantments(self.db,path)["enchantments"],100)
        self.assertEqual(self.db.execute("select count(*) from content where kind='enchantment'").fetchone()[0],100)
        for row in self.db.execute("select body from content where kind='enchantment'"):
            entry=json.loads(row[0]);data=entry["data"];src=json.loads(data["catalogue_source"])
            self.assertNotIn("binding",data);self.assertEqual(data["item_capacity"],src["item_capacity_cost"])
            exempt=src["vessel_category"] in ("weapon","fixture") or src["mode"]=="reservoir"
            self.assertEqual(data["wearer_load"],0 if exempt else data["item_capacity"])
            binding=k.lookup(self.db,src["binding_technique_id"])
            self.assertNotIn("production",binding["data"])
            self.assertEqual(binding["data"]["binding_source"]["id"],entry["id"])
        portable.validate(self.db)

    def test_invalid_energy_access_capacity_and_technique_rejected(self):
        ci.import_enchantments(self.db,ROOT/"review/Caldris-Enchantments-v0.1.zip")
        raws=[json.loads(json.loads(row[0])["data"]["catalogue_source"]) for row in self.db.execute("select body from content where kind='enchantment'")]
        for mode,key,bad in [("reservoir","initial_mp",2),("mana_activated","vitality_substitution",True),("charged","initial_charges",1),
                             ("triggered_charged","cost_per_activation",0)]:
            src=copy.deepcopy(next(x for x in raws if x["mode"]==mode));src["energy"][key]=bad
            with self.assertRaises(ValueError):ci.validate_enchantment(src)
        for key,bad in [("item_capacity_cost",0),("unkindled_use","yes"),("requires_independent_binding_knowledge",False),("stacking_rule","add everything")]:
            src=copy.deepcopy(next(x for x in raws if x["mode"]=="mana_activated"));src[key]=bad
            with self.assertRaises(ValueError):ci.validate_enchantment(src)

    def test_real_bills_and_original_scrolls(self):
        ci.import_production(self.db,ROOT/"review/Caldris-Final-Catalogue-Additions-v0.1.zip")
        self.assertEqual(k.lookup(self.db,"recipe.weapon.dagger")["data"]["inputs"][0]["micros"],400000)
        scrolls=[]
        for row in self.db.execute("select body from content where kind='consumable'"):
            entry=json.loads(row[0]);d=entry["data"];s=json.loads(d["catalogue_source"])["scroll_spell_id"]
            if s:
                scrolls.append(s);self.assertIn(ci.ref(s),entry["dependencies"]);self.assertNotIn("use",d)
                self.assertNotIn("program",k.lookup(self.db,s,1)["data"])
        self.assertEqual(set(scrolls),{"radiance.light","storm.gust","arcane.alarm"})
        portable.validate(self.db)

    def test_populated_m4_copy_preserves_quantity_cash_and_value(self):
        old=self.root/"m4"
        items=m4.records()
        doc=m4.draft()
        doc["gear"]=[dict(entry=ref("material"),count=7),dict(entry=ref("equipment"),count=1)]
        payload=json.dumps([items,doc])
        script="""
import json,sys
from engine import author,kernel as k
records,doc=json.load(sys.stdin)
k.init('legacy.sqlite',True);db=k.connect('legacy.sqlite');author.author_import(db,records)
for i,a in enumerate([dict(op='edit_draft',actor='legacy',changes=doc),dict(op='confirm_draft',actor='legacy',draft_revision=1,confirm=True)]):
    k.transact(db,dict(id='legacy-'+str(i),expected_revision=i,actions=[a]))
"""
        subprocess.run([sys.executable,"-c",script],input=payload,text=True,cwd=old,check=True)
        src=old/"legacy.sqlite";original=src.read_bytes()
        olddb=k.connect(src,4);self.addCleanup(olddb.close)
        before=c.load(olddb,"legacy");dest=self.root/"copy.sqlite"
        c.migrate(src,dest,4);afterdb=k.connect(dest);self.addCleanup(afterdb.close)
        after=c.load(afterdb,"legacy")
        self.assertEqual((original,before),(src.read_bytes(),after))
        for g in after["gear"]:
            price=k.lookup(olddb,**g["entry"])["data"]["price_c"]
            self.assertEqual(price*g["count"]*q.SCALE,k.lookup(afterdb,**g["entry"])["data"]["price_c"]*q.amount(g))
        self.assertEqual(afterdb.execute("select count(*) from settlement_remainder").fetchone()[0],0)

    def test_vessel_review_exempts_only_matching_form_and_keeps_drafts_gated(self):
        ci.import_enchantments(self.db,ROOT/"review/Caldris-Enchantments-v0.1.zip")
        # Runtime fixture in a disposable database; the distributed checkpoint stays in staging.
        self.db.execute("update state set mode='synthetic'")
        author.author_import(self.db,m4.records())
        doc=m4.draft();doc["gear"]=[dict(entry=ref("weapon"),count=1),dict(entry=ref("equipment"),count=1)]
        for i,action in enumerate([dict(op="edit_draft",actor="pc",changes=doc),dict(op="confirm_draft",actor="pc",draft_revision=1,confirm=True)]):
            k.transact(self.db,dict(id=f"create{i}",expected_revision=i,actions=[action]))
        key=ci.ref("enchant.keen_edge")
        view=ci.binding_review(self.db,"pc","fixture.weapon",key)
        self.assertEqual((view["potential_personal_load"],view["form"],view["gameplay_enabled"]),(0,"matching class",False))
        self.assertFalse(view["known_technique"])
        other=ci.binding_review(self.db,"pc","fixture.equipment",key)
        self.assertEqual(other["form"],"incompatible class")

    def test_scroll_cannot_be_a_starting_offer(self):
        ci.import_production(self.db,ROOT/"review/Caldris-Final-Catalogue-Additions-v0.1.zip")
        recs=m4.records()
        origin=next(r for r in recs if r["kind"]=="origin")
        origin["data"]["gear"].append(ci.ref("consumable.scroll_light"))
        with self.assertRaisesRegex(ValueError,"stored spell"):
            author.author_import(self.db,recs)
        self.assertFalse(self.db.execute("select 1 from content where id='fixture.origin'").fetchone())
