"""M8 section 2: the native consumers of the five formerly blocked ancestry traits, and every ancestry check purpose
through the real check route. Each trait is compared with a character who lacks it."""
import unittest
from unittest import mock

import test_m8_ancestry_runtime as base
from engine import ancestry, characters as c, creatures, encounter, equipment, kernel as k, portable, views
from test_m3 import Faces, HARM


class Traits(unittest.TestCase):
    setUp_runtime = base.Runtime.setUp
    tx = base.Runtime.tx
    doc = base.Runtime.doc
    create = base.Runtime.create

    def setUp(self):
        with mock.patch.object(base, "ALL", [*base.ALL, None]):       # the runtime fixture offers all but the last
            self.setUp_runtime()
        self.create("plain", self.doc("orc", {}))

    def check(self, who, terms, faces=(10,), dm=True, **extra):
        action = dict(op="character_check", actor=who, attribute="CHA", skill="Acrobatics", modifier=0, dc=12,
                      stakes="Synthetic", public=True, surroundings=terms) | extra
        return self.tx([action], dm=dm, faces=faces)["outcomes"][0]["total"]

    def refused(self, reason, call, *args, **kw):
        before = k.state(self.db)["revision"], [tuple(r) for r in self.db.execute("SELECT * FROM actor")]
        with self.assertRaisesRegex(ValueError, reason):
            call(*args, **kw)
        self.assertEqual((k.state(self.db)["revision"], [tuple(r) for r in self.db.execute("SELECT * FROM actor")]), before)

    def test_every_ancestry_is_selectable_and_a_mixed_package_carries_its_trait(self):
        self.assertEqual(set(ancestry.PINS), {"ancestry.beastkin", "ancestry.draconic", "ancestry.dwarf", "ancestry.elf",
                                              "ancestry.fae_blooded", "ancestry.halfling", "ancestry.human",
                                              "ancestry.mixed_heritage", "ancestry.orc", "ancestry.riverborn"})
        self.assertTrue(all(not ancestry.blockers(key) for key in ancestry.PINS))
        choices = {"beastkin": {"sense": "scent", "locomotion": "climbing"}, "draconic": {"thermal": "warm"},
                   "elf": {"attribute": "AGI"}, "human": {"attribute": "VIT", "skill": "Lore"}, "mixed_heritage": dict(
                       heritages=["ancestry.elf", "ancestry.halfling"], package="ancestry.halfling", package_choices={})}
        for key in ancestry.PINS:
            short = key.removeprefix("ancestry.")
            with self.subTest(ancestry=short):
                self.assertIn("ancestry_selection", self.create("a-" + short, self.doc(short, choices.get(short, {}))))
                ancestry.executable(self.db, ancestry.ref(key))
        tight = dict(passage=dict(squeezing=4, fits=True))
        dim = dict(lighting=dict(light="ordinary_dim", distance_m=10, penalty=4))
        self.assertEqual(self.check("a-mixed_heritage", tight) - self.check("plain", tight), 4)
        self.assertEqual(self.check("a-mixed_heritage", dim, sight="other"), self.check("plain", dim, sight="other"))
        portable.validate(self.db)

    def test_small_passage_removes_only_the_squeezing_penalty(self):
        self.create("half", self.doc("halfling", {}))
        tight = dict(passage=dict(squeezing=3, fits=True))
        self.assertEqual((self.check("half", tight), self.check("plain", tight)), (10, 7))
        self.refused("must physically fit", self.check, "half", dict(passage=dict(squeezing=3, fits=False)))
        self.refused("DM adjudication required", self.check, "half", tight, dm=False)
        self.refused("declare a surrounding", self.check, "half", {})

    def test_twilight_sight_needs_ordinary_dim_light_within_thirty_metres(self):
        self.create("elf", self.doc("elf", {"attribute": "INT"}))
        def seen(who, light, distance):
            return self.check(who, dict(lighting=dict(light=light, distance_m=distance, penalty=2)), sight="locate")
        self.assertEqual([seen("elf", "ordinary_dim", 30), seen("elf", "ordinary_dim", 31), seen("elf", "magical_darkness", 5),
                          seen("elf", "total_darkness", 5), seen("plain", "ordinary_dim", 5)], [10, 8, 8, 8, 8])
        self.refused("sight-reliant", self.check, "elf", dict(lighting=dict(light="ordinary_dim", distance_m=5, penalty=2)))

    def test_acclimation_needs_a_week_and_works_once_for_each_environment(self):
        self.create("human", self.doc("human", {"attribute": "VIT", "skill": "Lore"}))
        def terms(days=7, environment="high-desert"):
            return dict(acclimation=dict(environment=environment, resided_days=days, basis="Lived at the camp"))
        self.refused("a week of residence", self.check, "human", terms(6))
        self.refused("not held", self.check, "plain", terms())
        self.assertEqual(self.check("human", terms(), context="resistance", circumstances="Ordinary desert heat"), 12)
        self.assertEqual(c.load(self.db, "human")["acclimated"], ["high-desert"])
        self.refused("already used", self.check, "human", terms(30))
        self.assertEqual(self.check("human", terms(environment="coast")), 12)
        portable.validate(self.db)
        for who, value in (("human", ["coast", "coast"]), ("human", []), ("plain", ["coast"])):
            forged = dict(c.load(self.db, who), acclimated=value)
            with self.assertRaisesRegex(ValueError, "invalid acclimation record"):
                c.validate_actor(self.db, who, forged)

    def harm(self, who, dm=True, **change):
        action = dict(op="incidental_harm", actor=who, cause="incidental_noncombat_abrasion", loss=2,
                      reason="Scrapes along rough rock", public=True) | change
        return self.tx([action], dm=dm)["outcomes"][0]

    def test_scaled_extremities_reduce_incidental_abrasion_by_one_to_a_floor_of_zero(self):
        self.create("drake", self.doc("draconic", {"thermal": "cold"}))
        start = c.load(self.db, "drake")["resources"]["hp"]
        self.assertEqual([self.harm(who, loss=n)["damage"] for who, n in
                          (("drake", 2), ("drake", 1), ("plain", 2), ("plain", 1))], [1, 0, 2, 1])
        self.assertEqual(c.load(self.db, "drake")["resources"]["hp"], start - 1)
        self.refused("too severe", self.harm, "drake", loss=start)
        self.refused("unknown incidental cause", self.harm, "drake", cause="weapon_attack")
        self.refused("DM adjudication required", self.harm, "drake", dm=False)
        self.tx([dict(op="encounter", actor="plain", active=True)])
        self.refused("outside combat", self.harm, "drake")

    def breath(self, who, seconds, dm=True):
        return self.tx([dict(op="hold_breath", actor=who, baseline_seconds=40, seconds=seconds, basis="Calm water",
                             public=True)], dm=dm)["outcomes"][0]

    def test_breath_control_doubles_the_dms_ordinary_limit_and_spends_real_time(self):
        self.create("river", self.doc("riverborn", {}))
        self.refused("limit of 40 seconds", self.breath, "plain", 41)
        self.refused("limit of 80 seconds", self.breath, "river", 81)
        self.refused("DM adjudication required", self.breath, "river", 10, dm=False)
        before = k.state(self.db)["seconds"]
        out = self.breath("river", 80)
        self.assertEqual((out["limit_seconds"], out["held_seconds"], k.state(self.db)["seconds"]), (80, 80, before + 80))
        self.tx([dict(op="schedule", id="call", due=before + 100, notice="A shout", decision=True, public=True)])
        out = self.breath("river", 60)
        self.assertEqual((out["held_seconds"], k.state(self.db)["seconds"]), (20, before + 100))   # an interruption is honest
        self.tx([dict(op="answer", id="call", choice="Surface")])
        self.tx([dict(op="encounter", actor="plain", active=True)])
        self.assertEqual((self.breath("river", 60)["held_seconds"], k.state(self.db)["seconds"]), (0, before + 100))

    def test_every_check_purpose_counts_once_through_the_resolver(self):
        packages = {"ancestry.beastkin": [{"sense": s, "locomotion": m} for s, m in (("scent", "climbing"), ("hearing", "surefooted"))],
                    "ancestry.draconic": [{"thermal": "warm"}, {"thermal": "cold"}], "ancestry.elf": [{"attribute": "INT"}],
                    "ancestry.human": [{"attribute": "VIT", "skill": "Lore"}]}
        counted = set()
        for key in ancestry.HERITAGES:
            for n, choices in enumerate(packages.get(key, [{}])):
                who = f"{key[9:]}{n}"
                self.create(who, self.doc(key[9:], choices))
                selection = ancestry.restored(self.db, c.load(self.db, who))
                for purpose, scope in ancestry.scopes(selection).items():
                    skill = scope["skills"][0] if scope["skills"] != ("any",) else "Athletics"
                    context = scope["contexts"][0]
                    action = dict(op="character_check", actor=who, attribute="VIT", skill=skill, modifier=0, dc=12,
                                  stakes="Synthetic", public=True)
                    if context != "active":
                        action.update(context=context, circumstances="Synthetic")
                    claim = dict(trait_scopes=[dict(source=ancestry.ref(key), purpose=purpose)])
                    plain, scoped = (self.tx([action | extra], dm=True, faces=[10])["outcomes"][0]["total"] for extra in ({}, claim))
                    self.assertEqual(scoped - plain, scope["amount"], purpose)
                    counted.add(purpose)
        self.assertEqual(counted, {check.purpose for checks in ancestry.CHECKS.values() for check in checks})


class Bonuses(Traits):
    """The always-on D&D-style bonuses (player ruling, 2026-12-24), each compared with the same draft without them."""

    def setUp(self):
        super().setUp()
        self.create("none", dict(base.draft(), origin=self.origin))
        self.base = c.derived(self.db, c.load(self.db, "none"))

    def make(self, key, choices=None):
        actor = self.create(key, self.doc(key, choices or {}))
        return actor, c.derived(self.db, actor)

    def roll(self, who, skill, attribute="CHA", faces=(10,)):
        return self.tx([dict(op="character_check", actor=who, attribute=attribute, skill=skill, modifier=0, dc=12,
                             stakes="Synthetic", public=True)], faces=faces)["outcomes"][0]

    def attack(self, who, target, faces, attribute="STR", harm=HARM):
        return self.tx([dict(op="attack", actor=who, target=target, weapon=None, attribute=attribute, skill="Unarmed",
                             modifier=0, advantage=False, disadvantage=False, harm=harm,
                             reason="Synthetic", public=True)], dm=True, faces=faces)["outcomes"][0]

    def hurt(self, who, kind, raw):
        actor = c.load(self.db, who)
        return encounter.damage(self.db, who, actor, raw, kind, dict(HARM), encounter.Rolls(Faces([10] * 4))), actor

    def test_each_ancestry_raises_one_attribute_and_one_skill_without_spending_points(self):
        rows = dict(beastkin=("AGI", "Survival", {"sense": "scent", "locomotion": "climbing"}), dwarf=("VIT", "Smithing", {}),
                    draconic=("STR", None, {"thermal": "warm"}), elf=("INT", "Investigation", {"attribute": "INT"}),
                    fae_blooded=("CHA", "Persuasion", {}), halfling=("AGI", "Stealth", {}),
                    human=("SPI", "Lore", {"attribute": "SPI", "skill": "Lore"}), riverborn=("SPI", "Athletics", {}))
        for key, (attribute, skill, choices) in rows.items():
            with self.subTest(ancestry=key):
                actor, view = self.make(key, choices)
                gained = {k: v - self.base["effective"][k] for k, v in view["effective"].items() if v != self.base["effective"][k]}
                self.assertEqual(gained, {attribute: 1})
                self.assertEqual(view["attribute_points"], self.base["attribute_points"])
                other = "VIT" if attribute != "VIT" else "CHA"
                if skill:
                    self.assertEqual(self.roll(key, skill, other)["total"] - self.roll("none", skill, other)["total"], 2)
                self.assertEqual(self.roll(key, "Acrobatics", other)["total"], self.roll("none", "Acrobatics", other)["total"])
                text = views.view(self.db, dict(view="sheet", viewer=key, args={}))["text"]
                self.assertIn(f"+1 {attribute}.", text)
                for line in ancestry.SIGNATURES["ancestry." + key]:
                    self.assertIn(line, text)
        portable.validate(self.db)

    def test_pools_defences_movement_and_the_human_perk_point(self):
        self.assertEqual(self.make("dwarf")[1]["maxima"]["hp"] - self.base["maxima"]["hp"], 4 + self.base["level"])
        elf, view = self.make("elf", {"attribute": "AGI"})
        self.assertEqual((view["magical_resistance"], view["physical_defense"]),
                         (self.base["magical_resistance"] + 1, self.base["physical_defense"] + 1))
        self.assertEqual((creatures.movement(self.db, elf), creatures.movement(self.db, c.load(self.db, "none"))), (12, 10))
        self.assertEqual(self.make("fae_blooded")[1]["magical_resistance"], self.base["magical_resistance"] + 2)
        self.assertEqual(self.make("human", {"attribute": "CHA", "skill": "Lore"})[1]["perk_points"], self.base["perk_points"] + 1)
        for bad in ({"skill": "Lore"}, {"attribute": "LUCK", "skill": "Lore"}):
            self.assertIn("invalid", self.create("bad", self.doc("human", bad)))

    def test_resistances_halve_only_their_own_damage(self):
        self.make("dwarf"), self.make("riverborn"), self.make("draconic", {"thermal": "warm"})
        for who, kind in (("dwarf", "poison"), ("riverborn", "cold"), ("draconic", "fire")):
            self.assertEqual((self.hurt(who, kind, 8)[0], self.hurt("none", kind, 8)[0], self.hurt(who, "acid", 8)[0]), (4, 8, 8), who)

    def test_halfling_luck_rerolls_a_natural_one_once_and_cannot_be_claimed(self):
        self.make("halfling")
        out = self.roll("halfling", "Lore", faces=(1, 15))
        self.assertEqual((out["faces"], out["lucky_reroll"]), ([15], True))
        self.assertEqual(self.roll("halfling", "Lore", faces=(1, 1))["faces"], [1])
        self.assertEqual(self.roll("none", "Lore", faces=(1,))["faces"], [1])
        self.assertTrue(self.attack("halfling", "none", (1, 19, 4))["hit"])
        self.refused("unexpected check terms", self.tx, [dict(op="check", kind="skill", attribute="AGI", attribute_modifier=0,
                     proficiency=0, modifier=0, dc=10, stakes="Synthetic", public=True, lucky=True)], faces=(1, 15))

    def test_beastkin_claws_and_orc_savage_attacks(self):
        self.make("beastkin", {"sense": "scent", "locomotion": "climbing"})
        bonus = c.derived(self.db, c.load(self.db, "beastkin"))["effective"]["STR"]
        self.assertEqual(self.attack("beastkin", "none", (19, 6))["damage"], 6 + bonus)        # a d6, not a d4
        with self.assertRaises(AssertionError):
            self.attack("none", "beastkin", (19, 6))
        db, SWORD = self.db, dict(id="fixture.weapon", version=1)
        skilled = mock.patch.dict(encounter.WEAPON_SKILLS, {None: "Bladed Weapons"})             # the fixture has no profile
        skilled.start(); self.addCleanup(skilled.stop)
        for who, faces in (("plain", (20, 1, 1, 1)), ("none", (20, 1, 1))):                     # one extra die on the critical
            actor = c.load(db, who)
            actor["gear"] = [dict(entry=SWORD, count=1, location="right")]
            actor["carried_g"] = equipment.mass(db, actor)
            encounter.save(db, who, actor)
            before = Faces(faces)
            rev = k.state(db)["revision"]
            k.transact(db, dict(id=f"crit-{who}", expected_revision=rev, actions=[dict(op="attack", actor=who, target="beastkin",
                       weapon=SWORD, attribute="STR", skill="Bladed Weapons", modifier=0, advantage=False, disadvantage=False,
                       harm=HARM, reason="Synthetic", public=True)]), before, dm=True)
            self.assertEqual(list(before.faces), [])

    def test_orc_relentless_endurance_once_for_each_eight_hour_rest(self):
        orc = c.load(self.db, "plain")
        full = orc["resources"]["hp"]
        _, orc = self.hurt("plain", "slashing", full + 5)
        self.assertEqual((orc["resources"]["hp"], orc.get("life", "alive")), (1, "alive"))
        encounter.save(self.db, "plain", orc)
        portable.validate(self.db)
        self.assertEqual(views.view(self.db, dict(view="sheet", viewer="plain", args={}))["data"]["ancestry"]["once_per_rest"],
                         {"relentless": "spent"})
        self.tx([dict(op="rest", actor="plain", seconds=28800, safe=True, injury_recovery_limit=99)], dm=True)
        rested = c.load(self.db, "plain")
        self.assertTrue(ancestry.use_ready(self.db, "plain", rested))
        rested["resources"]["hp"] = 3
        ancestry.spend_use(self.db, "plain", rested)
        encounter.damage(self.db, "plain", rested, 9, "slashing", dict(HARM), encounter.Rolls(Faces([10] * 4)))
        self.assertEqual((rested["resources"]["hp"], rested["life"]), (0, "dying"))              # spent: it falls
        encounter.save(self.db, "plain", rested)
        for who, value in (("none", 0), ("plain", 99)):
            with self.assertRaisesRegex(ValueError, "invalid ancestry use record"):
                c.validate_actor(self.db, who, dict(c.load(self.db, who), ancestry_used=value))

    def test_breath_weapon_scales_halves_on_a_save_and_returns_after_rest(self):
        self.make("draconic", {"thermal": "cold"})
        def breathe(who="draconic", target="none", dm=True, faces=(1, 6, 6, 20), separation=3):
            return self.tx([dict(op="breath_weapon", actor=who, public=True, area=dict(point="The doorway", distance_m=3, exposed=[
                dict(target=target, basis="In front", separation_m=separation, harm=HARM)]))], dm=dm, faces=faces)["outcomes"][0]
        self.refused("DM adjudication required", breathe, dm=False)
        self.refused("not held", breathe, who="plain")
        self.refused("cannot include its source", breathe, target="draconic")
        self.refused("invalid|out of range|integer", breathe, separation=6)
        self.assertEqual(breathe()["targets"]["none"], dict(resisted=False, damage=12))
        self.refused("already used", breathe)
        self.tx([dict(op="rest", actor="draconic", seconds=28800, safe=True, injury_recovery_limit=99)], dm=True)
        self.assertEqual(breathe(target="plain", faces=(20, 6, 6))["targets"]["plain"], dict(resisted=True, damage=6))
        portable.validate(self.db)


for name in [n for n in vars(Traits) if n.startswith("test_")]:
    setattr(Bonuses, name, None)


if __name__ == "__main__":
    unittest.main()
