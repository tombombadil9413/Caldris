"""Round two A1 rituals, A8 rest recovery and A9 reconstruction on the real v0.2 rows (disposable synthetic saves)."""
import json
import unittest

import test_m8_spells as ts
from test_m3 import Faces, HARM
from engine import catalogue_map as cm, characters as c, kernel as k

TRAIL = ts.TRAIL
RECOVERY = {"id": "verdance.accelerate_recovery", "version": 1}
RENEWAL = {"id": "verdance.tissue_renewal", "version": 1}
REGEN = {"id": "hybrid.accelerated_regeneration", "version": 1}
RESTORATION = {"id": "radiance.restoration", "version": 1}
SITE = ["prepared site", "appropriate materials"]
STATS = dict.fromkeys(("STR", "AGI", "VIT", "CHA"), 0) | {"INT": 3, "SPI": 2}


class Rituals(ts.M3):
    learn = ts.Protection.learn
    master = ts.Protection.master

    def dm(self, action, faces=()):
        rev = k.state(self.db)["revision"]
        return k.transact(self.db, dict(id=f"dm-{rev}", expected_revision=rev, actions=[action]), Faces(faces), dm=True)["outcomes"][0]

    def now(self):
        return k.state(self.db)["seconds"]

    def mp(self, who):
        return c.load(self.db, who)["resources"]["mp"]

    def hp(self, who):
        return c.load(self.db, who)["resources"]["hp"]

    def spec(self, spell, target, **kw):
        return dict(dict(target=target, spell=spell, distance_m=0, vitality=False,
                         requirements=cm.SPELLS[spell["id"]]["program"]["requirements"]), **kw)

    def begin(self, who, spell, target, attested=SITE, seconds=0, **kw):
        a = dict(op="ritual", actor=who, step="begin", cast=self.spec(spell, target, **kw), attested=attested, public=True)
        if seconds: a["seconds"] = seconds
        return self.dm(a)

    def go(self, who, seconds, faces=()):
        return self.op(dict(op="ritual", actor=who, step="continue", seconds=seconds, public=True), list(faces))

    def effects(self, who):
        return [tuple(r) for r in self.db.execute("SELECT spell,channel,power FROM effect WHERE target=? ORDER BY spell", (who,))]

    def druid(self, spell=RECOVERY, who="druid"):
        """A level 4 caster who studies the ritual (the starting spell budget cannot hold a tier III ritual)."""
        self.learn(who, [], level=4, stats=dict(STATS), affinities=["Verdance", "Radiance"])
        self.study(who, spell)

    def study(self, who, spell):
        self.op(dict(op="study_spell", actor=who, spell=spell, method="master", source="Synthetic", seconds=10 ** 7, public=True), [20])
        self.assertIn(spell, c.load(self.db, who)["spells"])

    def test_programs_pin_the_exact_authored_ritual_durations(self):
        expect = {"verdance.accelerate_recovery": (1800, 900), "verdance.tissue_renewal": (3600, 1800),
                  "hybrid.accelerated_regeneration": (3600, 1800), "radiance.restoration": (3600, 1800)}
        for ident, (base, refined) in expect.items():
            p = cm.SPELLS[ident]["program"]
            self.assertEqual((p["ritual"]["seconds"], p["stages"]["refined"]["ritual"]["seconds"]), (base, refined), ident)
            row = json.loads(self.db.execute("SELECT body FROM content WHERE id=?", (ident,)).fetchone()[0])["data"]["authored"]
            self.assertIn("ritual", row["casting_time"])
            self.assertEqual(p["targets"], "willing_living")
        self.assertEqual(cm.SPELLS["radiance.restoration"]["program"]["ritual"]["attested"], ["appropriate restorative focus"])

    def test_a_ritual_is_never_an_ordinary_cast_and_needs_dm_attestation(self):
        self.druid()
        self.make("ally")
        with self.assertRaisesRegex(ValueError, "only through its ritual activity"):
            self.op(dict(op="cast", actor="druid", **self.spec(RECOVERY, "ally"), public=True))
        with self.assertRaisesRegex(ValueError, "DM adjudication required"):
            self.op(dict(op="ritual", actor="druid", step="begin", cast=self.spec(RECOVERY, "ally"), attested=SITE, public=True))
        with self.assertRaisesRegex(ValueError, "attest the ritual"):
            self.begin("druid", RECOVERY, "ally", attested=["prepared site"])
        with self.assertRaisesRegex(ValueError, "out of range"):
            self.begin("druid", RECOVERY, "ally", distance_m=1)
        self.assertNotIn("ritual", c.load(self.db, "druid"))

    def test_reserves_at_commencement_spends_once_at_completion_after_the_exact_duration(self):
        self.druid()
        self.make("ally")
        self.op(dict(op="spend_resource", actor="druid", pool="mp", amount=1, reason="fixture"))
        start, mp = self.now(), self.mp("druid")
        out = self.begin("druid", RECOVERY, "ally")
        cost = out["reserved_mp"]
        self.assertEqual((out["ritual"], out["due_in"], self.mp("druid")), ("begun", 1800, mp))
        with self.assertRaisesRegex(ValueError, "ritual in progress"):
            self.op(dict(op="rest", actor="druid", seconds=60, safe=True))   # no overlapping activity
        with self.assertRaisesRegex(ValueError, "ritual in progress"):
            self.op(dict(op="cast", actor="druid", **self.spec(RECOVERY, "ally"), public=True))
        self.assertEqual(self.go("druid", 1000)["remaining"], 800)
        self.assertEqual(self.effects("ally"), [])
        done = self.go("druid", 5000)                                         # never overruns the due time
        self.assertEqual((done["ritual"], done["cast"]["applied"]), ("completed", True))
        self.assertEqual(self.now() - start, 1800)
        self.assertEqual(done["cast"]["payment"]["mp"], cost)
        self.assertEqual(self.effects("ally"), [("verdance.accelerate_recovery", "recovery:1d6", 2)])   # 1d6 + SPI 2
        self.assertNotIn("ritual", c.load(self.db, "druid"))
        with self.assertRaisesRegex(ValueError, "no ritual in progress"):
            self.go("druid", 60)

    def test_interruption_cancellation_and_battle_release_the_reservation_without_a_spell(self):
        self.druid()
        self.make("ally")
        mp = self.mp("druid")
        self.begin("druid", RECOVERY, "ally")
        self.go("druid", 600)
        self.op(dict(op="advance", seconds=60))                               # time spent outside the ritual
        out = self.go("druid", 1200)
        self.assertEqual((out["interrupted"], out["elapsed"], out["released_mp"] > 0), ("activity broken", 600, True))
        self.assertEqual((self.effects("ally"), self.mp("druid")), ([], mp))   # no spell, nothing spent
        self.begin("druid", RECOVERY, "ally")
        self.go("druid", 300)
        out = self.op(dict(op="ritual", actor="druid", step="cancel", reason="Synthetic", public=True))
        self.assertEqual((out["interrupted"], out["elapsed"]), ("cancelled", 300))
        self.begin("druid", RECOVERY, "ally")
        battle = self.op(dict(op="start_battle", actors=["druid", "ally"], public=True), [10, 5])
        self.assertEqual(battle["interrupted_rituals"]["druid"]["interrupted"], "battle")
        self.assertNotIn("ritual", c.load(self.db, "druid"))
        self.assertEqual((self.effects("ally"), self.mp("druid")), ([], mp))

    def test_completion_revalidates_and_an_illegal_completion_spends_nothing(self):
        self.druid(RENEWAL)
        self.make("ally")
        cost = self.begin("druid", RENEWAL, "ally")["reserved_mp"]
        # QA-P2-05: a voluntary spend cannot draw on the reservation; genuine loss is simulated on the document.
        with self.assertRaisesRegex(ValueError, "insufficient unreserved mana"):
            self.op(dict(op="spend_resource", actor="druid", pool="mp", amount=self.mp("druid"), reason="fixture"))
        from engine import encounter
        sheet = c.load(self.db, "druid"); sheet["resources"]["mp"] = 0; encounter.save(self.db, "druid", sheet)
        out = self.go("druid", 3600)
        regained = self.mp("druid")
        self.assertLess(regained, cost)                                       # one hour's regeneration cannot cover it
        self.assertEqual((out["ritual"], out["reason"]), ("failed", "insufficient authorized payment"))
        self.assertEqual(self.effects("ally"), [])                             # nothing spent, no spell
        self.assertNotIn("ritual", c.load(self.db, "druid"))

    def test_mastery_shortens_the_ritual_and_raises_the_die(self):
        self.druid()
        self.make("ally")
        self.master("druid", RECOVERY, 2)
        self.assertEqual(self.begin("druid", RECOVERY, "ally")["due_in"], 900)
        self.go("druid", 900)
        self.master("druid", RECOVERY, 4)
        self.begin("druid", RECOVERY, "ally")
        self.go("druid", 900)
        self.assertEqual(self.effects("ally"), [("verdance.accelerate_recovery", "recovery:1d8", 2)])   # recast replaces

    def rested(self, who, seconds, faces=(), **kw):
        return self.op(dict(op="rest", actor=who, seconds=seconds, safe=True, **kw), list(faces))

    def test_rest_benefit_resolves_once_at_block_completion_inside_the_ceiling(self):
        self.druid(RENEWAL)
        self.make("ally")
        self.begin("druid", RENEWAL, "ally")
        self.go("druid", 3600)
        self.op(dict(op="spend_resource", actor="ally", pool="hp", amount=15, reason="fixture"))
        hp, top = self.hp("ally"), c.derived(self.db, c.load(self.db, "ally"))["maxima"]["hp"]
        self.rested("ally", 14400, [6, 6])
        self.assertEqual(self.hp("ally"), hp)                                 # no gain before the block completes
        out = self.rested("ally", 14400, [3, 4])
        self.assertEqual(out["recovery_rolls"], [3 + 4 + 2])
        self.assertEqual(self.hp("ally"), min(top, hp + (top + 1) // 2 + 9))
        self.assertEqual(self.effects("ally"), [])                            # consumed once
        out = self.rested("ally", 28800, [6, 6])
        self.assertNotIn("recovery_rolls", out)

    def test_a_benefit_reserved_at_block_start_survives_its_expiry_mid_block(self):
        self.druid()
        self.make("ally")
        self.begin("druid", RECOVERY, "ally")
        self.go("druid", 1800)
        self.op(dict(op="advance", seconds=6 * 3600))                         # 2 h of the 8 h effect remain
        self.op(dict(op="spend_resource", actor="ally", pool="hp", amount=15, reason="fixture"))
        hp = self.hp("ally")
        self.rested("ally", 4 * 3600)
        self.assertEqual(self.effects("ally"), [])                            # the effect itself has expired
        out = self.rested("ally", 4 * 3600, [5])
        self.assertEqual(out["recovery_rolls"], [5 + 2])
        top = c.derived(self.db, c.load(self.db, "ally"))["maxima"]["hp"]
        self.assertEqual(self.hp("ally"), min(top, hp + (top + 1) // 2 + 7))

    def test_an_interrupted_rest_cancels_the_reservation_and_never_extends_the_effect(self):
        self.druid()
        self.make("ally")
        self.begin("druid", RECOVERY, "ally")
        self.go("druid", 1800)
        self.op(dict(op="advance", seconds=6 * 3600))
        self.rested("ally", 4 * 3600)                                         # reserved, then the effect expires
        self.op(dict(op="spend_resource", actor="ally", pool="sp", amount=1, reason="fixture"))   # breaks the rest
        out = self.rested("ally", 28800, [6])
        self.assertNotIn("recovery_rolls", out)
        self.assertNotIn("rest_reserved", c.load(self.db, "ally"))

    def test_injury_limited_recovery_caps_the_benefit(self):
        self.druid(RENEWAL)
        self.make("brute")
        self.make("ally")
        self.op(dict(op="trauma", actor="brute", target="ally", reason="Collapse", category="traumatic",
                     harm=dict(HARM, wound="structural", lethal=False), count=1, sides=4, flat=0, public=True), [1] + TRAIL)
        self.begin("druid", RENEWAL, "ally")
        self.go("druid", 3600)
        self.op(dict(op="spend_resource", actor="ally", pool="hp", amount=10, reason="fixture"))
        hp = self.hp("ally")
        out = self.rested("ally", 28800, [6, 6], injury_recovery_limit=3)
        self.assertEqual((out["recovery_rolls"], self.hp("ally")), ([14], hp + 3))

    def test_accelerated_regeneration_heals_now_and_at_the_next_rest(self):
        self.druid(REGEN)
        self.make("ally")
        self.op(dict(op="spend_resource", actor="ally", pool="hp", amount=15, reason="fixture"))
        hp = self.hp("ally")
        self.begin("druid", REGEN, "ally")
        out = self.go("druid", 3600, [2, 3])
        self.assertEqual(out["cast"]["healed"], 2 + 3 + 2)
        self.assertEqual(self.effects("ally"), [("hybrid.accelerated_regeneration", "recovery:1d6", 0)])   # no SPI
        self.assertEqual(self.hp("ally"), hp + 7)

    def test_restoration_repairs_one_attested_reconstructible_injury(self):
        self.learn("priest", [], level=4, stats=dict(STATS), affinities=["Radiance"])
        self.dm(dict(op="award_xp", actor="priest", amount=6000, source="priest-xp", reason="Synthetic"))
        for _ in range(2):
            self.op(dict(op="raise_attribute", actor="priest", attribute="INT", points=1))   # drafts cap attributes at 3
        self.study("priest", RESTORATION)
        self.make("brute")
        self.make("hurt")
        for wound in ("structural", "catastrophic"):
            self.op(dict(op="trauma", actor="brute", target="hurt", reason="Collapse", category="traumatic",
                         harm=dict(HARM, wound=wound, lethal=False), count=1, sides=4, flat=0, public=True), [1] + TRAIL)
        injuries = c.load(self.db, "hurt")["injuries"]
        broken = next(i["id"] for i in injuries if i["type"] == "structural")
        fatal = next(i["id"] for i in injuries if i["type"] == "catastrophic")
        focus = ["appropriate restorative focus"]
        with self.assertRaisesRegex(ValueError, "ineligible injury"):
            self.begin("priest", RESTORATION, "hurt", attested=focus, injury_id=fatal)          # no typed feasibility
        with self.assertRaisesRegex(ValueError, "ineligible injury"):
            self.begin("priest", RESTORATION, "hurt", attested=focus, injury_id="missing", reconstructible=True)
        with self.assertRaisesRegex(ValueError, "DM adjudication required"):
            self.op(dict(op="cast", actor="priest", **self.spec(RESTORATION, "hurt"), injury_id=fatal, reconstructible=True, public=True))
        self.op(dict(op="spend_resource", actor="hurt", pool="hp", amount=12, reason="fixture"))
        self.begin("priest", RESTORATION, "hurt", attested=focus, injury_id=fatal, reconstructible=True)
        hp = self.hp("hurt")
        out = self.go("priest", 3600, [1, 1, 1, 1, 1])
        self.assertEqual((out["cast"]["repaired"], out["cast"]["healed"]), (fatal, 5 + 2))
        self.assertEqual([i["id"] for i in c.load(self.db, "hurt")["injuries"]], [broken])
        self.assertEqual(self.hp("hurt"), hp + 7)

    def test_a_ritual_in_progress_survives_snapshot_and_restore(self):
        from engine import portable
        self.druid()
        self.make("ally")
        self.begin("druid", RECOVERY, "ally")
        self.go("druid", 600)
        portable.validate(self.db)
        saved = c.load(self.db, "druid")["ritual"]
        self.assertEqual((saved["due"] - saved["started"], saved["at"] - saved["started"]), (1800, 600))


if __name__ == "__main__":
    unittest.main()
