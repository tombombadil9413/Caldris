"""M8 section 2: the native consumers of the five formerly blocked ancestry traits, and every ancestry check purpose
through the real check route. Each trait is compared with a character who lacks it."""
import unittest
from unittest import mock

import test_m8_ancestry_runtime as base
from engine import ancestry, characters as c, kernel as k, portable
from test_m3 import Faces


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
        action = dict(op="character_check", actor=who, attribute="AGI", skill="Acrobatics", modifier=0, dc=12,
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
                   "human": {"skill": "Lore"}, "mixed_heritage": dict(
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
        self.create("elf", self.doc("elf", {}))
        def seen(who, light, distance):
            return self.check(who, dict(lighting=dict(light=light, distance_m=distance, penalty=2)), sight="locate")
        self.assertEqual([seen("elf", "ordinary_dim", 30), seen("elf", "ordinary_dim", 31), seen("elf", "magical_darkness", 5),
                          seen("elf", "total_darkness", 5), seen("plain", "ordinary_dim", 5)], [10, 8, 8, 8, 8])
        self.refused("sight-reliant", self.check, "elf", dict(lighting=dict(light="ordinary_dim", distance_m=5, penalty=2)))

    def test_acclimation_needs_a_week_and_works_once_for_each_environment(self):
        self.create("human", self.doc("human", {"skill": "Lore"}))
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
                    "ancestry.draconic": [{"thermal": "warm"}, {"thermal": "cold"}], "ancestry.human": [{"skill": "Lore"}]}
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


if __name__ == "__main__":
    unittest.main()
