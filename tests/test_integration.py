"""Phase 1 integration gate: native cross-stream seams on disposable synthetic saves (no mocks, no capability patches).

Every capability flag these tests rely on is the one the shipped runtime advertises. Coverage is positive and
negative: pre-RNG refusals draw zero faces and leave the revision unchanged, exact retries return the stored
receipt, and an unauthorized replay is refused before any receipt lookup."""
import json
import unittest
from contextlib import closing

import test_m8_round2_b as r2
from test_stream_a_rituals import RECOVERY
import test_m8_stream_b as sb
import test_stream_a_rituals as ritual_tests
import test_m8_creatures as creature_tests
from test_m3 import Faces, HARM
from engine import (atlas, bindings, characters as c, encounter, equipment as eq, kernel as k, portable,
                    professions, quantities as q)

ref = sb.ref


def revision(db):
    return k.state(db)["revision"]


class Advertised(unittest.TestCase):
    def test_the_advertised_capabilities_are_exactly_the_integrated_ones(self):
        self.assertIs(k.BOUND_CHARGE_V1, True)
        self.assertIs(c.CAPTURE_ESCROW_V1, True)
        self.assertIs(encounter.ENDURANCE_EXPIRY_V1, True)
        self.assertIs(encounter.ITEM_REACTION_V2, True)
        # No proven native consumer exists for these: they stay unadvertised and their candidates stay gated.
        self.assertFalse(getattr(c, "ITEM_SCOPE_CAUSES_V2", False))
        self.assertFalse(getattr(c, "ANCESTRY_NATIVE_TRAITS", frozenset()))
        self.assertLessEqual(professions.FACILITY_DM_ACTIONS, k.dm_actions())


class Facilities(r2.Round2):
    def test_facility_administration_is_dm_only_before_replay_and_exactly_retryable(self):
        action = dict(op="introduce_facility", id="demonstration", type=ref("bench"), place=ref("fixture.place"),
                      operator="pc", grade="basic", batch_limit=4, slots=1, operational=True)
        rev = revision(self.db)
        with self.assertRaisesRegex(ValueError, "DM adjudication required"):
            k.transact(self.db, dict(id="intro", expected_revision=rev, actions=[action]), Faces([]))
        self.assertEqual(revision(self.db), rev)
        self.assertFalse(self.db.execute("SELECT 1 FROM fixed_facility").fetchone())
        request = dict(id="intro", expected_revision=rev, actions=[action])
        first = k.transact(self.db, request, Faces([]), dm=True)
        self.assertEqual(k.transact(self.db, request, Faces([]), dm=True), first)       # exact DM retry
        # The stored receipt is never shown to an unauthorized replay of the same request.
        with self.assertRaisesRegex(ValueError, "DM adjudication required"):
            k.transact(self.db, request, Faces([]))
        self.assertEqual(revision(self.db), rev + 1)
        self.assertEqual(len(self.db.execute("SELECT id FROM fixed_facility").fetchall()), 1)

    def test_place_closure_departure_and_revocation_settle_earned_work_without_rent(self):
        self.workshop()
        self.tx("start_project", station=self.grant("pc", "primary"), **self.stock_edge("pc"))
        mp, quartz = c.load(self.db, "pc")["resources"]["mp"], self.held("pc", "material.quartz")
        self.tx("queue_project", project="edge", seconds=300)
        self.tx("advance", actor=None, public=None, seconds=120)
        self.db.execute("begin immediate")
        atlas.interrupt_site(self.db, "fixture.place")          # the authored closure hook, before more time passes
        self.db.execute("commit")
        actor = c.load(self.db, "pc")
        self.assertEqual(actor["projects"]["edge"]["worked"], 120)     # exactly the earned work, no more
        self.assertNotIn("assigned_work", actor)
        self.assertFalse(self.db.execute("SELECT 1 FROM facility_claim").fetchone())
        self.tx("advance", actor=None, public=None, seconds=600)
        after = c.load(self.db, "pc")
        self.assertEqual((after["projects"]["edge"]["worked"], after["resources"]["mp"],
                          self.held("pc", "material.quartz")), (120, mp, quartz))   # no implicit rent or debit
        professions.audit_facilities(self.db)

    def test_native_keen_edge_acquisition_needs_the_authorized_fixed_facility_and_nothing_else(self):
        self.workshop()
        edge = self.stock_edge("pc")
        before = k.state(self.db)
        for station in ("fixture.equipment",):
            with self.assertRaisesRegex(ValueError, "fixed workshop"):
                self.tx("start_project", station=station, **edge)
        self.assertEqual(k.state(self.db), before)
        self.assertEqual(self.held("pc", "material.quartz"), 100_000)    # refused before any payment
        with self.assertRaisesRegex(ValueError, "grant"):
            self.tx("start_project", station=dict(kind="fixed", id="demonstration", type=ref("bench"), grant="absent"), **edge)
        self.assertEqual(self.held("pc", "material.quartz"), 100_000)
        station = self.grant("pc", "primary")
        self.assertEqual(self.tx("start_project", station=station, **edge)["spent_mp"], 2)
        self.tx("work_project", project="edge", seconds=c.load(self.db, "pc")["projects"]["edge"]["required"])
        done = self.tx("finish_project", project="edge", faces=[15])
        self.assertEqual(done["status"], "complete")
        self.assertEqual(eq.lot(c.load(self.db, "pc"), "dagger")["enchants"], [ref("enchant.keen_edge")])
        # Only the one approved technique/vessel/facility pairing is executable; every other technique is refused.
        other = ref("binding.ember_edge")
        with self.assertRaisesRegex(ValueError, "executable terms"):
            professions.recipe(self.db, other)
        professions.audit_facilities(self.db)

    def test_endurance_expiry_clamps_the_current_actor_through_native_time_without_manual_reconciliation(self):
        self.give("pc", "consumable.endurance_elixir", "first", quality="standard")
        before = c.load(self.db, "pc")
        self.tx("use_item", lot="first")
        raised = c.derived(self.db, c.load(self.db, "pc"))["maxima"]["hp"]
        self.assertGreater(raised, c.derived(self.db, before)["maxima"]["hp"])
        self.document("pc", lambda actor: actor["resources"].update(hp=raised, sp=c.derived(self.db, actor)["maxima"]["sp"]))
        self.tx("advance", actor=None, public=None, seconds=3601)       # native expiry, no helper reconcile call
        after = c.load(self.db, "pc")
        view = c.derived(self.db, after)
        self.assertNotIn(professions.ENDURANCE_KEY, after["modifiers"])
        self.assertEqual(view["effective"]["VIT"], before["stats"]["VIT"])
        self.assertLessEqual(after["resources"]["hp"], view["maxima"]["hp"])    # clamped, never refilled or inflated
        self.assertEqual(after["resources"]["hp"], c.derived(self.db, before)["maxima"]["hp"])
        self.assertEqual(after.get("vitality_debt", before.get("vitality_debt")), before.get("vitality_debt"))

    def test_export_verify_restore_and_audit_tamper(self):
        self.workshop()
        self.tx("start_project", station=self.grant("pc", "primary"), **self.stock_edge("pc"))
        self.tx("queue_project", project="edge", seconds=300)
        saved = self.root / "workshop.zip"
        receipt = portable.export(self.db, saved)
        portable.verified_restore(saved, self.root / "restored-workshop", receipt)
        with closing(k.connect(self.root / "restored-workshop/state.sqlite")) as again:
            professions.audit_facilities(again)
            self.assertEqual(again.execute("SELECT count(*) FROM facility_claim").fetchone()[0], 1)
            again.execute("UPDATE facility_claim SET due=due+1000")
            with self.assertRaises(ValueError):
                professions.audit_facilities(again)                         # tamper: claim no longer matches its work
            again.execute("DELETE FROM facility_claim")
            with self.assertRaises(ValueError):
                professions.audit_facilities(again)                         # tamper: assignment without a claim


class Dwarf(unittest.TestCase):
    """Grounded Stance through the real kernel, adapter and a real Dwarf (or a Mixed Heritage that chose Dwarf)."""
    import test_m8_ancestry_runtime as _runtime
    setUp = _runtime.Runtime.setUp
    doc = _runtime.Runtime.doc
    create = _runtime.Runtime.create
    tx = _runtime.Runtime.tx

    TERMS = dict(attribute="STR", skill="Athletics", modifier=0)

    def arena(self, defender):
        self.create("foe", self.doc("dwarf", {}))
        self.tx([dict(op="start_battle", actors=["foe", defender], public=True)], dm=True, faces=[18, 2])

    def shove(self, defender, faces, claim="grounded_stance", second=None, **kw):
        theirs = dict(self.TERMS, ancestry_scope={"claim": claim}) if claim else dict(self.TERMS)
        if second is not None:
            theirs = second
        action = dict(op="maneuver", actor="foe", public=True, name="shove", target=defender, outcome="displaced",
                      footing="solid_ground", opposition=dict(attacker=self.TERMS, defender=theirs, binary="threshold"))
        return self.tx([action], dm=True, faces=faces)["outcomes"][0]

    def test_a_dwarf_and_a_chosen_mixed_dwarf_get_the_exact_opposition_bonus(self):
        self.create("mixed", self.doc("mixed_heritage", dict(heritages=["ancestry.orc", "ancestry.dwarf"],
                                                             package="ancestry.dwarf", package_choices={})))
        self.create("dwarf", self.doc("dwarf", {}))
        for who in ("dwarf", "mixed"):
            self.arena(who)
            out = self.shove(who, [12, 11])      # 12 + STR vs 11 + STR + 2: the bonus decides it
            self.assertFalse(out["applied"], who)
            self.assertEqual(out["ancestry_scope"]["advantage"], False)
            self.tx([dict(op="end_battle", actor="foe", resolution="truce", reason="Synthetic", public=True)], dm=True)
            self.db.execute("DELETE FROM actor WHERE id='foe'")

    def test_an_orc_package_or_a_malformed_second_participant_draws_nothing(self):
        self.create("orc", self.doc("orc", {}))
        self.arena("orc")
        rev = revision(self.db)
        with self.assertRaisesRegex(ValueError, "not held|not covered|scope"):
            self.shove("orc", [])                # no faces: any roll before refusal would fail differently
        with self.assertRaises(ValueError):
            self.shove("orc", [], second=dict(self.TERMS, modifier="bad"))    # malformed second participant
        self.assertEqual(revision(self.db), rev)


class Reactions(creature_tests.Lifetimes):
    """Clear Thought and Mirror Guard as charged reactions inside native resolution (never a mock, never twice)."""
    test_encounter_bound_riders_end_only_with_the_encounter = None
    test_venom_waits_for_the_targets_turn_and_is_resisted_where_authored = None

    def setUp(self):
        super().setUp()
        from engine import catalogue_integration as ci
        ci.import_enchantments(self.db, creature_tests.ROOT / "review/Caldris-Enchantments-v0.1.zip")

    def wear(self, who, entry, lot, slot, enchant, charges=2):
        actor = c.load(self.db, who)
        state = bindings.new_state(self.db) | dict(charges=charges)
        actor["gear"].append(q.put(dict(entry=ref(entry), lot=lot, quality="fine", location=slot,
                                        enchants=[ref(enchant)], energy={enchant: state}), q.SCALE))
        actor["carried_g"] = eq.mass(self.db, actor)
        encounter.save(self.db, who, actor)

    def clear(self):
        return dict(lot="tunic", binding=ref("enchant.clear_thought"))

    def charges(self, lot, key):
        return eq.lot(c.load(self.db, "pc"), lot)["energy"][key]["charges"]

    def fear_with(self, who, faces, **extra):
        return self.op(dict(op="creature_ability", actor=who, target="pc", ability="fear", distance_m=5, visible=True,
                            reason="Synthetic contest", public=True, **extra), list(faces) + creature_tests.TRAIL)

    def test_clear_thought_is_one_charged_reaction_before_the_fear_roll(self):
        self.make("pc")
        self.spawn("wt", "creature.wight")
        self.spawn("wt2", "creature.wight")
        self.op(dict(op="encounter", actor="pc", active=True))
        self.wear("pc", "item.work_tunic", "tunic", "torso", "enchant.clear_thought")
        self.battle("wt", "wt2", "pc")
        before = revision(self.db)
        with self.assertRaisesRegex(ValueError, "ineligible resistance reaction"):
            self.fear_with("wt", [13], resistance_reaction=dict(lot="tunic", binding=ref("enchant.deflection_band")))
        self.assertEqual(revision(self.db), before)                     # refused before RNG and payment
        self.assertEqual(self.charges("tunic", "enchant.clear_thought"), 2)
        out = self.fear_with("wt", [13], resistance_reaction=self.clear())
        self.assertEqual(out["resistance_reaction"]["modifier"], 3)
        self.assertEqual(self.charges("tunic", "enchant.clear_thought"), 1)     # exactly one charge
        self.assertFalse(out["applied"])                                         # 13 + 3 reaches DC 16
        self.end("wt")
        # The reaction is spent: a second use before pc's next turn is refused with no draw, payment or charge.
        before = revision(self.db)
        with self.assertRaisesRegex(ValueError, "reaction spent"):
            self.fear_with("wt2", [13], resistance_reaction=self.clear())
        self.assertEqual((revision(self.db), self.charges("tunic", "enchant.clear_thought")), (before, 1))
        # Without the item the same face lands (no hidden bonus): the second wight, no reaction claimed.
        self.assertTrue(self.fear_with("wt2", [13])["applied"])

    def test_mirror_guard_imposes_disadvantage_on_a_sight_dependent_weapon_attack_and_spends_one_charge(self):
        self.make("pc")
        self.spawn("wt", "creature.wight")
        self.wear("pc", "shield.round", "shield", "right", "enchant.mirror_guard")
        self.battle("wt", "pc")
        guard = dict(lot="shield", binding=ref("enchant.mirror_guard"))
        before = revision(self.db)
        with self.assertRaisesRegex(ValueError, "ineligible item reaction"):      # no sight dependence declared
            self.hit("wt", "pc", [20, 1], harm=dict(HARM, wound="structural"), reaction_item=guard)
        self.assertEqual((revision(self.db), self.charges("shield", "enchant.mirror_guard")), (before, 2))
        out = self.hit("wt", "pc", [20, 1], harm=dict(HARM, wound="structural"), reaction_item=guard, sight_dependent=True)
        self.assertFalse(out["hit"])                           # disadvantage keeps the 1
        self.assertEqual(self.charges("shield", "enchant.mirror_guard"), 1)


import test_m81_item_consumers as consumers


class MirrorGuardSpell(consumers.Consumers):
    test_steady_heart_native_fear_and_duplicate_lots = None

    def test_mirror_guard_disadvantage_on_the_rolled_spell_path(self):
        from engine import catalogue_map
        self.make("npc")
        guard = ref("enchant.mirror_guard")
        sheet = c.load(self.db, "npc")
        sheet["gear"].append(dict(entry=ref("shield.round"), lot="mirror", location="right", count=1, enchants=[guard],
                                  energy={guard["id"]: bindings.new_state(self.db) | dict(charges=2)}))
        self.store("npc", sheet)
        spell = ref("flame.fire_lash")
        mine = c.load(self.db, "pc")
        mine["spells"] = [spell]
        self.store("pc", mine)
        reqs = catalogue_map.SPELLS[spell["id"]]["program"]["requirements"]
        cast = lambda faces, **kw: self.run_action("cast", faces, target="npc", spell=spell, distance_m=2,
                                                   requirements=reqs, vitality=False, harm=dict(HARM, lethal=False),
                                                   reaction_item=dict(lot="mirror", binding=guard), **kw)
        before = k.state(self.db)["revision"]
        with self.assertRaisesRegex(ValueError, "ineligible item reaction"):
            cast([])                                           # no sight dependence: no trigger, refused pre-RNG
        self.assertEqual(k.state(self.db)["revision"], before)
        out = cast([20, 1], sight_dependent=True)              # disadvantage keeps the 1
        self.assertFalse(out["applied"])
        self.assertTrue(out["reaction"]["disadvantage"])
        self.assertEqual(self.charge(guard, "npc", "mirror")["charges"], 1)


class AreaDoses(sb.StreamB):
    test_forged_memory_exact_vessel_wear_capacity_and_source = None

    def declaration(self, **kw):
        harm = dict(HARM, lethal=False)
        base = dict(point="Stone slab", distance_m=10,
                    exposed=[dict(target="npc", basis="Near slab", separation_m=1, harm=harm),
                             dict(target="third", basis="Near slab", separation_m=2, harm=harm)])
        return base | kw

    def test_area_dose_routes_dm_only_before_replay_prevalidates_and_retries_exactly(self):
        self.make("npc")
        self.make("third")
        self.give("pc", "consumable.fire_burst", "burst")
        action = dict(op="use_item", actor="pc", public=True, lot="burst", area=self.declaration())
        base = k.state(self.db)
        with self.assertRaisesRegex(ValueError, "DM.*adjudication required"):
            self.request(action, "dose")
        self.assertEqual(k.state(self.db), base)
        # A malformed second participant refuses before the first roll: Faces([]) would fail on any draw.
        bad = self.declaration()
        bad["exposed"][1]["separation_m"] = 99
        for terms in (bad, self.declaration(exposed=[self.declaration()["exposed"][0],
                                                      dict(self.declaration()["exposed"][1], target="ghost")])):
            with self.assertRaises(ValueError):
                self.request(dict(action, area=terms), "dose", dm=True)
            self.assertEqual(k.state(self.db), base)
            self.assertEqual(self.held("pc", "consumable.fire_burst"), q.SCALE)       # nothing consumed
        req, out = self.request(action, "dose", faces=[20, 3, 4, 8, 2, 3], dm=True)
        self.assertEqual(set(out["outcomes"][0]["targets"]), {"npc", "third"})
        self.assertEqual(k.transact(self.db, req, Faces([]), dm=True), out)           # exact DM retry
        with self.assertRaisesRegex(ValueError, "DM.*adjudication required"):         # unauthorized replay: no receipt
            k.transact(self.db, req, Faces([]))
        self.assertEqual(self.held("pc", "consumable.fire_burst"), 0)
        portable.validate(self.db)


class RitualMana(ritual_tests.Rituals):
    """Ritual reservation, capture escrow and bound reservoir compartments share one account (A-I6 + B11)."""

    def setUp(self):
        super().setUp()
        from engine import catalogue_integration as ci
        eq.import_equipment(self.db, creature_tests.ROOT / "review/Caldris-Equipment-Materials-v0.1.zip")
        ci.import_enchantments(self.db, creature_tests.ROOT / "review/Caldris-Enchantments-v0.1.zip")

    def store(self, who, stored):
        actor = c.load(self.db, who)
        actor["gear"].append(q.put(dict(entry=ref("focus.arcane_lens_sphere"), lot="store", quality="fine",
                                        enchants=[ref("enchant.reservoir_i")]), q.SCALE))
        actor["carried_g"] = eq.mass(self.db, actor)
        encounter.save(self.db, who, actor)
        actor = c.load(self.db, who)
        line = eq.lot(actor, "store")
        capacity = eq.reservoir_balance(self.db, line)["capacity"]
        line["bound_mp"] = dict(capacity=capacity, stored=min(stored, capacity), stranded=0)
        encounter.save(self.db, who, actor)
        return line["bound_mp"]["stored"]

    def test_reservation_is_not_a_debit_is_not_spendable_and_completion_pays_once_from_both_compartments(self):
        self.druid()
        self.make("ally")                                  # full MP: no regeneration can mask the arithmetic
        stored = self.store("druid", 1)
        self.assertEqual(stored, 1)
        start = c.load(self.db, "druid")
        mp = start["resources"]["mp"]
        reservoirs = [dict(focus="store", compartment="bound", limit=stored)]
        out = self.begin("druid", RECOVERY, "ally", reservoirs=reservoirs)
        cost = out["reserved_mp"]
        reserved = c.load(self.db, "druid")
        self.assertEqual(reserved["resources"]["mp"], mp)                           # reserved, never debited
        self.assertEqual(c.spendable_mp(reserved), mp - cost)                       # but not spendable by anything else
        self.assertEqual(c.mana_ceiling(self.db, reserved), c.derived(self.db, reserved)["maxima"]["mp"])
        # In-memory capture escrow (already withheld) lowers the ceiling once and is independent of the reservation.
        escrowed = c.load(self.db, "druid")
        escrowed["projects"] = {"p": dict(capture_reserved=5)}
        self.assertEqual(c.mana_ceiling(self.db, escrowed), c.derived(self.db, escrowed)["maxima"]["mp"] - 5)
        self.assertEqual(c.spendable_mp(escrowed), mp - cost)                       # not subtracted a second time
        done = self.go("druid", 5000)
        self.assertEqual(done["ritual"], "completed")
        self.assertEqual(done["cast"]["payment"]["mp"] + sum(done["cast"]["payment"].get("reservoirs", {}).values())
                         + sum(d["mp"] for d in done["cast"]["payment"].get("compartments", [])), cost)
        end = c.load(self.db, "druid")
        bound = eq.lot(end, "store")["bound_mp"]["stored"]
        self.assertEqual((mp - end["resources"]["mp"]) + (stored - bound), cost)    # conserved: paid exactly once
        self.assertNotIn("ritual", end)

    def test_regeneration_never_enters_withheld_space_and_refund_never_exceeds_the_ceiling(self):
        self.druid()
        actor = c.load(self.db, "druid")
        maximum = c.derived(self.db, actor)["maxima"]["mp"]
        actor["projects"] = {"p": dict(capture_reserved=4)}
        actor["resources"]["mp"] = maximum - 6
        encounter.recover_mana(self.db, actor, 10 * 3600, c.derived(self.db, actor))
        self.assertEqual(actor["resources"]["mp"], maximum - 4)          # capped at the ceiling, escrow untouched
        project = actor["projects"]["p"]
        professions.release_capture(self.db, actor, project, 1)         # only 1 of 4 retained; refund 3, clipped
        self.assertEqual(actor["resources"]["mp"], maximum - 1)         # 16 + 4 escrow - 1 retained in the item
        self.assertLessEqual(actor["resources"]["mp"], c.mana_ceiling(self.db, actor))


class Layout(unittest.TestCase):
    """The accepted layout tuples, the explicit refusal of the intermediate Stream B layout, and the prior readers."""

    def test_an_intermediate_schema_10_layout_with_workshop_relations_is_explicitly_refused(self):
        import tempfile
        from pathlib import Path
        from engine import antimagic
        with tempfile.TemporaryDirectory() as tmp:
            k.init(Path(tmp) / "s.sqlite", synthetic=True)
            with closing(k.connect(Path(tmp) / "s.sqlite")) as db:
                db.execute("PRAGMA user_version=10")                # a schema 10 identity that holds schema 11 relations
                with self.assertRaisesRegex(ValueError, "unapproved intermediate layout"):
                    antimagic.upgrade(db)

    def test_accepted_tuples_and_member_sets_are_exactly_the_documented_ones(self):
        self.assertEqual(portable.BUILD, "6.0-master-M8.4")
        self.assertEqual(portable.M84_FILES, {"engine/antimagic.py", "engine/m84-schema.sql", "engine/zones.py"})
        with closing(k.connect(self._fresh())) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 11)
            tables = {r[0] for r in db.execute("SELECT name FROM sqlite_schema WHERE type='table'")}
            self.assertLessEqual({"fixed_facility", "facility_grant", "facility_claim", "zone", "zone_hit",
                                  "effect_basis", "dispel_attempt"}, tables)

    def _fresh(self):
        import tempfile
        from pathlib import Path
        folder = tempfile.mkdtemp()
        self.addCleanup(__import__("shutil").rmtree, folder, True)
        k.init(Path(folder) / "s.sqlite", synthetic=True)
        return Path(folder) / "s.sqlite"
