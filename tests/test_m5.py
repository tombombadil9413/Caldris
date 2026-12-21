"""End-to-end M5 actions against the synthetic M4 inventory and character fixtures."""
import json
import sqlite3
import subprocess
import sys
import unittest

import test_m4
from engine import accounts, author, characters, commerce, encounter, equipment, kernel, portable, social
from test_m3 import Faces
from test_m4 import ROOT, ref


class Fixture(unittest.TestCase):
    setUp = test_m4.M4.setUp
    tx = test_m4.M4.tx
    make = test_m4.M4.make
    worker = test_m4.M4.worker

    def batch(self, *actions, dm=True, faces=()):
        rev = kernel.state(self.db)["revision"]
        request = dict(id=f"fixture-{rev}", expected_revision=rev, actions=list(actions))
        return kernel.transact(self.db, request, Faces(faces), dm=dm)["outcomes"]

    def dm(self, op, **kwargs):
        return self.batch(dict(op=op, **kwargs))[0]

    def books(self, balance=500):
        self.make("npc")
        for owner, key in (("pc", "workshop"), ("npc", "bank")):
            self.dm("open_account", id=key, owner=owner, kind="business", region="port", policy="Fixture")
        self.tx("deposit", public=None, account="workshop", amount=balance)

    def contract(self, **overrides):
        terms = dict(op="contract", id="secret-rent", debit="workshop", credit="bank",
                     amount=5, category="rent", due=10, interval=10, periods=100,
                     consequence="private default terms", notice="Payment missed")
        return terms | overrides

    def restore(self):
        portable.export(self.db, self.root/"save.zip")
        portable.restore(self.root/"save.zip", self.root/"resume")
        self.db = kernel.connect(self.root/"resume/state.sqlite")
        self.addCleanup(self.db.close)

    def offer(self, **overrides):
        terms = dict(op="open_offer", id="offer", merchant="npc", entry=ref("material"), side="ask",
                     quality="standard", channel="retail", availability=100, conditions=100,
                     modifier=110, limit=dict(count=10), reason="Ordinary conditions")
        return self.batch(terms | overrides)

    def trade(self, count=1, offer="offer", lot="fixture.material", delivery="received", reverse=False, **parts):
        buyer, seller = ("npc", "pc") if reverse else ("pc", "npc")
        line = dict(lot=lot, new_lot=delivery, count=count, offer=offer, **parts)
        return dict(actor="pc", buyer=buyer, seller=seller, lines=[line])


class Markets(Fixture):
    def test_market_quote_persistent_price_finite_stock_and_no_bypass(self):
        self.make("npc")
        self.offer(availability=150, conditions=125, limit=dict(count=3))
        query = self.trade(3)
        quote = commerce.market_quote(self.db, query)
        self.assertEqual(quote["settled_copper"], 12)
        self.assertEqual(quote, commerce.market_quote(self.db, query))
        before = [self.worker(w)["copper"] for w in ("pc", "npc")]
        with self.assertRaises(ValueError):
            self.tx("trade", accepted_copper=11, **query)
        self.tx("trade", accepted_copper=12, **query)
        self.assertEqual([self.worker(w)["copper"] for w in ("pc", "npc")], [before[0]-12, before[1]+12])
        self.assertEqual(equipment.lot(self.worker("npc"), "fixture.material")["count"], 12)
        with self.assertRaises(ValueError):
            self.tx("trade", accepted_copper=4, **self.trade(delivery="extra"))
        with self.assertRaises(ValueError):
            self.tx("purchase_materials", seller="npc", lines=[dict(lot="fixture.material", new_lot="cheap", count=1)], accepted_copper=2)
        self.assertEqual(self.db.execute("SELECT count(*) FROM dice").fetchone()[0], 0)
        portable.validate(self.db)

    def test_all_quality_prices_and_transaction_band_endpoints(self):
        self.make("npc")
        for channel, (low, high) in commerce.BANDS.items():
            side = "bid" if channel in ("merchant", "liquidation") else "ask"
            for percent in (low, high):
                self.offer(id=channel+str(percent), side=side, channel=channel, modifier=percent)
            for outside in (low - 1, high + 1):
                with self.assertRaises(ValueError):
                    self.offer(side=side, channel=channel, modifier=outside)
        seller = self.worker("npc")
        for quality, expected in zip(equipment.QUALITIES, (40,70,100,150,250,500)):
            equipment.lot(seller, "fixture.equipment")["quality"] = quality
            encounter.save(self.db, "npc", seller)
            self.offer(id=quality, quality=quality, entry=ref("equipment"), modifier=100)
            q = self.trade(offer=quality, lot="fixture.equipment")
            self.assertEqual(commerce.market_quote(self.db, q)["settled_copper"], expected)

    def test_explicit_appraisal_and_inventory_rollback(self):
        self.make("npc")
        self.offer(entry=ref("equipment"), appraisal=dict(seller="npc", lot="fixture.equipment",
                   history=5, material=10, enchantment=0, condition=-3), modifier=100)
        q = self.trade(lot="fixture.equipment")
        self.assertEqual(commerce.market_quote(self.db, q)["settled_copper"], 112)
        self.tx("wear_item", actor="npc", lot="fixture.equipment", points=1, event="ordinary")
        with self.assertRaises(ValueError):
            commerce.market_quote(self.db, q)
        self.offer(id="mixed")
        q = self.trade(6, "mixed")
        q["lines"].append(dict(lot="fixture.shield", new_lot="other", offer="mixed", count=5))
        before = list(self.db.iterdump())
        with self.assertRaises(ValueError):
            self.tx("trade", **q, accepted_copper=0)
        self.assertEqual(before, list(self.db.iterdump()))

    def test_business_demand_and_cash_conservation(self):
        self.books()
        self.offer(side="bid", channel="merchant", modifier=75, account="bank", limit=dict(count=2))
        query = self.trade(2, reverse=True)
        before = list(self.db.iterdump())
        with self.assertRaises(ValueError):
            self.tx("trade", accepted_copper=3, **query)
        self.assertEqual(before, list(self.db.iterdump()))
        self.tx("deposit", actor="npc", public=None, account="bank", amount=20)
        self.tx("trade", accepted_copper=3, **query)
        books = accounts.finances(self.db, "npc", "bank")
        self.assertEqual((books["balance"], books["net"], books["expenses"]), (17, -3, {"materials":3}))
        self.offer(id="back", account="bank", modifier=100)
        self.tx("trade", accepted_copper=4, **self.trade(2, offer="back", lot="received"))
        self.assertEqual(accounts.finances(self.db, "npc", "bank")["net"], 1)
        self.restore()
        self.assertEqual(accounts.finances(self.db, "npc", "bank")["balance"], 21)

    def test_fractional_market_carry_survives_restore_and_split(self):
        self.make("npc")
        record = kernel.lookup(self.db, "fixture.material")
        record["version"] = 2
        record["data"].update(sale_unit="kg", price_c=7)
        author.author_import(self.db, [record])
        entry = dict(id="fixture.material", version=2)
        seller = self.worker("npc")
        seller["gear"].append(dict(entry=entry, count=1, lot="bulk"))
        seller["carried_g"] = equipment.mass(self.db, seller)
        encounter.save(self.db, "npc", seller)
        self.offer(entry=entry, availability=109, conditions=93, modifier=117, limit=dict(count=1))
        whole = commerce.market_quote(self.db, self.trade(lot="bulk"))["settled_copper"]
        paid = 0
        for i, micros in enumerate((1, 333333, 666666)):
            query = self.trade(0, lot="bulk", delivery=f"part{i}", micros=micros)
            cost = commerce.market_quote(self.db, query)["settled_copper"]
            paid += self.tx("trade", accepted_copper=cost, **query)["settled_copper"]
            if i == 0:
                self.assertNotEqual(self.db.execute("SELECT fraction FROM settlement_remainder").fetchone()[0], 0)
                self.restore()
        self.assertEqual((whole, paid), (8, 8))


class Accounting(Fixture):
    def test_denominations_delegation_and_replay(self):
        self.assertEqual(accounts.denominations(1020304), dict(platinum=1, gold=2, silver=3, copper=4))
        self.books()
        transfer = dict(op="book_transfer", actor="npc", debit="workshop", credit="bank", category="wages", amount=150, reason="shift")
        with self.assertRaises(ValueError):
            self.batch(transfer)
        self.dm("assign_manager", owner="pc", id="workshop", manager="npc")
        with self.assertRaises(ValueError):
            self.batch(transfer, dm=False)
        rev = kernel.state(self.db)["revision"]
        request = dict(id="payroll", expected_revision=rev, actions=[transfer])
        receipt = kernel.transact(self.db, request, dm=True)
        self.restore()
        self.assertEqual(kernel.transact(self.db, request, dm=True), receipt)
        self.tx("withdraw", public=None, account="workshop", amount=20)
        view = accounts.finances(self.db, "pc", "workshop")
        self.assertEqual((view["net"], view["balance"]), (-150, 330))
        with self.assertRaises(ValueError):
            accounts.finances(self.db, "npc", "workshop")
        with self.assertRaises(ValueError):
            self.tx("withdraw", actor="npc", public=None, account="workshop", amount=1)
        self.db.execute("UPDATE account SET balance='700' WHERE id='bank'")
        with self.assertRaises(ValueError):
            portable.validate(self.db)

    def test_aggregated_periods_and_first_unfunded_instant(self):
        self.books(125)
        self.batch(self.contract())
        out = self.tx("advance", actor=None, public=None, seconds=5000)
        self.assertEqual(out["seconds"], 260)
        self.assertTrue(out["decision_required"])
        self.assertNotIn("secret", json.dumps(out))
        self.assertEqual(self.db.execute("SELECT periods FROM posting WHERE category='rent'").fetchone()[0], 25)
        self.assertEqual(accounts.finances(self.db, "npc", "bank")["balance"], 125)
        self.restore()
        self.tx("answer", actor=None, public=None, id=kernel.state(self.db)["waiting"], choice="review")
        self.dm("resolve_default", id="secret-rent", disposition="forgive", authority="npc", resolution="Arrears adjudicated")
        self.assertFalse(accounts.finances(self.db, "pc", "workshop")["obligations"])

    def test_intervening_deadline_and_automatic_payment_priority(self):
        self.books()
        self.batch(self.contract())
        self.tx("schedule", actor=None, id="appointment", due=50, decision=True, notice="Meet")
        result = self.tx("advance", actor=None, public=None, seconds=1000)
        self.assertEqual(result["seconds"], 50)
        self.assertEqual(accounts.finances(self.db, "pc", "workshop")["balance"], 475)
        self.tx("answer", actor=None, public=None, id="appointment", choice="resume")
        self.tx("advance", actor=None, public=None, seconds=950)
        self.assertEqual(accounts.finances(self.db, "pc", "workshop")["balance"], 0)
        self.assertEqual(self.db.execute("SELECT count(*) FROM posting WHERE category='rent'").fetchone()[0], 3)
        portable.validate(self.db)

    def test_lease_sale_and_atomic_title(self):
        self.books()
        self.dm("register_property", id="farm", owner="npc", place=ref("place"), kind="agricultural")
        self.dm("lease_property", id="farm", owner="npc", tenant="pc", contract=self.contract(periods=2))
        sale = dict(op="transfer_title", id="farm", owner="npc", recipient="pc", basis="sale",
                    sale=dict(debit="workshop", credit="bank", amount=500))
        with self.assertRaises(ValueError):
            self.batch(sale)
        self.tx("advance", actor=None, public=None, seconds=20)
        self.dm("end_lease", id="farm", owner="npc", reason="completed")
        with self.assertRaises(ValueError):
            self.batch(sale)
        self.assertEqual(accounts.finances(self.db, "npc")["property"][0]["owner"], "npc")
        sale["sale"]["amount"] = 490
        self.batch(sale)
        self.assertEqual(accounts.finances(self.db, "pc")["property"][0]["owner"], "pc")
        self.assertEqual(accounts.finances(self.db, "pc", "workshop")["net"], -10)
        portable.validate(self.db)

    def test_private_default_and_reserved_scheduler(self):
        self.books(20)
        terms = self.contract(amount=50)
        del terms["notice"]
        self.batch(terms)
        with self.assertRaises(ValueError):
            self.tx("schedule", actor=None, id="obligation/forged", due=3, notice="external", decision=False)
        out = self.tx("advance", actor=None, public=None, seconds=1000)
        self.assertEqual(out, dict(seconds=1000, decision_required=False, notices=[]))
        self.assertEqual(accounts.finances(self.db, "pc", "workshop")["obligations"][0]["status"], "default")


class Society(Fixture):
    def setUp(self):
        super().setUp()
        self.dm("persona", id="hero", profile=dict(name="Hero"), sheet="pc")
        self.dm("persona", id="witness", profile=dict(name="W", secrets="private ledger"))
        self.dm("persona", id="other", profile=dict(name="O"))

    def memory(self, event="a", observer="witness", **overrides):
        data = dict(participants=["hero", "witness"], fact="private conversation", certainty="firsthand",
                    source="meeting", significance="meaningful", consequences="confidence", confidential=True)
        return dict(op="remember", observer=observer, event=event, memory=data | overrides)

    def change(self, event="a", **overrides):
        data = dict(magnitude="meaningful", delta=dict(trust=5, respect=-3), reason="promise", kind="gift", stimulus="flowers")
        return dict(op="relate", observer="witness", subject="hero", event=event, change=data | overrides)

    def test_private_memory_direction_cache_and_disclosure(self):
        query = dict(observer="witness", subject="hero", event="a")
        cache = social.dm_context(self.db, query)["cache"]
        other = social.dm_context(self.db, dict(observer="other"))["cache"]
        self.assertEqual(self.batch(self.memory(), self.change()), [{"concealed": True}]*2)
        result = social.dm_context(self.db, query | dict(cached=cache))
        self.assertEqual(result["relationship"]["trust"], 5)
        self.assertTrue(social.dm_context(self.db, dict(observer="other", cached=other))["unchanged"])
        self.assertIsNone(social.dm_context(self.db, dict(observer="hero", subject="witness", event="a"))["relationship"])
        self.assertIsNone(social.dm_context(self.db, dict(observer="other", event="a"))["memory"])
        self.assertEqual(social.relationships(self.db, "pc")["observations"], [])
        self.dm("social_observation", viewer="pc", id="private-id", kind="relationship",
                display="Cautious", observed="W hesitated before replying.")
        self.restore()
        visible = kernel.encode(social.relationships(self.db, "pc"))
        self.assertIn("hesitated", visible)
        for secret in ("private", "trust", "respect", "5", "hero", "promise"):
            self.assertNotIn(secret, visible)
        restored=social.dm_context(self.db, query)
        self.assertNotEqual(restored.pop("cache"),result.pop("cache"))
        self.assertEqual(restored,result)

    def test_provenance_and_duplicate_stimulus(self):
        with self.assertRaises(ValueError):
            self.batch(self.memory(observer="other"))
        self.batch(self.memory(), self.change())
        with self.assertRaises((ValueError, sqlite3.IntegrityError)):
            self.batch(self.memory(event="b"), self.change(event="b"))
        self.assertIsNone(social.dm_context(self.db, dict(observer="witness", event="b"))["memory"])
        self.batch(self.memory(observer="other", certainty="reported", from_observer="witness", from_event="a", transmission=dict(mode="quotation", opportunity="meeting", source_fact="private conversation")))
        with self.assertRaises(ValueError):
            self.batch(self.memory(event="c", observer="other", certainty="rumored", from_observer="hero", from_event="a"))
        portable.validate(self.db)

    def test_autonomy_dice_and_hidden_retries(self):
        self.dm("attend",id="witness",place=self.worker()["place"]["id"],basis="meeting")
        terms = dict(op="social_request", actor="pc", target="witness", public=True, reason="request access")
        for rule in ("acceptable", "unacceptable"):
            self.assertEqual(self.batch(terms | dict(feasibility=rule))[0]["accepted"], rule == "acceptable")
        self.assertEqual(self.db.execute("SELECT count(*) FROM dice").fetchone()[0], 0)
        check = dict(skill="Commerce", modifier=0, dc=17, stakes="concession")
        with self.assertRaises(ValueError):
            self.batch(terms | dict(feasibility="unacceptable", check=check))
        action = terms | dict(feasibility="negotiable", check=check, public=False)
        rev = kernel.state(self.db)["revision"]
        request = dict(id="bargain", expected_revision=rev, actions=[action])
        result = kernel.transact(self.db, request, Faces([14]), dm=True)
        self.assertEqual(result["outcomes"], [dict(concealed=True)])
        self.assertEqual(result, kernel.transact(self.db, request, Faces([]), dm=True))
        with self.assertRaises(ValueError):
            kernel.transact(self.db, request)
        self.assertEqual(self.db.execute("SELECT count(*) FROM dice").fetchone()[0], 1)

    def test_bounds_and_corruption(self):
        for change in (dict(delta={"fear":-6}), dict(delta={"trust":7}), dict(delta={"trust":True})):
            with self.assertRaises(ValueError):
                self.batch(self.memory(), self.change(**change))
        self.batch(self.memory(), self.change())
        self.db.execute("UPDATE relationship SET trust=6")
        with self.assertRaises(ValueError):
            portable.validate(self.db)

    def test_faction_membership_standing_and_local_case(self):
        for low, high, band in ((-100,-80,"despised"),(-79,-50,"hostile"),(-49,-20,"disliked"),
                                (-19,19,"neutral"),(20,49,"respected"),(50,79,"esteemed"),(80,100,"revered")):
            self.assertEqual([social.standing(low), social.standing(high)], [band, band])
        self.dm("faction", id="guild", profile=dict.fromkeys(social.FACTION, "synthetic"))
        self.dm("membership", faction="guild", member="hero", rank="member", title="Fellow", basis="Service", voluntary=True)
        self.dm("reputation", subject="hero", kind="faction", scope="guild", standing=50, fame="local", basis="witness")
        self.dm("reputation", subject="hero", kind="regional", scope="port", standing=-50, fame="unknown", basis="report")
        self.dm("reputation", subject="hero", kind="professional", scope="trade", standing="recognized", fame="local", basis="work")
        result = social.dm_context(self.db, dict(faction="guild", member="hero"))
        self.assertEqual(result["standing"]["description"], "esteemed")
        self.assertEqual(result["membership"]["title"], "Fellow")
        details = dict(status="suspected", law="local law", evidence="secret", witnesses=["witness"],
                       enforcement="pending", consequences="fine")
        self.dm("local_case", jurisdiction="port", id="theft", subject="hero", details=details)
        self.assertEqual(social.dm_context(self.db, dict(jurisdiction="other", case="theft")), {"case":None})
        self.assertEqual(social.relationships(self.db, "pc")["observations"], [])
        self.restore()
        self.assertEqual(social.dm_context(self.db, dict(jurisdiction="port", case="theft"))["details"], details)


class Transfer(Fixture):
    def test_m41_staging_upgrade_cli_and_restore(self):
        old = self.root/"old"
        portable.restore(ROOT/"checkpoint/Caldris-6.0-master-M4.1-staging.zip", old)
        source = old/"state.sqlite"
        original = source.read_bytes()
        destination = self.root/"upgraded"
        step = subprocess.check_output([sys.executable, str(ROOT/"caldris.py"), "--db", str(source),
                                        "migrate-m41", str(destination)], text=True)
        self.assertEqual(json.loads(step)["schema"], 11)   # round two: the migration ends at the current schema
        self.assertEqual(source.read_bytes(), original)
        self.db = kernel.connect(destination)
        self.addCleanup(self.db.close)
        self.restore()
        self.assertEqual(self.db.execute("SELECT count(*) FROM content").fetchone()[0], 1316)
        self.assertEqual(kernel.state(self.db)["mode"], "staging")
        with self.assertRaises(ValueError):
            self.dm("persona", id="blocked", profile=dict(name="test"))
