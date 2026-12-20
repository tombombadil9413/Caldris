"""Regression probes for the approved M4.1 directive."""
import json
import subprocess
import sys

from engine import accounts, author, characters as c, commerce, encounter, equipment as eq
from engine import kernel as k, liabilities, portable, quantities
from test_m3 import Faces, HARM
from test_m4 import ROOT, ref, records, draft
from test_m5 import Fixture


class Interruptions(Fixture):
    def queue(self, who):
        self.make(who)
        self.tx("learn_recipe", actor=who, recipe=ref("alchemy"), source="fixture")
        self.tx("start_project", actor=who, project="a", recipe=ref("alchemy"), batch=1,
                quality="standard", station="fixture.equipment")
        self.tx("queue_project", actor=who, project="a", seconds=600)
        self.tx("advance", actor=None, public=None, seconds=120)

    def check_stopped(self, who):
        actor = self.worker(who)
        self.assertNotIn("assigned_work", actor)
        self.assertEqual(actor["projects"]["a"]["worked"], 120)
        self.assertEqual(eq.lot(actor, "fixture.material")["count"], 13)
        self.assertFalse(self.db.execute("SELECT 1 FROM scheduled WHERE id GLOB 'production/*' AND resolved=0").fetchone())

    def test_decisive_stable_dying_dead_replay_and_restore(self):
        for state in ("stable", "dying", "dead"):
            self.queue(state)
            action = dict(op="decisive", actor="pc", target=state, public=True, reason="fixture",
                          defenseless=True, feasible=True, unprotected=True, uncertainty=False, outcome=state)
            request = dict(id=state, expected_revision=k.state(self.db)["revision"], actions=[action])
            result = k.transact(self.db, request)
            self.assertEqual(k.transact(self.db, request), result)
            self.check_stopped(state)
        self.restore()
        self.tx("advance", actor=None, public=None, seconds=900)
        for state in ("stable", "dying", "dead"):
            self.check_stopped(state)

    def test_damage_clamp_and_invalid_assignment(self):
        self.queue("ordinary")
        worker = self.worker("ordinary")
        encounter.damage(self.db, "ordinary", worker, 1, "physical", HARM, encounter.Rolls(Faces([])))
        encounter.save(self.db, "ordinary", worker)
        self.check_stopped("ordinary")
        self.queue("clamped")
        worker = self.worker("clamped")
        worker["vitality"] = 24
        c.clamp(self.db, worker, "clamped")
        encounter.save(self.db, "clamped", worker)
        self.check_stopped("clamped")
        self.queue("invalid")
        worker = self.worker("invalid")
        worker["resources"]["hp"] = 0
        worker["life"] = "stable"
        self.db.execute("UPDATE actor SET document=? WHERE id='invalid'", (k.encode(worker),))
        with self.assertRaises(ValueError):
            portable.validate(self.db)
        with self.assertRaises(ValueError):
            self.tx("advance", actor=None, public=None, seconds=480)
        self.assertEqual(self.worker("invalid")["projects"]["a"]["worked"], 0)

    def test_armor_training_once_and_separate_disadvantage(self):
        armor = k.lookup(self.db, "fixture.armor")
        armor["version"] = 2
        armor["data"].update(min_str=3, dr=5)
        author.author_import(self.db, [armor])
        actor = self.worker()
        actor["gear"].append(dict(entry=dict(id="fixture.armor", version=2), count=1, location="torso"))
        actor["carried_g"] = eq.mass(self.db, actor)
        for rank, sxp in ((0,0), (1,25), (2,75), (6,1575)):
            actor["skills"]["Armor Handling"] = dict(allocated=0, earned_units=sxp*3600)
            encounter.save(self.db, "pc", actor)
            for skill in ("Armor Handling", "Athletics", "Lore"):
                terms = dict(op="character_check", actor="pc", attribute="STR", skill=skill, strenuous=skill!="Lore",
                             stakes="test", dc=15, modifier=0, public=True)
                result = c.check_terms(self.db, terms)
                bonus = rank if skill == "Armor Handling" else min(rank, 2)
                expected = 0 if skill == "Lore" else bonus - 2 * (rank == 6)
                self.assertEqual(result["modifier"] + result["proficiency"], expected)
                self.assertEqual(result["disadvantage"], skill != "Lore" and rank < 6)
                self.assertTrue(c.check_terms(self.db, terms | dict(disadvantage=True))["disadvantage"])


class Liability(Fixture):
    def setUp(self):
        super().setUp()
        material = k.lookup(self.db, "fixture.material")
        material["version"] = 2
        material["data"].update(price_c=1, sale_unit="kg")
        author.author_import(self.db, [material])
        self.mat = dict(id=material["id"], version=2)
        self.make("vendor")
        vendor = self.worker("vendor")
        vendor["gear"].append(dict(entry=self.mat, count=5, lot="stock"))
        vendor["carried_g"] = eq.mass(self.db, vendor)
        encounter.save(self.db, "vendor", vendor)

    def initial_cash(self, amount):
        pc = self.worker()
        pc["copper"] = amount
        encounter.save(self.db, "pc", pc)

    def buy(self, vendor="vendor", part=490000, name="first", cost=0):
        return self.tx("purchase_materials", seller=vendor, accepted_copper=cost,
                       lines=[dict(lot="stock", new_lot=name, count=0, micros=part)])

    def test_hundred_vendor_round_trip_reserves_principal(self):
        self.initial_cash(49)
        source = k.encode(self.worker("vendor"))
        self.db.executemany("INSERT INTO actor VALUES(?,?)", ((f"shop{i}", source) for i in range(100)))
        for i in range(100):
            self.buy(f"shop{i}", name=f"stock{i}")
        view = accounts.finances(self.db, "pc")
        self.assertEqual((view["reserved_copper"], view["spendable_copper"], view["payable_copper"]), (49,0,"49"))
        self.dm("open_account", id="bank", owner="pc", kind="deposit", region="here", policy="fixture")
        with self.assertRaises(ValueError):
            self.tx("deposit", public=None, account="bank", amount=1)
        self.make("reseller")
        before = self.worker("reseller")["copper"]
        for start in (0,50):
            lines = [dict(lot=f"stock{i}", new_lot=f"lot{i}", count=0, micros=490000) for i in range(start, start+50)]
            self.tx("purchase_materials", actor="reseller", seller="pc", lines=lines, accepted_copper=25 if not start else 24)
        view = accounts.finances(self.db, "pc")
        self.assertEqual((view["purse"], view["spendable_copper"]), (98,49))
        self.assertEqual(before-self.worker("reseller")["copper"], 49)
        self.assertEqual(sum(quantities.amount(g) for g in self.worker("reseller")["gear"] if g["entry"] == self.mat), 49000000)
        liabilities.audit(self.db)

    def test_zero_cash_authorized_credit_reverse_and_release(self):
        self.initial_cash(0)
        before = list(self.db.iterdump())
        with self.assertRaises(ValueError):
            self.buy()
        self.assertEqual(before, list(self.db.iterdump()))
        self.dm("authorize_credit", party="pc", kind="actor", limit_copper=1, authority="signed facility")
        self.buy()
        with self.assertRaises(ValueError):
            self.dm("authorize_credit", party="pc", kind="actor", limit_copper=0, authority="withdrawn")
        self.restore()
        self.tx("purchase_materials", actor="vendor", seller="pc", accepted_copper=0,
                lines=[dict(lot="first", new_lot="return", count=0, micros=490000)])
        self.dm("authorize_credit", party="pc", kind="actor", limit_copper=0, authority="repaid")
        self.initial_cash(1)
        self.buy()
        self.buy(part=510000, cost=1, name="next")
        self.assertEqual(liabilities.totals(self.db, "actor", "pc"), (0,0,0))

    def test_account_cannot_close_with_outstanding_receivable_or_debt(self):
        self.dm("open_account", id="shop", owner="vendor", kind="business", region="here", policy="fixture")
        self.offer(merchant="vendor", entry=self.mat, account="shop", modifier=100, limit=dict(count=0,micros=490000))
        query = self.trade(0, lot="stock", micros=490000)
        query["seller"] = "vendor"
        self.tx("trade", accepted_copper=0, **query)
        self.assertEqual(accounts.finances(self.db, "vendor", "shop")["receivable_copper"], "0.49")
        with self.assertRaises(ValueError):
            self.dm("close_account", id="shop", owner="vendor", reason="close")
        self.db.execute("UPDATE exposure SET payable='0' WHERE party='pc'")
        with self.assertRaises(ValueError):
            portable.validate(self.db)

    def test_half_copper_debt_and_unrelated_receivables(self):
        self.initial_cash(1)
        self.buy(part=500000, cost=1)
        self.assertEqual(accounts.finances(self.db, "pc")["receivable_copper"], "0.5")
        self.db.execute("INSERT INTO actor VALUES('other',?)", (k.encode(self.worker("vendor")),))
        with self.assertRaises(ValueError):
            self.buy("other", name="second")
        self.buy(part=500000, name="second")
        self.assertEqual(liabilities.totals(self.db, "actor", "pc"), (0,0,0))

    def test_populated_m41_migration_preserves_residual_replay(self):
        original = self.root/"original"
        portable.restore(ROOT/"checkpoint/Caldris-6.0-master-M4.1-staging.zip", original)
        data = records()
        next(r for r in data if r["kind"]=="material")["data"].update(sale_unit="kg",price_c=1)
        doc = draft() | dict(gear=[dict(entry=ref("material"),count=2)])
        script = """
from engine import kernel as k, author
import json,sys
records,doc=json.load(sys.stdin)
k.init("populated",True)
db=k.connect("populated")
author.author_import(db,records)
for owner in ("vendor","pc"):
    rev=k.state(db)["revision"]
    k.transact(db,dict(id=owner,expected_revision=rev,actions=[dict(op="edit_draft",actor=owner,changes=doc)]))
    k.transact(db,dict(id=owner+"confirm",expected_revision=rev+1,actions=[dict(op="confirm_draft",actor=owner,draft_revision=rev+1,confirm=True)]))
req=dict(id="purchase",expected_revision=4,actions=[dict(op="purchase_materials",actor="pc",seller="vendor",
    lines=[dict(lot="fixture.material",new_lot="new",count=0,micros=490000)],accepted_copper=0,public=True)])
print(json.dumps([req,k.transact(db,req)]))
"""
        raw = subprocess.check_output([sys.executable, "-c", script], cwd=original, text=True, input=json.dumps([data,doc]))
        request, result = json.loads(raw)
        old = original/"populated"
        before = old.read_bytes()
        c.migrate(old, self.root/"new", 5)
        self.db = k.connect(self.root/"new")
        self.addCleanup(self.db.close)
        self.assertEqual(before, old.read_bytes())
        self.assertEqual(k.transact(self.db, request), result)
        self.assertEqual(accounts.finances(self.db, "pc")["reserved_copper"], 1)
        self.restore()
        self.assertEqual(eq.lot(self.worker(), "new")["micros"], 490000)


class Capacity(Fixture):
    def setup_bands(self, n=4, active=2):
        actor = self.worker()
        for i in range(n):
            b = k.lookup(self.db, "fixture.enchantment")
            b["id"] = f"band{i}"
            b["data"].update(tier=3, item_capacity=6, wearer_load=6,
                             binding=dict(scope="wearer", group="shared", attribute="CHA", bonus=i+1, toggle=True))
            author.author_import(self.db, [b])
            actor["gear"].append(dict(lot=f"band{i}", entry=ref("equipment"), count=1,
                                      location="neck" if i<active else "carried", enchants=[dict(id=b["id"], version=1)]))
        actor["carried_g"] = eq.mass(self.db, actor)
        encounter.save(self.db, "pc", actor)

    def equip(self, i, faces):
        return self.tx("move_item", lot=f"band{i}", location="neck", count=1, accept_hazard=True, faces=faces)

    def test_duplicate_load_warning_suppression_and_reactivation(self):
        self.setup_bands()
        view = c.sheet(self.db, "pc")
        self.assertEqual((view["arcane_load"], view["effective"]["CHA"]), (12,2))
        with self.assertRaisesRegex(ValueError, "Confirm"):
            self.tx("move_item", lot="band2", location="neck", count=1)
        outcome = self.equip(2, [1,3,4])["overload"]
        self.assertEqual((outcome["damage"], outcome["lot"]), (7,"band0"))
        self.assertEqual(self.worker()["resources"]["hp"], 17)
        self.assertEqual(c.sheet(self.db,"pc")["arcane_load"],12)
        self.assertFalse(self.db.execute("SELECT * FROM overload").fetchone())
        self.restore()
        self.tx("set_binding", lot="band0", binding=dict(id="band0",version=1), enabled=True,
                accept_hazard=True, faces=[20])
        with self.assertRaises(ValueError):
            self.tx("set_binding", lot="band0", binding=dict(id="band0",version=1), enabled=True)
        self.tx("set_binding", lot="band1", binding=dict(id="band1",version=1), enabled=False)
        self.assertEqual(eq.lot(self.worker(),"band1")["disabled"]["band1"], "manual")
        self.assertFalse(self.db.execute("SELECT * FROM overload").fetchone())

    def test_critical_recurrence_restore_and_safe_removal(self):
        self.setup_bands()
        self.equip(2, [20])
        self.equip(3, [20])
        self.assertEqual(c.sheet(self.db,"pc")["magical_resistance"],8)
        self.assertEqual(self.db.execute("SELECT count(*) FROM overload").fetchone()[0],1)
        self.restore()
        self.tx("advance", actor=None, public=None, seconds=599)
        self.tx("advance", actor=None, public=None, seconds=1, faces=[1,1,1,1,1])
        self.assertEqual(self.worker()["resources"]["hp"],20)
        self.assertEqual(self.db.execute("SELECT due FROM overload").fetchone()[0],1200)
        self.tx("move_item", lot="band2", count=1, location="carried")
        self.tx("advance", actor=None, public=None, seconds=1200)
        self.assertEqual(self.worker()["resources"]["hp"],20)
        self.assertEqual(self.db.execute("SELECT count(*) FROM overload_history").fetchone()[0],3)
        portable.validate(self.db)

    def test_critical_lethal_check_uses_injury_and_survival_system(self):
        self.setup_bands()
        self.equip(2, [20])
        result = self.equip(3, [1,6,6,6,6,1])
        self.assertEqual(result["overload"]["damage"], 24)
        self.assertEqual(self.worker()["life"], "dying")
        self.assertEqual(self.worker()["wounds"], ["acute"])
        self.tx("advance", actor=None, public=None, seconds=18)
        self.assertEqual(self.worker()["life"], "dead")
        self.assertFalse(self.db.execute("SELECT * FROM overload").fetchone())
        portable.validate(self.db)

    def test_armor_excluded_and_active_arcane_ward_applied(self):
        self.setup_bands()
        actor = self.worker()
        actor["gear"].append(dict(entry=ref("armor"), location="torso", count=1))
        actor["carried_g"] = eq.mass(self.db,actor)
        encounter.save(self.db,"pc",actor)
        self.db.execute("INSERT INTO scheduled VALUES('ward',100,'private',0,0,0)")
        self.db.execute("INSERT INTO effect VALUES('ward','pc','pc','fixture.spell',1,'ward:arcane',2,0,'ward')")
        result = self.equip(2, [1,4,4])
        self.assertEqual(result["overload"]["damage"], 6)

    def test_timed_rest_does_not_overwrite_event_damage(self):
        self.setup_bands()
        self.equip(2,[20])
        result = self.tx("rest", public=None, seconds=28800, safe=True, faces=[1,4,4])
        self.assertEqual((result["seconds"], self.worker()["resources"]["hp"]), (600,16))
        self.assertIsNone(self.worker()["rest_until"])
        portable.validate(self.db)

    def test_unkindled_access_and_capacity_change(self):
        self.setup_bands()
        actor = self.worker()
        actor.update(aptitude="Unkindled", affinities=[], spells=[], mastery={})
        actor["resources"]["mp"] = None
        encounter.save(self.db, "pc", actor)
        self.assertEqual(c.derived(self.db, actor)["effective"]["CHA"], 2)
        self.equip(2, [20])
        actor = self.worker()
        actor["stats"]["SPI"] = 1
        actor["stats"]["INT"] = 1
        c.clamp(self.db, actor, "pc")
        encounter.save(self.db, "pc", actor)
        self.assertFalse(self.db.execute("SELECT * FROM overload").fetchone())

    def test_backlash_requires_control_and_learned_spell_needs_no_check(self):
        from engine import spells
        self.setup_bands()
        self.equip(2, [20])
        spell = k.lookup(self.db, "fixture.spell")
        spell["version"] = 2
        program = dict(resolve="automatic",range_m=0,requirements=[],effect=spells.program_effect("cosmetic"))
        program["modifications"] = {"change":dict(degree="minor",effect=spells.program_effect("cosmetic"))}
        spell["data"].update(program=program,concentration=False,requirements=[],currents=["Arcane"])
        author.author_import(self.db, [spell])
        actor = self.worker()
        actor["spells"] = [dict(id=spell["id"],version=2)]
        encounter.save(self.db,"pc",actor)
        args = dict(spell=actor["spells"][0],target="pc",requirements=[],distance_m=0,vitality=False)
        self.assertTrue(self.tx("cast",**args)["applied"])
        with self.assertRaises(ValueError):
            self.tx("cast",**args,backlash=True)
        failed = self.tx("cast",**args,modification="change", binary="threshold", backlash=True,faces=[20,1,3])
        self.assertFalse(failed["applied"])
        self.assertEqual(failed["backlash"],3)
        self.assertEqual(self.worker()["resources"]["hp"],21)

    def test_item_capacity_independent_of_suppression(self):
        self.setup_bands()
        actor = self.worker()
        g = eq.lot(actor,"band0")
        g["disabled"] = {"band0":"manual"}
        g["enchants"].append(ref("enchantment"))
        with self.assertRaises(ValueError):
            encounter.save(self.db, "pc", actor)


class BindingWork(Fixture):
    def prepare(self, energy, **extras):
        from engine import bindings
        record = k.lookup(self.db, "fixture.enchantment")
        record.update(id="test.power")
        record["data"]["binding"].update(toggle=True, energy=energy, **extras)
        author.author_import(self.db, [record])
        actor = self.worker()
        self.bound = dict(id=record["id"], version=1)
        item = eq.lot(actor, "fixture.equipment")
        item.update(location="neck", enchants=[self.bound], energy={record["id"]:bindings.new_state(self.db)})
        encounter.save(self.db, "pc", actor)

    def activate(self, **kwargs):
        return self.tx("activate_binding", lot="fixture.equipment", binding=self.bound, **kwargs)

    def charges(self):
        return eq.inventory(self.db, self.worker())["lots"][0]["energy"]["test.power"]

    def test_recharge_sequential_pause_active_and_restore(self):
        self.prepare(dict(type="charges", requires_personal_mp=False, max_charges=3, cost_per_activation=1,
                          initial_charges=0, recharge_method="natural", hours_per_charge=1,
                          recharge_sequential=True, recharge_while_intact_and_inactive=True))
        with self.assertRaises(ValueError):
            self.activate()
        self.tx("advance", actor=None, public=None, seconds=5400)
        self.assertEqual(self.charges()["charges"], 1)
        self.activate()
        self.tx("advance", actor=None, public=None, seconds=7200)
        self.assertEqual(self.charges()["charges"], 0)
        self.tx("set_binding", lot="fixture.equipment", binding=self.bound, enabled=False)
        self.restore()
        self.tx("advance", actor=None, public=None, seconds=1800)
        self.assertEqual(self.charges()["charges"], 1)
        self.tx("wear_item", lot="fixture.equipment", points=80, event="deliberate")
        self.tx("advance", actor=None, public=None, seconds=9000)
        self.assertEqual(self.charges()["charges"], 1)

    def test_personal_activation_failure_pays_once_and_no_substitution(self):
        self.prepare(dict(type="personal_mana", requires_personal_mp=True, activation_mp=5,
                          vitality_substitution=False, reservoir_substitution=False), control_dc=15)
        initial = self.worker()["resources"]["mp"]
        self.assertFalse(self.activate(faces=[2])["activated"])
        self.assertEqual(self.worker()["resources"]["mp"], initial-5)
        with self.assertRaises(ValueError):
            self.activate(vitality=True)
        self.activate(faces=[19])
        self.assertEqual(self.worker()["resources"]["mp"], initial-10)
        self.tx("set_binding", lot="fixture.equipment", binding=self.bound, enabled=False)
        with self.assertRaises(ValueError):
            self.activate()
        self.assertEqual(self.worker()["resources"]["hp"], 24)

    def test_experimental_overbinding_consent_success_and_risk(self):
        actor = self.worker()
        item = eq.lot(actor, "fixture.weapon")
        item["quality"] = "crude"
        encounter.save(self.db, "pc", actor)
        pattern = k.lookup(self.db, "fixture.enchant")
        pattern["id"] = "fixture.experiment"
        pattern["data"]["production"]["risk"] = dict(vessel=ref("weapon"), excess=1,
            review="synthetic consent test", severe="destroy", instability="singular excess")
        author.author_import(self.db, [pattern])
        self.tx("learn_recipe", recipe=ref("experiment"), source="fixture")
        args = dict(recipe=ref("experiment"), project="ex", station="fixture.equipment",
                    batch=1, quality="crude", vessel="fixture.weapon")
        before = list(self.db.iterdump())
        with self.assertRaises(ValueError):
            self.tx("start_project", **args)
        self.assertEqual(before, list(self.db.iterdump()))
        self.assertEqual(self.tx("start_project", **args, accept_risk=True)["spent_mp"], 2)
        self.tx("work_project", project="ex", seconds=7200)
        self.tx("finish_project", project="ex", faces=[20])
        self.restore()
        item = eq.lot(self.worker(), "fixture.weapon")
        self.assertEqual(eq.item_info(self.db, item)["capacity"], 1)
        self.assertEqual(item["experiment"]["result"], "bound")
        actor = self.worker()
        eq.lot(actor, "fixture.weapon")["experiment"]["instability"] = "tampered"
        with self.assertRaises(ValueError):
            encounter.save(self.db, "pc", actor)

    def test_reviewed_salvage_cannot_duplicate_outputs(self):
        recipe = k.lookup(self.db, "fixture.recipe")
        recipe["id"] = "fixture.salvage"
        plan = recipe["data"]["production"]
        plan["salvage"] = [dict(entry=ref("material"),count=3)]
        with self.assertRaises(ValueError):
            author.author_import(self.db, [recipe])
        plan["salvage"][0]["count"] = 1
        plan["base_dc"] = 22
        author.author_import(self.db, [recipe])
        self.tx("learn_recipe",recipe=ref("salvage"),source="test")
        self.tx("start_project",project="s",recipe=ref("salvage"),quality="standard",batch=2,station="fixture.equipment")
        self.tx("work_project",project="s",seconds=120)
        out = self.tx("finish_project",project="s",faces=[1])
        self.assertEqual(out["status"],"failed")
        self.assertEqual(eq.lot(self.worker(),"salvage/s/0")["count"],2)
        with self.assertRaises(ValueError):
            self.tx("finish_project",project="s",faces=[1])
        self.assertFalse(any(g["entry"] == ref("consumable") for g in self.worker()["gear"]))

    def test_populated_tree_ownership_and_collision_rollback(self):
        self.make("npc")
        self.tx("move_item", lot="fixture.material", count=1, new_lot="child", location="inside/fixture.equipment")
        self.tx("move_item", actor="npc", lot="fixture.material", count=1, new_lot="child", location="pouch")
        args = dict(lot="fixture.equipment", target="npc", count=1, new_lot="bag")
        with self.assertRaises(ValueError):
            self.tx("transfer_item", **args)
        self.assertEqual(eq.where(eq.lot(self.worker(),"child")), "inside/fixture.equipment")
        self.make("other")
        self.tx("transfer_item", **(args | dict(target="other")))
        self.assertEqual(eq.where(eq.lot(self.worker("other"), "child")), "inside/bag")
        self.assertFalse(any(eq.identity(g) == "child" for g in self.worker()["gear"]))
        portable.validate(self.db)

    def test_six_price_revisions_are_additive_and_idempotent(self):
        path = ROOT/"review/Caldris-Equipment-Materials-v0.1.zip"
        eq.import_equipment(self.db, path)
        eq.import_equipment(self.db, path)
        prices = json.loads((ROOT/"catalogues/reference-prices-v2.json").read_text())
        self.assertEqual([v["approved"] for v in prices.values()], [2700,4580,3920,3560,7190,460])
        for key, values in prices.items():
            old = k.lookup(self.db, key, 1)
            current = k.lookup(self.db, key)
            self.assertEqual(old["data"]["price_c"], values["prior"])
            self.assertEqual(current["data"]["price_c"], values["approved"])
            self.assertEqual(current["data"]["profile"]["base_price_copper"], values["approved"])
            self.assertEqual(current["version"], 2)
        portable.validate(self.db)

    def test_exact_composite_bill_quality_and_partial_rejection(self):
        actor = self.worker()
        materials = []
        for name in ("fiber","resin"):
            mat = k.lookup(self.db, "fixture.material")
            mat["id"] = ref(name)["id"]
            mat["data"]["sale_unit"] = "kg"
            materials.append(mat)
            actor["gear"].append(dict(entry=ref(name), count=1))
        plan = k.lookup(self.db, "fixture.recipe")
        plan["id"] = "fixture.alternate"
        plan["data"]["production"]["composite"] = dict(
            replaces=plan["data"]["inputs"][0], properties=["synthetic equivalent"], quality_limit="standard",
            components=[dict(entry=ref("fiber"),count=0,micros=750000),dict(entry=ref("resin"),count=0,micros=250000)])
        author.author_import(self.db, materials+[plan])
        actor["carried_g"] = eq.mass(self.db,actor)
        encounter.save(self.db,"pc",actor)
        self.tx("learn_recipe", recipe=ref("alternate"), source="fixture")
        args = dict(project="composite",recipe=ref("alternate"),station="fixture.equipment",composite=True,batch=1)
        with self.assertRaises(ValueError):
            self.tx("start_project", quality="fine", **args)
        self.tx("start_project", quality="standard", **args)
        self.assertEqual(eq.lot(self.worker(),"fixture.fiber")["micros"],250000)
        self.assertEqual(eq.lot(self.worker(),"fixture.resin")["micros"],750000)
        self.assertEqual(eq.lot(self.worker(),"fixture.material")["count"],15)
        self.tx("work_project",project="composite",seconds=60)
        self.assertEqual(self.tx("finish_project",project="composite",faces=[20])["quality"],"standard")

    def test_workshop_loss_interrupts_queued_work(self):
        self.tx("learn_recipe",recipe=ref("alchemy"),source="fixture")
        self.tx("start_project",project="a",recipe=ref("alchemy"),station="fixture.equipment",batch=1,quality="standard")
        self.tx("queue_project",project="a",seconds=600)
        self.tx("advance",actor=None,public=None,seconds=120)
        self.dm("damage_item",owner="pc",lot="fixture.equipment",points=80,event="deliberate")
        self.tx("advance",actor=None,public=None,seconds=600)
        self.assertEqual(self.worker()["projects"]["a"]["worked"],120)
        with self.assertRaises(ValueError):
            self.tx("work_project",project="a",seconds=60)

    def test_trade_collects_quoted_fees_in_same_transaction(self):
        self.books()
        self.offer(fee_account="bank", fee=3, modifier=100)
        q = self.trade()
        quote = commerce.market_quote(self.db, q)
        self.assertEqual(quote["customer_pays"], 5)
        before = list(self.db.iterdump())
        with self.assertRaises(ValueError):
            self.tx("trade", accepted_copper=2, **q)
        self.assertEqual(before, list(self.db.iterdump()))
        self.tx("trade",accepted_copper=2,accepted_fees=3,**q)
        self.assertEqual(accounts.finances(self.db, "npc", "bank")["balance"],3)
        portable.validate(self.db)

    def test_concurrent_contracts_preserve_order_and_failed_payment(self):
        self.books(23)
        self.batch(self.contract(periods=5, amount=4), self.contract(id="wages", periods=5, amount=6, category="wages"))
        out = self.tx("advance",actor=None,public=None,seconds=999)
        self.assertEqual(out["seconds"],30)
        self.assertEqual(accounts.finances(self.db,"pc","workshop")["balance"],3)
        self.assertEqual(accounts.finances(self.db,"npc","bank")["balance"],20)
        self.assertEqual(self.db.execute("SELECT count(*) FROM obligation WHERE status='default'").fetchone()[0],2)
        self.restore()

    def test_two_weapons_charge_wearer_only(self):
        actor = self.worker()
        edge = k.lookup(self.db, "fixture.enchantment")
        edge["id"] = "fixture.edge"
        edge["data"].update(wearer_load=0,binding=dict(scope="intrinsic",group="edge",damage_flat=2))
        blade = k.lookup(self.db, "fixture.weapon")
        blade.update(id="fixture.blade")
        blade["data"].update(properties=[]);blade["data"]["profile"]["id"]=blade["id"]
        author.author_import(self.db, [edge,blade])
        for hand in ("left","right"):
            actor["gear"].append(dict(lot=hand,entry=ref("blade"),count=1,location=hand,
                                      enchants=[ref("edge"),ref("enchantment")]))
        actor["carried_g"] = eq.mass(self.db, actor)
        encounter.save(self.db, "pc", actor)
        view = c.derived(self.db, actor)
        self.assertEqual((view["arcane_load"],view["effective"]["SPI"]),(4,2))
        self.assertEqual(eq.weapon_bonus(self.db,eq.lot(actor,"left"))[1],2)

    def test_respec_cannot_spend_reserved_coins(self):
        actor = self.worker()
        actor["copper"] = 25
        encounter.save(self.db, "pc", actor)
        self.make("npc")
        self.offer(side="ask",channel="wholesale",modifier=60)
        self.tx("trade", accepted_copper=1, **self.trade())
        actor = self.worker()
        actor["copper"] = 25
        encounter.save(self.db, "pc", actor)
        plan = {"mode":"perks"}
        self.assertFalse(c.respec_plan(self.db,actor,plan,"pc")["affordable"])
        with self.assertRaises(ValueError):
            self.tx("respec",public=None,plan=plan,accept_price_c=25)

    def test_experimental_destruction_follows_declared_severe_program(self):
        actor = self.worker()
        eq.lot(actor, "fixture.weapon")["quality"] = "crude"
        encounter.save(self.db, "pc", actor)
        pattern = k.lookup(self.db, "fixture.enchant")
        pattern["id"] = "fixture.destroy"
        pattern["data"]["production"]["risk"] = dict(vessel=ref("weapon"), excess=1,
            review="synthetic procedure", severe="destroy", instability="single unstable binding")
        author.author_import(self.db, [pattern])
        self.tx("learn_recipe", recipe=ref("destroy"), source="fixture")
        self.tx("start_project", recipe=ref("destroy"), project="risk", station="fixture.equipment",
                batch=1, quality="crude", vessel="fixture.weapon", accept_risk=True)
        self.tx("work_project",project="risk",seconds=7200)
        result = self.tx("finish_project",project="risk",faces=[1])
        self.assertEqual(result["risk_result"],"destroy")
        self.assertFalse(any(g["entry"] == ref("weapon") for g in self.worker()["gear"]))
        portable.validate(self.db)

    def test_business_residual_payable_blocks_closure_and_automated_spending(self):
        self.books()
        self.tx("deposit",actor="npc",account="bank",amount=2,public=None)
        self.offer(side="bid",channel="merchant",modifier=60,limit=dict(count=1),account="bank")
        self.tx("trade",**self.trade(reverse=True),accepted_copper=1)
        self.assertEqual(accounts.finances(self.db,"npc","bank")["payable_copper"],"0.2")
        self.batch(self.contract(debit="bank",credit="workshop",amount=1,periods=1))
        self.tx("advance",actor=None,public=None,seconds=10)
        self.assertEqual(accounts.finances(self.db,"npc","bank")["obligations"][0]["status"],"default")
        self.tx("answer",actor=None,public=None,id=k.state(self.db)["waiting"],choice="adjudicate")
        self.dm("resolve_default",id="secret-rent",disposition="forgive",authority="pc",resolution="Payment suspended")
        with self.assertRaises(ValueError):
            self.tx("withdraw", actor="npc",account="bank",amount=1,public=None)
        self.dm("authorize_credit",kind="account",party="bank",limit_copper=1,authority="credit for fractional debt")
        self.tx("withdraw",actor="npc",account="bank",amount=1,public=None)
        with self.assertRaises(ValueError):
            self.dm("close_account",id="bank",owner="npc",reason="close")
        portable.validate(self.db)
