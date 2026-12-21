"""M8.1 perk tranche: the new native perk consumers on disposable synthetic saves.

Every row is the pinned review catalogue row; held perks for a consumer test are written through the native save
path (the purchase path is tested separately, with its refusals)."""
import copy
import json
import unittest
from pathlib import Path

import test_m4 as m4
from test_m3 import Faces, HARM
from engine import author, catalogue_map as cm, characters as c, encounter as e, equipment as eq, kernel as k, portable
from engine.perk_review import import_review

ROOT = Path(__file__).resolve().parents[1]
ZERO = dict.fromkeys(c.ATTRIBUTES, 0)
TRAIL = [20] * 4

NEW = {   # exact executable facets added by this tranche
    "perk.str.heavy_hitter": {"heavy_melee_damage": 2},
    "perk.str.iron_grip": {"resist_disarm": 2, "maintain_grapple": 2},
    "perk.str.forceful_blow": {"shove_attack": 2, "shove_extra_displacement_m": 1},
    "perk.str.armor_breaker": {"heavy_melee_armor_penetration": 2},
    "perk.str.sweeping_strike": {"cleave_sp_reduction": 2},
    "perk.str.wrestling_expert": {"grapple_initiate": 2, "grapple_sp_reduction": 1},
    "perk.str.brutal_critical": {"brutal_critical_dice": 1},
    "perk.agi.marksmans_eye": {"stationary_ranged_accuracy": 1},
    "perk.agi.dual_weapon_expert": {"offhand_sp_reduction": 1},
    "perk.agi.deadeye": {"ranged_cover_reduction": 2},
    "perk.agi.escape_artist": {"escape_mundane": 3},
    "perk.agi.precision_strike": {"called_strike_dc_reduction": 2},
    "perk.agi.longshot": {"bow_effective_range_pct": 150},
    "perk.agi.acrobatic_recovery": {"resist_prone": 2},
    "perk.vit.long_haul": {"walk_speed_pct": 120},
    "perk.vit.efficient_exertion": {"sprint_sp_reduction": 1, "sp_rest_seconds": 300},
    "perk.vit.immovable": {"resist_grapple_shove": 2},
    "perk.int.methodical_craftsman": {"mundane_craft_check": 2},
    "perk.int.steady_hands": {"routine_stabilization_time": 50},
    "perk.int.master_artisan": {"mundane_craft_quality_dc_reduction": 2},
    "perk.int.clinical_authority": {"treatment_near_success": 1},
    "perk.spi.blood_channel": {"vitality_rule": "channel"},
    "perk.spi.blood_mastery": {"vitality_rule": "mastery"},
    "perk.str_vit.juggernaut": {"heavy_armor_surcharge_reduction": 1},
    "perk.agi_vit.trailblazer": {"foot_terrain_bonus": 10},
}
# M8.2 (tests/test_m82_limited_use.py) completed or reclassified the facets this tranche left pending.
M82_ADDED = {"perk.vit.immovable": {"hold_the_line_free": 1}}
STILL_BLOCKED = {"perk.agi.acrobatic_recovery": "C-PRONE"}
M82_COUNTS = {"complete": 81, "partial": 15, "pending": 32, "blocked": 22}   # A10 Well Read; Stream A 81/14/33/22; M8.3 77/11/38/24; M8.2 76/11/38/25; M8.1 66/13/50/21


def perk(key):
    return {"id": key if key.startswith("perk.") else "perk." + key, "version": 1}


def W(key):
    return {"id": "weapon." + key, "version": 1}


class Tranche(m4.M4):
    for _name in [n for n in dir(m4.M4) if n.startswith("test_")]:
        locals()[_name] = None                       # this suite's own tests only

    def setUp(self):
        super().setUp()
        eq.import_equipment(self.db, ROOT / "review/Caldris-Equipment-Materials-v0.1.zip")
        import_review(self.db, ROOT / "review/Caldris-Perks-v0.1.zip")

    def dm(self, op, faces=(), **values):
        action = dict(op=op, **values)
        rev = k.state(self.db)["revision"]
        return k.transact(self.db, dict(id=f"dm-{rev}", expected_revision=rev, actions=[action]), Faces(faces), dm=True)["outcomes"][0]

    def person(self, who, stats=None, perks=(), gear=(), aptitude="Kindled", **extra):
        """A synthetic sheet saved through the native validator; perks are the pinned catalogue rows."""
        if not self.db.execute("select 1 from actor where id=?", (who,)).fetchone():
            self.make(who)
        actor = self.worker(who)
        actor["stats"] = ZERO | {"INT": 2} | (stats or {})
        actor["perks"] = [perk(p) for p in perks]
        actor["aptitude"] = aptitude
        actor["xp"] = 250 * 30 * 29                  # level 30: budgets cover every synthetic stat line
        actor["gear"] = [g for g in actor["gear"] if g["entry"]["id"].startswith("fixture.material")] + list(gear)
        actor.update(extra)
        if aptitude == "Unkindled":
            actor["resources"]["mp"] = None
        actor["carried_g"] = eq.mass(self.db, actor)
        e.save(self.db, who, actor)
        return actor

    def fresh(self):
        """A new disposable save for each parameterized case."""
        Tranche.setUp(self) if type(self).setUp is Tranche.setUp else type(self).setUp(self)

    def held(self, weapon, hand="right"):
        return dict(entry=W(weapon), location=hand, count=1)

    def swing(self, who, weapon, faces, skill="Bladed Weapons", attribute="STR", target="foe", **kw):
        return self.tx("attack", actor=who, target=target, reason="Synthetic strike",
                       weapon=None if weapon is None else W(weapon), skill=skill, attribute=attribute, modifier=0,
                       advantage=False, disadvantage=False, harm=HARM, faces=list(faces) + TRAIL, **kw)


class Coverage(Tranche):
    def test_exact_row_mapping_and_status_counts(self):
        for key, effects in NEW.items():
            prog = cm.perk_program(perk(key), c.record(self.db, perk(key), {"perk"}))
            self.assertEqual(prog["effects"], effects | M82_ADDED.get(key, {}), key)
            self.assertEqual(prog["pending"], {}, key)
            self.assertEqual(set(prog["blocked"].values()), {STILL_BLOCKED[key]} if key in STILL_BLOCKED else set(), key)
        self.assertLessEqual(set(NEW), {key for key, p in cm.PERKS.items() if p["effects"]})
        self.assertLessEqual({x for p in cm.PERKS.values() for x in p["effects"]}, set(cm.PERK_EFFECTS))
        counts = {}
        for prog in cm.PERKS.values():
            counts[cm.perk_status(prog)] = counts.get(cm.perk_status(prog), 0) + 1
        self.assertEqual(counts, M82_COUNTS)

    def test_an_unknown_effect_key_cannot_be_mapped(self):
        with self.assertRaises(AssertionError):
            cm._p(effects={"free_damage": 1})


class Purchase(Tranche):
    def buy(self, who, key):
        return self.tx("buy_perk", actor=who, entry=perk(key), public=None)

    def test_purchase_minima_prerequisites_aptitude_and_respec(self):
        self.person("pc", stats={"STR": 0})
        before = self.worker()
        with self.assertRaisesRegex(ValueError, "natural prerequisite unmet"):
            self.buy("pc", "perk.str.heavy_hitter")
        self.assertEqual(self.worker(), before)
        self.person("pc", stats={"STR": 1, "AGI": 1})
        points = c.derived(self.db, self.worker())["perk_points"]
        self.assertEqual(self.buy("pc", "perk.str.heavy_hitter")["perk_points"], points - 1)
        self.buy("pc", "perk.agi.marksmans_eye")
        with self.assertRaisesRegex(ValueError, "natural prerequisite unmet"):
            self.buy("pc", "perk.str.armor_breaker")                                    # STR 3 natural minimum
        un = self.person("un", stats={"SPI": 3}, aptitude="Unkindled", affinities=[], spells=[])
        with self.assertRaisesRegex(ValueError, "perk aptitude unmet"):
            self.buy("un", "perk.spi.mana_well")                                         # Kindled only
        with self.assertRaisesRegex(ValueError, "missing or circular perk prerequisite"):
            self.buy("un", "perk.spi.blood_channel")                                     # its chain starts Kindled-only
        # A complete perk whose prerequisite is not yet executable stays unpurchasable (locked).
        actor = self.person("lk", stats=dict.fromkeys(c.ATTRIBUTES, 5))
        with self.assertRaisesRegex(ValueError, "missing or circular perk prerequisite"):
            self.buy("lk", "perk.agi_vit.trailblazer")
        with self.assertRaisesRegex(ValueError, "not yet executable"):
            self.buy("lk", "perk.int.well_read")
        # Individual respec refunds the perk's one point and removes its live effect.
        plan = dict(mode="individual", remove=[perk("perk.str.heavy_hitter")])
        quote = c.respec_plan(self.db, self.worker(), plan)
        self.assertEqual((quote["removed"], quote["refunded_points"]), ([perk("perk.str.heavy_hitter")], 1))
        self.assertEqual(c.perk_effect(self.db, self.worker(), "heavy_melee_damage"), 2)
        self.assertEqual(c.perk_effect(self.db, {**self.worker(), "perks": quote["perks"]}, "heavy_melee_damage"), 0)


class Physical(Tranche):
    def duel(self, perks=(), weapon="greatsword", stats=None, foe_gear=()):
        self.person("pc", stats=stats or {"STR": 5, "AGI": 5}, perks=perks, gear=[self.held(weapon, "both")])
        self.person("foe", gear=list(foe_gear))

    def test_heavy_hitter_only_on_heavy_melee_weapons(self):
        for perks, weapon, expected in ((["perk.str.heavy_hitter"], "greatsword", 3 + 3 + 5 + 2), ([], "greatsword", 3 + 3 + 5),
                                        (["perk.str.heavy_hitter"], "longsword", 3 + 5)):
            with self.subTest(perks=perks, weapon=weapon):
                self.duel(perks, weapon)
                out = self.swing("pc", weapon, [15, 3, 3])
                self.assertEqual(out["damage"], expected)

    def test_brutal_critical_adds_one_die_on_a_natural_twenty_only(self):
        self.duel(["perk.str.heavy_hitter", "perk.str.brutal_critical"], "longsword")
        crit = self.swing("pc", "longsword", [20, 1, 1, 1])
        self.assertEqual(len(crit["rolls"][1]["faces"]), 3)                      # 1 die x2 doubling, +1 Brutal
        self.duel([], "longsword")
        self.assertEqual(len(self.swing("pc", "longsword", [20, 1, 1])["rolls"][1]["faces"]), 2)
        self.duel(["perk.str.heavy_hitter", "perk.str.brutal_critical"], "longsword")
        self.assertEqual(len(self.swing("pc", "longsword", [19, 1])["rolls"][1]["faces"]), 1)
        self.duel(["perk.str.heavy_hitter", "perk.str.brutal_critical"], "rapier")
        finesse = self.swing("pc", "rapier", [20, 1, 1], attribute="AGI")
        self.assertEqual(len(finesse["rolls"][1]["faces"]), 2)                    # AGI attack: no extra die

    def test_armor_breaker_reduces_worn_armor_only(self):
        plate = dict(entry={"id": "armor.partial_plate", "version": 1}, location="torso", count=1)
        self.duel(["perk.str.heavy_hitter", "perk.str.armor_breaker"], "greatsword", foe_gear=[plate])
        hit = self.swing("pc", "greatsword", [17, 3, 3])
        self.duel(["perk.str.heavy_hitter"], "greatsword", foe_gear=[plate])
        base = self.swing("pc", "greatsword", [17, 3, 3])
        self.assertEqual(hit["damage"] - base["damage"], 2)
        self.duel(["perk.str.heavy_hitter", "perk.str.armor_breaker"], "greatsword")
        self.assertEqual(self.swing("pc", "greatsword", [17, 3, 3])["damage"], 3 + 3 + 5 + 2)  # no armor: nothing to break

    def bow(self, perks, weapon="shortbow"):
        ammo = c.record(self.db, W(weapon), {"weapon"})["profile"]["ammunition_id"]
        self.person("pc", stats={"AGI": 5}, perks=perks,
                    gear=[self.held(weapon, "both"), dict(entry={"id": ammo, "version": 1}, location="pouch", count=20)])
        self.person("foe")

    def shoot(self, weapon="shortbow", faces=(10, 3), **kw):
        return self.swing("pc", weapon, faces, skill="Archery", attribute="AGI", **kw)

    def test_marksmans_eye_deadeye_and_longshot(self):
        hit = lambda **kw: self.shoot(**kw)["rolls"][0]
        self.bow([])
        base = hit(distance_m=20)["total"]
        self.bow(["perk.agi.marksmans_eye"])
        self.assertEqual(hit(distance_m=20)["total"], base)                       # no turn outside battle: fails closed
        self.bow(["perk.agi.marksmans_eye", "perk.agi.deadeye"])
        for cover, added in (("none", 0), ("partial", 0), ("substantial", 3)):
            with self.subTest(cover=cover):
                self.assertEqual(hit(distance_m=20, cover=cover)["dc"], 10 + added)
        self.bow([])
        self.assertEqual(hit(distance_m=20, cover="partial")["dc"], 12)
        # Longshot: shortbow 40 m -> 60 m effective, maximum 120 m; a sling is not a bow.
        self.bow(["perk.agi.marksmans_eye", "perk.agi.deadeye", "perk.agi.longshot"])
        self.assertEqual(len(hit(distance_m=60, faces=(10, 3, 3))["faces"]), 1)  # within effective range
        self.assertEqual(len(hit(distance_m=61, faces=(10, 3, 3))["faces"]), 2)  # beyond it: disadvantage
        self.shoot(distance_m=120)
        with self.assertRaisesRegex(ValueError, "beyond maximum range"):
            self.shoot(distance_m=121)
        self.bow([])
        self.assertEqual(len(hit(distance_m=41, faces=(10, 3, 3))["faces"]), 2)
        with self.assertRaisesRegex(ValueError, "beyond maximum range"):
            self.shoot(distance_m=81)
        self.bow(["perk.agi.marksmans_eye", "perk.agi.deadeye", "perk.agi.longshot"], "sling")
        with self.assertRaisesRegex(ValueError, "beyond maximum range"):
            self.shoot("sling", distance_m=61)

    def test_marksmans_eye_needs_a_stationary_shooter_in_battle(self):
        self.bow(["perk.agi.marksmans_eye"])
        base = 10 + 5 + c.skill_rank(self.worker()["skills"].get("Archery", {"allocated": 0, "earned_units": 0}))
        for step, distance, expected in ((0, 20, base + 1), (0, 2, base), (3, 20, base)):
            with self.subTest(step=step, distance=distance):
                self.tx("start_battle", actor=None, actors=["pc", "foe"], faces=[18, 2])
                if step:
                    self.tx("move", meters=step)
                self.assertEqual(self.shoot(distance_m=distance)["rolls"][0]["total"], expected)
                self.tx("end_battle", resolution="truce", reason="Synthetic pause")


class Locked(Tranche):
    """Complete perks whose prerequisite is not yet executable cannot be held (the save validator refuses them), so
    their consumers are exercised with the effect facet injected at the shared resolver."""
    def inject(self, effects):
        from unittest import mock
        return mock.patch.object(c, "perk_effects", lambda db, actor: effects if actor.get("id", "pc") == "pc" else {})

    def test_the_locked_perks_cannot_be_held(self):
        for prerequisite, key in (("perk.agi_vit.survivalist", "perk.agi_vit.trailblazer"), ("perk.int.efficient_craftsman", "perk.int.master_artisan")):
            with self.subTest(key=key):
                with self.assertRaisesRegex(ValueError, "perk not yet executable|missing or circular perk prerequisite"):
                    self.person("pc", stats=dict.fromkeys(c.ATTRIBUTES, 5), perks=[prerequisite, key])

    def test_precision_strike_lowers_called_dc_for_finesse_and_ranged_only(self):
        for weapon, attribute, added in (("rapier", "AGI", 3), ("longsword", "STR", 5)):
            with self.subTest(weapon=weapon):
                self.person("pc", stats={"STR": 3, "AGI": 3}, gear=[self.held(weapon, "both")])
                self.person("foe")
                with self.inject({"called_strike_dc_reduction": [2]}):
                    called = self.swing("pc", weapon, [10, 3], attribute=attribute, maneuver="called")["rolls"][0]["dc"]
                self.assertEqual(called, 10 + added)


class Maneuvers(Tranche):
    TERMS = dict(attribute="STR", skill="Athletics", modifier=0)

    def battle(self, perks=(), foe_perks=(), stats=None, gear=()):
        self.fresh()
        self.person("pc", stats=stats or {"STR": 5, "VIT": 5, "AGI": 5}, perks=perks, gear=list(gear))
        self.person("foe", stats={"STR": 5, "VIT": 5, "AGI": 5}, perks=foe_perks)
        self.tx("start_battle", actor=None, actors=["pc", "foe"], faces=[18, 2])

    def oppose(self, name, outcome, faces, **kw):
        return self.tx("maneuver", name=name, target="foe", outcome=outcome,
                       opposition=dict(attacker=self.TERMS, defender=self.TERMS, binary="threshold"), faces=faces, **kw)

    def sp(self, who="pc"):
        return self.worker(who)["resources"]["sp"]

    def test_stamina_discounts_apply_before_the_armor_surcharge(self):
        for perks, name, cost in ((["perk.vit.deep_reserves", "perk.vit.efficient_exertion"], "sprint", 1), ([], "sprint", 2),
                                  (["perk.str.iron_grip", "perk.str.wrestling_expert"], "grapple", 1), ([], "grapple", 2)):
            with self.subTest(perks=perks, name=name):
                self.battle(perks)
                before = self.sp()
                if name == "sprint":
                    self.tx("maneuver", name="sprint")
                else:
                    self.oppose("grapple", "restrained", [10, 10])
                self.assertEqual(before - self.sp(), cost)

    def test_sweeping_strike_cleave_costs_two_and_still_resolves_both_attacks(self):
        for perks, cost in ((["perk.str.heavy_hitter", "perk.str.sweeping_strike"], 2), (["perk.str.heavy_hitter"], 4)):
            with self.subTest(perks=perks):
                self.fresh()
                self.person("pc", stats={"STR": 5, "VIT": 5}, perks=perks, gear=[self.held("greatsword", "both")])
                self.person("foe"); self.person("foe2")
                self.tx("start_battle", actor=None, actors=["pc", "foe", "foe2"], faces=[18, 2, 1])
                before = self.sp()
                hit = dict(reason="Synthetic sweep", weapon=W("greatsword"), skill="Bladed Weapons", attribute="STR",
                           modifier=0, advantage=False, disadvantage=False, harm=HARM)
                out = self.tx("maneuver", name="cleave", adjacent=True,
                              attacks=[dict(hit, target="foe"), dict(hit, target="foe2")], faces=[15, 3, 3, 20, 15, 3, 3] + TRAIL)  # 20: the first target resists injury
                self.assertEqual((before - self.sp(), [x["damage"] for x in out["attacks"]]), (cost, [13, 13]))

    def test_opposed_bonuses_belong_to_the_side_that_holds_them(self):
        # Ties favor the existing situation: equal faces fail; +2 to the attacker turns 10 vs 11 into a win.
        for perks, foe_perks, name, outcome, faces, won in (
                (["perk.str.forceful_blow"], [], "shove", "displaced", [10, 11], True),
                ([], [], "shove", "displaced", [10, 11], False),
                (["perk.str.iron_grip", "perk.str.wrestling_expert"], [], "grapple", "restrained", [10, 11], True),
                ([], [], "grapple", "restrained", [12, 11], True)):
            with self.subTest(perks=perks, foe_perks=foe_perks, name=name):
                self.battle(perks, foe_perks)
                out = self.oppose(name, outcome, faces)
                self.assertEqual(out["applied"], won)
                if name == "shove":
                    self.assertEqual(out.get("extra_displacement_m"), 1 if won and perks else None)
        # Immovable is partial (Hold the Line is pending), so its defender bonus is exercised by injection; the
        # attacker never reads a defender key.
        for name, outcome in (("shove", "displaced"), ("grapple", "restrained"), ("disarm", "disarmed")):
            with self.subTest(injected=name):
                self.battle()
                with mock_effects({"resist_grapple_shove": [2], "resist_disarm": [2]}):
                    self.assertFalse(self.oppose(name, outcome, [12, 11])["applied"])
                self.battle()
                self.assertTrue(self.oppose(name, outcome, [12, 11])["applied"])
        self.battle()
        with mock_effects({"resist_prone": [2]}):
            self.assertFalse(self.oppose("shove", "prone", [12, 11])["applied"])
            self.battle()
            self.assertTrue(self.oppose("shove", "displaced", [12, 11])["applied"])   # prone resistance only

    def test_iron_grip_and_escape_artist_in_a_grapple_escape(self):
        for escaper, holder, faces, released in (([], [], [12, 11], True), ([], ["perk.str.iron_grip"], [12, 11], False),
                                                 (["perk.agi.surefooted", "perk.agi.escape_artist"], ["perk.str.iron_grip"], [12, 11], True)):
            with self.subTest(escaper=escaper, holder=holder):
                self.battle(holder, escaper)
                self.assertTrue(self.oppose("grapple", "restrained", [20, 1])["applied"])
                self.tx("end_turn")
                out = self.tx("release_condition", actor="foe", target="foe", source="pc", condition="restrained",
                              route="escape", reason="Synthetic struggle", faces=faces)
                self.assertEqual(out["released"], released)

    def test_juggernaut_needs_the_strength_requirement_and_does_not_stack(self):
        plate = dict(entry={"id": "armor.partial_plate", "version": 1}, location="torso", count=1)
        jug = ["perk.str.heavy_hitter", "perk.vit.deep_reserves", "perk.str_vit.juggernaut"]
        for perks, strength, handling, surcharge in ((jug, 3, 0, 0), ([], 3, 0, 1), (jug, 1, 0, 1), (jug, 3, 375, 0), ([], 3, 375, 0)):
            with self.subTest(perks=perks, strength=strength, handling=handling):
                self.fresh()
                actor = self.person("pc", stats={"STR": strength, "VIT": 3}, perks=perks if strength >= 3 else [],
                                    gear=[plate])
                if strength < 3:                                   # natural minimum unmet: a STR 3 holder, weakened
                    actor = self.person("pc", stats={"STR": 3, "VIT": 3}, perks=perks, gear=[plate])
                    actor["modifiers"]["synthetic"] = {"STR": strength - 3}
                actor["skills"]["Armor Handling"] = dict(allocated=0, earned_units=handling * 3600)
                self.assertEqual(eq.strenuous_cost(self.db, actor), surcharge)


class Recovery(Tranche):
    def test_efficient_exertion_restores_sp_after_five_minutes(self):
        for perks, seconds, full in ((["perk.vit.deep_reserves", "perk.vit.efficient_exertion"], 300, True),
                                     (["perk.vit.deep_reserves", "perk.vit.efficient_exertion"], 299, False),
                                     (["perk.vit.deep_reserves"], 300, False), (["perk.vit.deep_reserves"], 600, True)):
            with self.subTest(perks=perks, seconds=seconds):
                self.fresh()
                self.person("pc", stats={"VIT": 3}, perks=perks)
                self.tx("spend_resource", pool="sp", amount=3, reason="Synthetic exertion", public=None)
                self.tx("rest", seconds=seconds, safe=True, public=None)
                sheet = c.sheet(self.db, "pc")
                self.assertEqual(sheet["resources"]["sp"] == sheet["maxima"]["sp"], full)

    def test_blood_channel_and_mastery_vitality_costs(self):
        chain = ["perk.spi.mana_well", "perk.spi.blood_channel"]
        for perks, missing, hp in (([], 3, 6), (chain, 3, 5), (chain, 1, 1), (chain + ["perk.spi.blood_mastery"], 3, 3), (chain, 0, 0)):
            with self.subTest(perks=perks, missing=missing):
                actor = self.person("pc", stats={"SPI": 5}, perks=perks)
                actor["resources"]["mp"] = 2
                paid = e.pay(self.db, "pc", actor, 2 + missing, True, [])
                self.assertEqual((paid["hp"], actor.get("vitality", 0)), (hp, hp))
        actor = self.person("pc", stats={"SPI": 5}, perks=chain)
        actor["resources"]["mp"] = 0
        with self.assertRaisesRegex(ValueError, "vitality payment requires consent"):
            e.pay(self.db, "pc", actor, 1, False, [])

    def dying(self):
        target = self.person("foe")
        target["resources"]["hp"] = 0
        e.set_life(self.db, "foe", target, "dying")
        e.save(self.db, "foe", target)

    def test_clinical_authority_turns_a_near_success_into_stabilization(self):
        chain = ["perk.int.clinical_eye", "perk.int.steady_hands", "perk.int.clinical_authority"]
        for perks, margin, stable in ((chain, -1, True), (chain, -4, True), (chain[:2], -1, False), (chain, -5, False), ([], 0, True)):
            with self.subTest(perks=perks, margin=margin):
                self.fresh()
                self.person("pc", stats={"INT": 5}, perks=perks)
                self.dying()
                total = 10 + 5 + e.rank(self.worker(), "Medicine")
                out = self.tx("stabilize", target="foe", dc=total - margin, binary="threshold", faces=[10])
                self.assertEqual(out["stabilized"], stable)

class Crafting(Tranche):
    def mundane(self):
        r = copy.deepcopy(k.lookup(self.db, "fixture.recipe"))
        r["data"]["outputs"] = [dict(entry=m4.ref("equipment"), count=1)]
        r["data"]["production"]["quality_limit"] = "masterwork"
        r["version"] = 2
        author.author_import(self.db, [r])
        return dict(id=r["id"], version=2)

    def finish(self, recipe, quality, perks):
        self.fresh()
        recipe = self.mundane() if recipe is None else recipe
        self.person("pc", stats={"INT": 5}, perks=perks,
                    gear=[dict(entry=m4.ref("equipment"), count=1)])
        self.tx("learn_recipe", source="Synthetic instruction", recipe=recipe)
        self.tx("start_project", project="a", recipe=recipe, station="fixture.equipment", batch=1, quality=quality)
        self.tx("work_project", project="a", seconds=60)
        self.tx("finish_project", project="a", faces=[10])
        rolls = json.loads(self.db.execute("select result from dice order by rowid desc limit 1").fetchone()[0])
        return rolls[0]["terms"] | rolls[0]["result"]

    def test_methodical_craftsman_aids_mundane_non_consumable_crafts_only(self):
        mundane = None                                                            # the equipment-output variant
        base = self.finish(mundane, "standard", [])
        self.assertEqual(self.finish(mundane, "standard", ["perk.int.methodical_craftsman"])["modifier"], base["modifier"] + 2)
        consumable = m4.ref("recipe")                                             # its output is a consumable
        self.assertEqual(self.finish(consumable, "standard", ["perk.int.methodical_craftsman"])["modifier"],
                         self.finish(consumable, "standard", [])["modifier"])

    def test_master_artisan_quality_dc_on_superior_and_masterwork_only(self):
        from engine import professions as pr
        mundane = None
        with mock_effects({"mundane_craft_quality_dc_reduction": [2]}):
            for quality in ("fine", "superior", "masterwork"):
                with self.subTest(quality=quality):
                    self.assertEqual(self.finish(mundane, quality, [])["dc"],
                                     10 + pr.QUALITY_DC[eq.QUALITIES.index(quality)] - 2 * (quality != "fine"))


def mock_effects(effects):
    from unittest import mock
    return mock.patch.object(c, "perk_effects", lambda db, actor: effects)


class Travel(Tranche):
    def setUp(self):
        super().setUp()
        from engine import world
        from test_m6 import pack
        world.install(self.db, pack())
        self.dm("locate_fixture", actor="pc", place="a")

    def test_long_haul_is_solo_walking_only_and_pinned_for_audit(self):
        from engine import atlas
        base = atlas.plan(self.db, "pc", "ab", "walk")["seconds"]
        self.person("pc", stats={"VIT": 1}, perks=["perk.vit.long_haul"])
        quick = atlas.plan(self.db, "pc", "ab", "walk")
        self.assertEqual(quick["perk_pace"], {"walk_speed_pct": [120]})
        self.assertLess(quick["seconds"], base)
        self.assertEqual(atlas.plan(self.db, "pc", "ab", "walk", party="pair")["seconds"], base)
        self.assertEqual(atlas.plan(self.db, "pc", "ab", "forced")["seconds"],
                         atlas.duration(atlas.world.item(self.db, "ab", "route"), "forced", 100, None))
        self.dm("travel", actor="pc", route="ab", mode="walk", background=True)
        j = atlas.presence(self.db, "pc")
        self.assertEqual((j["duration"], j["terms"]["perk_pace"]), (quick["seconds"], {"walk_speed_pct": [120]}))
        self.person("pc", stats={"VIT": 1}, perks=[])                              # a later change cannot re-time it
        portable.validate(self.db)
        terms = atlas.presence(self.db, "pc")["terms"]
        for bad in ({"walk_speed_pct": [200]}, {"free": [1]}, {"walk_speed_pct": 120}):
            with self.subTest(bad=bad):
                self.assertRaisesRegex(ValueError, "invalid travel pace pin", atlas.pinned_pace, dict(terms, perk_pace=bad))

    def test_trailblazer_terrain_bonus_caps_at_one(self):
        from engine import atlas, world
        for terrain in world.TERRAIN:
            data = dict(terrain=terrain, distance_m=30000)
            for mode in ("walk", "forced", "horse"):
                with self.subTest(terrain=terrain, mode=mode):
                    plain = atlas.duration(data, mode, 100, None)
                    boosted = atlas.duration(data, mode, 100, None, {"foot_terrain_bonus": [10]})
                    t = world.TERRAIN[terrain]
                    if mode != "horse" and terrain in ("forest", "hills", "swamp"):
                        t = min(100, t + 10)
                    den = world.SPEED[mode] * 1000 * t * 100
                    self.assertEqual(boosted, (30000 * 86400 * 10000 + den - 1) // den)
                    self.assertLessEqual(boosted, plain)


import test_m8_creatures as creature_suite


class CreatureHolds(creature_suite.Holds):
    for _name in [n for n in dir(creature_suite.Holds) if n.startswith("test_")]:
        locals()[_name] = None

    def test_escape_artist_applies_to_mundane_creature_holds_only(self):
        import_review(self.db, ROOT / "review/Caldris-Perks-v0.1.zip")
        for creature, ability, dc, perks, bonus in (("creature.giant_spider", "web", 14, ["perk.agi.surefooted", "perk.agi.escape_artist"], 3),
                                                    ("creature.giant_spider", "web", 14, [], 0),
                                                    ("creature.vinecat", "vines", 15, ["perk.agi.surefooted", "perk.agi.escape_artist"], 0)):
            with self.subTest(creature=creature, perks=perks):
                who = f"pc{len(perks)}{ability}"
                self.make(who)
                actor = c.load(self.db, who)
                actor.update(stats=ZERO | {"AGI": 3, "INT": 2}, perks=[perk(p) for p in perks], xp=250 * 30 * 29)
                e.save(self.db, who, actor)
                self.spawn("h" + who, creature, near=who)
                extra = dict(scene="existing vines") if ability == "vines" else {}
                self.hold("h" + who, ability, [dict(target=who, distance_m=5)], [1], **extra)
                brawn = c.derived(self.db, actor)["effective"]["STR"] + e.rank(actor, "Athletics")
                out = self.op(dict(op="release_condition", actor=who, target=who, source="h" + who, condition="restrained",
                                   reason="Synthetic struggle", route="escape", public=True,
                                   ability=dict(attribute="STR", skill="Athletics")), [dc - brawn - 3])
                self.assertEqual(out["released"], bonus == 3)


class Persistence(Tranche):
    def test_export_restore_and_exact_retry_of_a_perk_driven_attack(self):
        self.person("pc", stats={"STR": 5}, perks=["perk.str.heavy_hitter"], gear=[self.held("greatsword", "both")])
        self.person("foe")
        rev = k.state(self.db)["revision"]
        action = dict(op="attack", actor="pc", target="foe", reason="Synthetic strike", weapon=W("greatsword"),
                      skill="Bladed Weapons", attribute="STR", modifier=0, advantage=False, disadvantage=False,
                      harm=HARM, public=True)
        request = dict(id="perk-strike", expected_revision=rev, actions=[action])
        first = k.transact(self.db, request, Faces([15, 3, 3] + TRAIL))
        self.assertEqual(first["outcomes"][0]["damage"], 3 + 3 + 5 + 2)
        self.assertEqual(k.transact(self.db, request, Faces([])), first)          # receipt replay, no new dice
        portable.export(self.db, self.root / "t.zip")
        portable.restore(self.root / "t.zip", self.root / "t")
        db = k.connect(self.root / "t/state.sqlite")
        self.addCleanup(db.close)
        portable.validate(db)
        self.assertEqual(k.transact(db, request, Faces([])), first)
        self.assertEqual(c.perk_effects(db, c.load(db, "pc")), {"heavy_melee_damage": [2]})


if __name__ == "__main__":
    unittest.main()
