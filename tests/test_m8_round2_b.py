"""Round 2 production and bound-storage contracts on synthetic fixtures."""
from contextlib import closing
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
        # Integrated layout: the workshop relations are part of schema 11 (no isolated schema install).
        self.admin(op="introduce_facility", id="demonstration", type=ref("artifice_shop"), place=ref("fixture.place"),
                   operator="pc", grade="basic", batch_limit=4, slots=1, operational=True)

    def admin(self, **terms):
        # Integrated routing: the authenticated kernel DM path, before receipt replay.
        rev = k.state(self.db)["revision"]
        key = f"facility-admin-{rev}"
        out = k.transact(self.db, dict(id=key, expected_revision=rev, actions=[dict(terms)]), Faces([]), dm=True)
        return out["outcomes"][0]

    def grant(self, who, name, ends=None):
        window = {} if ends is None else {"ends": ends}
        self.admin(op="grant_facility", id=name, facility="demonstration", principal=who,
                   grantor="pc", begins=k.state(self.db)["seconds"], **window)
        return dict(kind="fixed", id="demonstration", type=ref("artifice_shop"), grant=name)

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
        from unittest.mock import patch
        self.assertIs(k.BOUND_CHARGE_V1, True)   # integrated: terminal in batches, partial receipt below
        with patch.object(k, "BOUND_CHARGE_V1", True, create=True):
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
        from unittest.mock import patch
        with patch.object(k, "BOUND_CHARGE_V1", True, create=True):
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

    def test_capture_reserves_personal_mana_and_conserves_exact_final_output(self):
        from unittest.mock import patch
        potion = ref("alchemy.mana_crystal")
        self.assertIs(c.CAPTURE_ESCROW_V1, True)   # integrated: shared ceiling, regeneration and payment account for escrow
        with patch.object(c, "CAPTURE_ESCROW_V1", True, create=True):
            self.document("pc", lambda sheet: sheet["modifiers"].update({"fixture": {"INT": 1, "SPI": 4}}))
            self.document("pc", lambda sheet: sheet["resources"].update(mp=c.derived(self.db, sheet)["maxima"]["mp"]))
            station = helpers.prod_tests.Manufacturing.stock(self, "pc", potion)
            self.tx("learn_recipe", recipe=potion, source="Synthetic")
            amount = c.load(self.db, "pc")["resources"]["mp"]
            start = self.tx("start_project", recipe=potion, project="capture", quality="standard",
                            batch=1, station=station)
            self.assertEqual((start["spent_mp"], start["capture_reserved"]), (4, 14))
            actor = c.load(self.db, "pc")
            self.assertEqual(actor["resources"]["mp"], amount - 18)
            self.assertEqual(professions.reserved_capture(actor), 14)
            self.tx("work_project", project="capture", seconds=start["required_seconds"])
            done = self.tx("finish_project", project="capture", faces=[9])
            self.assertEqual((done["quality"], done["capture_paid"]), ("standard", 12))
            actor = c.load(self.db, "pc")
            self.assertEqual(actor["resources"]["mp"], amount - 16)
            self.assertEqual(professions.reserved_capture(actor), 0)
            self.assertEqual(eq.lot(actor, "output/capture/0")["capture"], dict(mp=12, maker="pc", project="capture"))
            professions.audit_captured_doses(self.db)
            self.make("npc")
            self.document("npc", lambda a: a["resources"].update(mp=0))
            self.tx("transfer_item", lot="output/capture/0", count=1, new_lot="gift", target="npc")
            professions.audit_captured_doses(self.db)
            out = self.tx("use_item", actor="npc", lot="gift", faces=[6, 6])
            self.assertEqual(out["restored"], 12)
            self.assertEqual(self.held("npc", "consumable.mana_crystal"), 0)
            with self.assertRaisesRegex(ValueError, "unknown inventory lot"):
                self.tx("use_item", actor="npc", lot="gift")

    def test_endurance_candidate_changes_effective_vit_and_clamps_at_expiry(self):
        from unittest.mock import patch
        self.give("pc", "consumable.endurance_elixir", "first", quality="standard")
        self.give("pc", "consumable.endurance_elixir", "second", quality="masterwork")
        before = c.load(self.db, "pc")
        self.assertIs(encounter.ENDURANCE_EXPIRY_V1, True)   # integrated: expiry and removal reconcile the stored actor
        with patch.object(encounter, "ENDURANCE_EXPIRY_V1", True, create=True):
            first = self.tx("use_item", lot="first")
            second = self.tx("use_item", lot="second")
            self.assertEqual((first["duration_seconds"], second["duration_seconds"]), (3600, 5400))
            active = c.load(self.db, "pc")
            self.assertEqual(active["stats"]["VIT"], before["stats"]["VIT"])
            self.assertEqual(c.derived(self.db, active)["effective"]["VIT"], before["stats"]["VIT"] + 2)
            self.assertEqual(active["resources"], before["resources"])
            self.document("pc", lambda actor: actor["resources"].update(hp=c.derived(self.db, actor)["maxima"]["hp"]))
            encounter.stop_effect(self.db, first["effect"])
            self.document("pc", lambda actor: professions.reconcile_endurance(self.db, "pc", actor))
            self.assertEqual(c.derived(self.db, c.load(self.db, "pc"))["effective"]["VIT"], before["stats"]["VIT"] + 2)
            encounter.stop_effect(self.db, second["effect"])
            self.document("pc", lambda actor: professions.reconcile_endurance(self.db, "pc", actor))
        expired = c.load(self.db, "pc")
        self.assertEqual(expired["resources"]["hp"], c.derived(self.db, expired)["maxima"]["hp"])
        self.assertNotIn(professions.ENDURANCE_KEY, expired["modifiers"])

    def test_charged_reaction_candidates_have_exact_conditions_and_lot_costs(self):
        from unittest.mock import patch
        self.give("pc", "shield.round", "shield", quality="fine")
        self.give("pc", "item.work_tunic", "tunic", quality="fine")
        actor = c.load(self.db, "pc")
        for enchant, slot, lot in (("enchant.mirror_guard", "right", "shield"),
                                   ("enchant.clear_thought", "torso", "tunic")):
            item = eq.lot(actor, lot)
            item.update(location=slot, enchants=[ref(enchant)], energy={enchant: bindings.new_state(self.db)})
        mirror = dict(lot="shield", binding=ref("enchant.mirror_guard"))
        clear = dict(lot="tunic", binding=ref("enchant.clear_thought"))
        with patch.object(encounter, "ITEM_REACTION_V2", True, create=True):
            with self.assertRaisesRegex(ValueError, "insufficient charges"):
                bindings.item_reaction(self.db, "pc", actor, mirror, {"physical_attack", "sight_attack"})
            self.tx("advance", actor=None, public=None, seconds=28800)
            with self.assertRaisesRegex(ValueError, "ineligible"):
                bindings.item_reaction(self.db, "pc", actor, mirror, {"physical_attack"})
            guard, energy = bindings.item_reaction(self.db, "pc", actor, mirror, {"sight_attack"})
            self.assertEqual((guard["disadvantage"], guard["defense"], energy["charges"]), (True, 0, 1))
            bindings.spend_event_charge(actor, guard, energy)
            with self.assertRaisesRegex(ValueError, "insufficient charges"):
                bindings.item_reaction(self.db, "pc", actor, mirror, {"sight_attack"})
            with self.assertRaisesRegex(ValueError, "ineligible"):
                bindings.resistance_reaction(self.db, "pc", actor, clear, cause="ordinary_fear")
            guard, energy = bindings.resistance_reaction(self.db, "pc", actor, clear, cause="magical_confusion")
            self.assertEqual((guard["modifier"], guard["charge"], energy["charges"]), (3, 1, 1))


class Round2Ancestry(unittest.TestCase):
    setUp = helpers.ancestry_tests.Runtime.setUp
    tx = helpers.ancestry_tests.Runtime.tx
    doc = helpers.ancestry_tests.Runtime.doc
    create = helpers.ancestry_tests.Runtime.create

    def test_native_trait_adapters_are_bounded_and_creator_waits_for_consumers(self):
        from unittest.mock import patch
        from engine import ancestry
        traits = {("ancestry.draconic", "scaled-extremities"),
                  ("ancestry.elf", "twilight-sight"),
                  ("ancestry.riverborn", "breath-control")}
        with patch.object(c, "ANCESTRY_NATIVE_TRAITS", frozenset()):
            blocked = self.create("blocked", self.doc("elf", {}))
        self.assertIn("not yet executable", blocked["invalid"])
        with patch.object(c, "ANCESTRY_NATIVE_TRAITS", traits, create=True):
            elf = self.create("elf", self.doc("elf", {"attribute": "INT"}))
            draconic = self.create("draconic", self.doc("draconic", {"thermal": "warm"}))
            self.assertEqual(ancestry.twilight_illumination(self.db, elf, "ordinary_dim", 30), "ordinary_daylight")
            self.assertEqual(ancestry.twilight_illumination(self.db, elf, "ordinary_dim", 31), "ordinary_dim")
            self.assertEqual(ancestry.twilight_illumination(self.db, elf, "magical_darkness", 1), "magical_darkness")
            self.assertEqual(ancestry.incidental_abrasion(self.db, draconic, 1,
                                                         cause="noncombat_rough_surface"), 0)
            self.assertEqual(ancestry.incidental_abrasion(self.db, draconic, 1, cause="weapon_attack"), 1)
            actor = self.create("mixed", self.doc("mixed_heritage", dict(
                heritages=["ancestry.riverborn", "ancestry.elf"],
                package="ancestry.riverborn", package_choices={})))
            self.assertEqual(ancestry.voluntary_breath_seconds(self.db, actor, 45,
                                                              cause="ordinary_voluntary_breath_holding"), 90)
            self.assertEqual(ancestry.voluntary_breath_seconds(self.db, actor, 45, cause="choking"), 45)
            self.assertEqual(ancestry.twilight_illumination(self.db, actor, "ordinary_dim", 10), "ordinary_dim")
