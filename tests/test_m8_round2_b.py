"""Round 2 production and bound-storage contracts on synthetic fixtures."""
from contextlib import closing
import json
import unittest

from engine import bindings, characters as c, encounter, equipment as eq, kernel as k
from engine import portable, professions, quantities as q
from test_m3 import Faces
import test_m8_stream_b as helpers


ref = helpers.ref


class Round2(unittest.TestCase):
    setUp = helpers.StreamB.setUp
    setUp_m4 = helpers.StreamB.setUp_m4
    tx = helpers.StreamB.tx
    make = helpers.StreamB.make
    give = helpers.StreamB.give
    held = helpers.StreamB.held
    document = helpers.StreamB.document
    request = helpers.StreamB.request

    def workshop(self):
        self.db.executescript((helpers.prod_tests.ROOT / "review/m8/parallel/ROUND2-FACILITY-SCHEMA.sql").read_text())
        self.admin(op="introduce_facility", id="demonstration", type=ref("bench"), place=ref("fixture.place"),
                   operator="pc", grade="basic", batch_limit=4, slots=1, operational=True)

    def admin(self, **terms):
        # Production routing for administrative operations belongs to the shared kernel.
        self.db.execute("BEGIN IMMEDIATE")
        try:
            result = professions.facility_admin(self.db, terms)
        except BaseException:
            self.db.rollback()
            raise
        self.db.commit()
        return result

    def grant(self, who, name, ends=None):
        window = {} if ends is None else {"ends": ends}
        self.admin(op="grant_facility", id=name, facility="demonstration", principal=who,
                   grantor="pc", begins=k.state(self.db)["seconds"], **window)
        return dict(kind="fixed", id="demonstration", type=ref("bench"), grant=name)

    def stock_edge(self, who):
        self.give(who, "weapon.dagger", "dagger")
        self.document(who, lambda actor: actor["gear"].append(
            q.put(dict(entry=ref("material.quartz"), lot="quartz"), 100_000)))
        self.tx("learn_recipe", actor=who, recipe=ref("binding.keen_edge"), source="Reviewed fixture lesson")
        return dict(project="edge", recipe=ref("binding.keen_edge"), vessel="dagger", quality="standard", batch=1)

    def test_binding_acquisition_fixed_capacity_and_expired_grant(self):
        self.workshop()
        self.make("npc")
        edge = self.stock_edge("pc")
        other_edge = self.stock_edge("npc")
        before = c.load(self.db, "pc")["resources"]["mp"]
        station = self.grant("pc", "primary", ends=180)
        other = self.grant("npc", "secondary")
        with self.assertRaisesRegex(ValueError, "fixed workshop"):
            self.tx("start_project", station="fixture.equipment", **edge)
        self.assertEqual(self.tx("start_project", station=station, **edge)["spent_mp"], 2)
        self.assertEqual(self.held("pc", "material.quartz"), 50_000)
        self.assertEqual(c.load(self.db, "pc")["resources"]["mp"], before - 2)
        self.assertEqual(self.tx("queue_project", project="edge", seconds=300)["assignment"]["due"], 180)
        revision = k.state(self.db)["revision"]
        with self.assertRaisesRegex(ValueError, "no free slot"):
            self.tx("start_project", actor="npc", station=other, **other_edge)
        self.assertEqual(k.state(self.db)["revision"], revision)
        self.assertEqual(self.held("npc", "material.quartz"), 100_000)
        self.tx("advance", actor=None, public=None, seconds=225)
        actor = c.load(self.db, "pc")
        self.assertEqual(actor["projects"]["edge"]["worked"], 180)
        self.assertNotIn("assigned_work", actor)
        self.assertFalse(self.db.execute("SELECT 1 FROM facility_claim").fetchone())
        with self.assertRaisesRegex(ValueError, "grant expired"):
            self.tx("work_project", project="edge", seconds=1)
        self.tx("start_project", actor="npc", station=other, **other_edge)
        self.grant("pc", "replacement")
        self.tx("renew_project_grant", project="edge", grant="replacement")
        self.tx("work_project", project="edge", seconds=7020)
        request = dict(op="finish_project", actor="pc", project="edge", public=True)
        replay, done = self.request(request, "complete", faces=[15])
        self.assertEqual(done["outcomes"][0]["status"], "complete")
        self.assertEqual(k.transact(self.db, replay, Faces([])), done)
        self.assertEqual(eq.lot(c.load(self.db, "pc"), "dagger")["enchants"], [ref("enchant.keen_edge")])
        self.assertEqual(self.held("pc", "material.quartz"), 50_000)
        professions.audit_facilities(self.db)

    def test_revocation_settles_and_releases_without_new_debits(self):
        self.workshop()
        self.tx("start_project", station=self.grant("pc", "primary"), **self.stock_edge("pc"))
        self.tx("queue_project", project="edge", seconds=300)
        self.tx("advance", actor=None, public=None, seconds=90)
        self.admin(op="revoke_facility", grant="primary")
        actor = c.load(self.db, "pc")
        self.assertEqual(actor["projects"]["edge"]["worked"], 90)
        self.assertNotIn("assigned_work", actor)
        self.assertFalse(self.db.execute("SELECT 1 FROM facility_claim").fetchone())
        self.tx("advance", actor=None, public=None, seconds=300)
        self.assertEqual(c.load(self.db, "pc")["projects"]["edge"]["worked"], 90)
        self.assertEqual(self.held("pc", "material.quartz"), 50_000)

    def reservoir(self, *, who="pc", bindings_=("enchant.reservoir_i", "enchant.reservoir_ii")):
        self.give(who, "focus.arcane_lens_sphere", "store", quality="fine")
        self.document(who, lambda actor: eq.lot(actor, "store").update(enchants=[ref(key) for key in bindings_]))
        self.document(who, lambda actor: actor.update(affinities=["Arcane"]))

    def test_partial_charge_restore_replay_and_whole_lot_transfer(self):
        self.reservoir()
        self.make("npc")
        self.tx("schedule", actor=None, id="interruption", due=179, notice="Stop here", decision=True)
        before = c.load(self.db, "pc")["resources"]["mp"]
        req, out = self.request(dict(op="charge_bound_reservoir", actor="pc", lot="store", amount=3, public=True), "charge")
        self.assertEqual(out["outcomes"][0]["transferred"], 2)
        self.assertEqual(c.load(self.db, "pc")["resources"]["mp"], before - 2)
        saved = self.root / "bound.zip"
        receipt = portable.export(self.db, saved)
        portable.verified_restore(saved, self.root / "restored-bound", receipt)
        with closing(k.connect(self.root / "restored-bound/state.sqlite")) as restored:
            self.assertEqual(k.transact(restored, req, Faces([])), out)
            self.assertEqual(eq.lot(c.load(restored, "pc"), "store")["bound_mp"],
                             {"capacity": 10, "stored": 2, "stranded": 0})
        self.tx("answer", actor=None, public=None, id="interruption", choice="Continue")
        self.tx("transfer_item", lot="store", count=1, target="npc", new_lot="recipient")
        self.assertEqual(eq.lot(c.load(self.db, "npc"), "recipient")["bound_mp"]["stored"], 2)
        self.assertEqual(c.load(self.db, "npc").get("charges", {}), {})

    def test_quarantine_does_not_refill_on_repeated_draws(self):
        self.reservoir()
        self.tx("charge_bound_reservoir", lot="store", amount=8)
        with self.assertRaisesRegex(ValueError, "cannot fit"):
            self.tx("unbind_item", lot="store", binding=ref("enchant.reservoir_ii"))
        actor = c.load(self.db, "pc")
        item = eq.lot(actor, "store")
        item["disabled"] = {"enchant.reservoir_ii": "overload"}
        self.assertEqual(eq.reservoir_balance(self.db, item), dict(capacity=4, stored=4, stranded=4))
        opts = [dict(focus="store", compartment="bound", limit=10)]
        draws, remaining = eq.quote_reservoir_draws(self.db, actor, opts, 5)
        self.assertEqual(remaining, 1)
        eq.spend_reservoir_draws(self.db, actor, draws)
        self.assertEqual(eq.quote_reservoir_draws(self.db, actor, opts, 5)[1], 5)
        del item["disabled"]
        self.assertEqual(eq.reservoir_balance(self.db, item), dict(capacity=10, stored=4, stranded=0))
        item["condition"] = 0
        with self.assertRaisesRegex(ValueError, "not accessible"):
            eq.quote_reservoir_draws(self.db, actor, opts, 1)
