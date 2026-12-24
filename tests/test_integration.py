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
from engine import (ancestry, atlas, bindings, characters as c, encounter, equipment as eq, kernel as k, portable,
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
        # M8 section 2: every formerly blocked ancestry trait has its consumer (test_m8_ancestry_traits).
        self.assertEqual(c.ANCESTRY_NATIVE_TRAITS, {(key, trait) for key, traits in ancestry.BLOCKED.items() for trait in traits})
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
        self.assertEqual(portable.BUILD, "6.0-master-M8.5")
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


# ---- Phase 2 corrections: QA-P2-01 (effective presence of anti-magic) and QA-P2-02 (captured-dose provenance) ----
from copy import deepcopy

import test_stream_a_antimagic as am
import test_stream_a_zones as zt
from engine import antimagic, author
from test_m3 import DART, fixture_records


def relocate(case, who):
    """Fixture setup only: move one actor to the second pinned place. Every action under test is public transact."""
    origin = deepcopy(next(row for row in fixture_records() if row["kind"] == "origin"))
    origin["version"] = case.db.execute("SELECT max(version)+1 FROM content WHERE id=?", (origin["id"],)).fetchone()[0]
    origin["data"]["places"] = [ref("fixture.place-b")]
    author.author_import(case.db, [origin])
    actor = c.load(case.db, who)
    actor.update(place=ref("fixture.place-b"), origin={"id": origin["id"], "version": origin["version"]})
    encounter.save(case.db, who, actor)


class AntiMagicPresence(am.AntiMagic):
    """QA-P2-01. A claimed distance or a sense is never presence; refusals change nothing and draw nothing."""

    def setUp(self):
        super().setUp()
        from engine import catalogue_integration as ci
        eq.import_equipment(self.db, creature_tests.ROOT / "review/Caldris-Equipment-Materials-v0.1.zip")
        ci.import_enchantments(self.db, creature_tests.ROOT / "review/Caldris-Enchantments-v0.1.zip")

    def snapshot(self, *who):
        return (k.state(self.db)["revision"], self.dice(), [c.load(self.db, w) for w in who])

    def test_a_remote_counterspell_is_refused_before_payment_or_dice(self):
        self.setup_counter()
        relocate(self, "arc")
        before = self.snapshot("caster", "arc", "foe")
        with self.assertRaisesRegex(ValueError, "different locations"):
            self.bolt([20, 1], counter=self.counter(distance_m=1))
        self.assertEqual(self.snapshot("caster", "arc", "foe"), before)

    def test_a_colocated_counterspell_still_works_and_pays_from_a_bound_compartment(self):
        self.setup_counter()
        actor = c.load(self.db, "arc")
        actor["gear"].append(q.put(dict(entry=ref("focus.arcane_lens_sphere"), lot="store", quality="fine",
                                        enchants=[ref("enchant.reservoir_i")]), q.SCALE))
        actor["carried_g"] = eq.mass(self.db, actor)
        encounter.save(self.db, "arc", actor)
        actor = c.load(self.db, "arc")
        line = eq.lot(actor, "store")
        line["bound_mp"] = dict(capacity=eq.reservoir_balance(self.db, line)["capacity"], stored=1, stranded=0)
        encounter.save(self.db, "arc", actor)
        mp = self.mp("arc")
        out = self.bolt([20, 1], counter=self.counter(distance_m=1, reservoirs=[dict(focus="store", compartment="bound", limit=1)]))
        self.assertTrue(out["countered"]["succeeded"])
        self.assertEqual(eq.lot(c.load(self.db, "arc"), "store")["bound_mp"]["stored"], 0)
        self.assertEqual(mp - self.mp("arc"), out["countered"]["payment"]["mp"])

    def remote_dispeller(self, observed):
        self.mage("druid", [am.BARKSKIN], ("Verdance",))
        self.mage("arc", [am.DETECT, am.DISPEL])
        relocate(self, "arc")
        effect = self.bark("druid")
        self.op(dict(op="cast", actor="arc", target="arc", spell=am.DETECT, distance_m=0, vitality=False,
                     requirements=am.req(am.DETECT), public=True))
        return effect

    def test_a_remote_dispel_by_sense_or_attestation_is_refused_before_payment_or_dice(self):
        effect = self.remote_dispeller("sense")
        for how in ("sense", "attested"):
            before = self.snapshot("arc", "druid")
            with self.assertRaisesRegex(ValueError, "different locations"):
                action = dict(op="cast", actor="arc", effect_id=effect, spell=am.DISPEL, distance_m=1,
                              requirements=am.req(am.DISPEL), vitality=False, observed=how, public=True)
                rev = k.state(self.db)["revision"]
                k.transact(self.db, dict(id=f"rd-{how}", expected_revision=rev, actions=[action]), Faces([20, 1]), dm=how == "attested")
            self.assertEqual(self.snapshot("arc", "druid"), before)
        self.assertTrue(self.db.execute("SELECT 1 FROM effect WHERE id=?", (effect,)).fetchone())
        self.assertFalse(self.db.execute("SELECT 1 FROM dispel_attempt").fetchone())

    def test_a_colocated_dispel_still_works_and_a_departed_target_is_refused(self):
        effect = self.setup_dispel()
        relocate(self, "ally")                              # the affected creature has left: effective presence differs
        before = self.snapshot("arc", "ally")
        with self.assertRaisesRegex(ValueError, "different locations"):
            self.dispel("arc", effect, [20, 1])
        self.assertEqual(self.snapshot("arc", "ally"), before)

    def test_a_zone_effect_is_anchored_to_its_place(self):
        z = zt.Zones("test_vortex_spi_once_per_cast_and_one_exposure_per_target_per_round")
        z.setUp()
        self.addCleanup(z.doCleanups)
        z.caster(zt.VORTEX)
        out = z.cast(zt.VORTEX, [z.at("a")], [19, 1, 1])
        row = z.db.execute("SELECT * FROM effect WHERE id=?", (out["zone"],)).fetchone()
        antimagic.anchored(z.db, "a", row)                  # same place: accepted
        relocate(z, "a")
        with self.assertRaisesRegex(ValueError, "not where the dispeller is"):
            antimagic.anchored(z.db, "a", row)


class CapturedDoseCheckpoint(r2.Round2):
    """QA-P2-02. The shared checkpoint reconciles every captured dose with its paid manufacturing receipt."""

    def crystal(self):
        self.document("pc", lambda sheet: sheet["modifiers"].update({"fixture": {"INT": 1, "SPI": 4}}))
        self.document("pc", lambda sheet: sheet["resources"].update(mp=c.derived(self.db, sheet)["maxima"]["mp"]))
        potion = ref("alchemy.mana_crystal")
        station = sb.helpers.prod_tests.Manufacturing.stock(self, "pc", potion) if hasattr(sb, "helpers") else \
            r2.helpers.prod_tests.Manufacturing.stock(self, "pc", potion)
        self.tx("learn_recipe", recipe=potion, source="Synthetic")
        return potion, station

    def make_dose(self, count=1):
        potion, station = self.crystal()
        start = self.tx("start_project", recipe=potion, project="capture", quality="standard", batch=count, station=station)
        return start, potion

    def finished(self):
        start, _ = self.make_dose()
        self.tx("work_project", project="capture", seconds=start["required_seconds"])
        self.tx("finish_project", project="capture", faces=[9])
        return "output/capture/0"

    def corrupt(self, who, lot, **change):
        actor = c.load(self.db, who)
        line = eq.lot(actor, lot)
        for key, value in change.items():
            if key == "capture":
                line["capture"] = dict(line["capture"], **value)
            else:
                line[key] = value
        self.db.execute("UPDATE actor SET document=? WHERE id=?", (k.encode(actor), who))

    def refused(self, pattern):
        rev = k.state(self.db)["revision"]
        with self.assertRaisesRegex(ValueError, pattern):
            portable.validate(self.db)
        archive = self.root / f"bad-{rev}-{pattern[:6]}.zip"
        try:
            receipt = portable.export(self.db, archive)
        except ValueError:
            return                       # export itself refuses: no archive exists
        destination = self.root / f"dest-{archive.stem}"
        with self.assertRaises(ValueError):
            portable.verified_restore(archive, destination, receipt)
        self.assertFalse(destination.exists())

    def test_a_valid_capture_validates_splits_transfers_and_replays_exactly(self):
        lot = self.finished()
        portable.validate(self.db)
        self.make("npc")
        self.tx("transfer_item", lot=lot, count=1, new_lot="gift", target="npc")
        portable.validate(self.db)
        saved = self.root / "ok.zip"
        receipt = portable.export(self.db, saved)
        portable.verified_restore(saved, self.root / "ok-restored", receipt)
        with closing(k.connect(self.root / "ok-restored/state.sqlite")) as again:
            portable.validate(again)

    def test_an_absent_maker_or_project_and_an_incomplete_project_are_refused(self):
        lot = self.finished()
        self.corrupt("pc", lot, capture=dict(project="missing"))
        self.refused("no paid manufacturing receipt")
        self.corrupt("pc", lot, capture=dict(project="capture", maker="ghost"))
        with self.assertRaises(ValueError):
            portable.validate(self.db)

    def test_an_incomplete_project_cannot_back_a_dose(self):
        start, _ = self.make_dose()
        actor = c.load(self.db, "pc")
        actor["gear"].append(q.put(dict(entry=ref("consumable.mana_crystal"), lot="early", quality="standard",
                                        capture=dict(mp=12, maker="pc", project="capture")), q.SCALE))
        actor["carried_g"] = eq.mass(self.db, actor)
        self.db.execute("UPDATE actor SET document=? WHERE id='pc'", (k.encode(actor),))
        self.refused("no paid manufacturing receipt")

    def test_over_supply_spread_across_owners_and_mislabelled_doses_are_refused(self):
        lot = self.finished()
        self.make("npc")
        actor = c.load(self.db, "npc")
        extra = q.put(dict(entry=ref("consumable.mana_crystal"), lot="forged", quality="standard",
                           capture=dict(mp=12, maker="pc", project="capture")), q.SCALE)
        actor["gear"].append(extra)
        actor["carried_g"] = eq.mass(self.db, actor)
        self.db.execute("UPDATE actor SET document=? WHERE id='npc'", (k.encode(actor),))
        self.refused("exceeds manufactured supply")                 # one paid dose, now two across two owners
        actor["gear"].remove(extra)
        actor["carried_g"] = eq.mass(self.db, actor)
        self.db.execute("UPDATE actor SET document=? WHERE id='npc'", (k.encode(actor),))
        portable.validate(self.db)
        self.corrupt("pc", lot, quality="masterwork")
        self.refused("mana dose|does not match paid")
        self.corrupt("pc", lot, quality="standard", entry=ref("consumable.mana_elixir"))
        self.refused("mana dose|does not match paid")

    def test_a_malformed_capture_record_is_a_refusal_not_a_crash(self):
        lot = self.finished()
        self.corrupt("pc", lot, capture=dict(mp="12"))
        with self.assertRaises(ValueError):                   # already refused by inventory validation or the audit
            portable.validate(self.db)

    def test_capture_ritual_and_bound_accounting_survive_a_trusted_restoration(self):
        lot = self.finished()
        actor = c.load(self.db, "pc")
        before = (actor["resources"]["mp"], professions.reserved_capture(actor))
        saved = self.root / "trusted.zip"
        receipt = portable.export(self.db, saved)
        portable.verified_restore(saved, self.root / "trusted", receipt)
        with closing(k.connect(self.root / "trusted/state.sqlite")) as again:
            sheet = c.load(again, "pc")
            self.assertEqual((sheet["resources"]["mp"], professions.reserved_capture(sheet)), before)
            self.assertEqual(c.spendable_mp(sheet), sheet["resources"]["mp"])
            self.assertEqual(c.mana_ceiling(again, sheet), c.derived(again, sheet)["maxima"]["mp"])


import test_m83_features as m83
from engine import features as feat


class SealAnchor(m83.Objects):
    """QA-P2-01 residual: Arcane Seal is anchored to its sealed container, never to the sealer."""

    def sealed(self):
        self.make("pc")
        self.learn("sealer", [m83.SEAL], **m83.LV2)
        self.learn("dispeller", [am.DISPEL], **m83.LV2)
        box = self.box(hp=10)
        effect = self.op(dict(op="cast", actor="sealer", spell=m83.SEAL, feature=box, distance_m=0,
                              requirements=m83.req(m83.SEAL), vitality=False, public=True))["effect_id"]
        return box, effect

    def attempt(self, effect, faces, key="seal-dispel", dm=True):
        rev = k.state(self.db)["revision"]
        request = dict(id=key, expected_revision=rev, actions=[dict(
            op="cast", actor="dispeller", effect_id=effect, spell=am.DISPEL, distance_m=1,
            requirements=am.req(am.DISPEL), vitality=False, observed="attested", public=True)])
        return request, k.transact(self.db, request, Faces(faces), dm=dm)

    def frozen(self, box):
        return (k.state(self.db)["revision"], self.db.execute("SELECT count(*) FROM dice").fetchone()[0],
                c.load(self.db, "dispeller"), feat.seal_bonus(self.db, box))

    def test_the_effect_anchor_resolves_every_dispellable_kind(self):
        box, effect = self.sealed()
        row = self.db.execute("SELECT * FROM effect WHERE id=?", (effect,)).fetchone()
        self.assertEqual(row["target"], "sealer")                              # the row names the caster ...
        self.assertEqual(antimagic.anchor(self.db, row), ("feature", feat.row(self.db, box)["place"]))   # ... the anchor is the box

    def test_a_dispeller_with_the_departed_sealer_is_refused_with_nothing_spent(self):
        box, effect = self.sealed()
        relocate(self, "sealer")
        relocate(self, "dispeller")
        before = self.frozen(box)
        with self.assertRaisesRegex(ValueError, "not where the dispeller is"):
            self.attempt(effect, [20, 1])
        self.assertEqual(self.frozen(box), before)
        self.assertFalse(self.db.execute("SELECT 1 FROM dispel_attempt").fetchone())

    def test_a_dispeller_at_the_container_succeeds_while_the_sealer_is_elsewhere_and_retries_exactly(self):
        box, effect = self.sealed()
        relocate(self, "sealer")
        rev = k.state(self.db)["revision"]
        with self.assertRaisesRegex(ValueError, "DM adjudication required"):    # attestation is DM-only, before replay
            self.attempt(effect, [20, 1], dm=False)
        self.assertEqual(k.state(self.db)["revision"], rev)
        request, out = self.attempt(effect, [20, 1])
        self.assertTrue(out["outcomes"][0]["applied"])
        self.assertEqual(feat.seal_bonus(self.db, box), 0)
        self.assertEqual(k.transact(self.db, request, Faces([]), dm=True), out)  # exact retry, no new roll
        with self.assertRaisesRegex(ValueError, "DM adjudication required"):    # unauthorized replay: no receipt
            k.transact(self.db, request, Faces([]))

    def test_a_missing_or_inconsistent_seal_anchor_fails_closed(self):
        box, effect = self.sealed()
        self.db.execute("UPDATE feature SET place='fixture.place-b' WHERE effect=?", (effect,))
        before = self.frozen(box)
        with self.assertRaisesRegex(ValueError, "inconsistent effect anchor"):
            self.attempt(effect, [20, 1])
        self.assertEqual(self.frozen(box), before)
        self.db.execute("PRAGMA foreign_keys=OFF")
        self.db.execute("DELETE FROM feature WHERE effect=?", (effect,))
        with self.assertRaisesRegex(ValueError, "missing effect anchor"):
            self.attempt(effect, [20, 1], key="seal-dispel-2")
