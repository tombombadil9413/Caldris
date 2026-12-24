"""Round two A3 anti-magic (R-M8-05/06) on the real v0.2 rows: pinned basis, Dispel, Greater Dispel, Counterspell."""
import json
import unittest

import test_m8_spells as ts
from test_m3 import DART, Faces, HARM
from engine import catalogue_map as cm, characters as c, kernel as k

TRAIL = ts.TRAIL
BARKSKIN = {"id": "verdance.barkskin", "version": 1}
DISPEL = {"id": "arcane.dispel", "version": 1}
GREATER = {"id": "arcane.greater_dispel", "version": 1}
COUNTER = {"id": "arcane.counterspell", "version": 1}
DETECT = {"id": "arcane.detect_magic", "version": 1}
STATS = dict.fromkeys(("STR", "AGI", "VIT", "CHA"), 0) | {"INT": 3, "SPI": 2}


def req(spell):
    return cm.SPELLS[spell["id"]]["program"]["requirements"] if spell["id"] in cm.SPELLS else None


class AntiMagic(ts.M3):
    learn = ts.Protection.learn
    master = ts.Protection.master

    def dm(self, action, faces=()):
        rev = k.state(self.db)["revision"]
        return k.transact(self.db, dict(id=f"dm-{rev}", expected_revision=rev, actions=[action]), Faces(faces), dm=True)["outcomes"][0]

    def mage(self, who, spells, affinities=("Arcane",)):
        self.learn(who, spells, level=4, stats=dict(STATS), affinities=list(affinities))

    def mp(self, who):
        return c.load(self.db, who)["resources"]["mp"]

    def dice(self):
        return self.db.execute("SELECT count(*) FROM dice").fetchone()[0]

    def bark(self, target="ally"):
        out = self.op(dict(op="cast", actor="druid", target=target, spell=BARKSKIN, distance_m=0, vitality=False,
                           requirements=req(BARKSKIN), public=True))
        return out["effect_id"]

    def dispel(self, who, effect, faces, spell=DISPEL, dm=False, **kw):
        a = dict(dict(op="cast", actor=who, effect_id=effect, spell=spell, distance_m=5, requirements=req(spell),
                      vitality=False, public=True, observed="attested"), **kw)
        return (self.dm if dm or a["observed"] == "attested" else self.op)(a, faces)

    def setup_dispel(self):
        self.mage("druid", [BARKSKIN], ("Verdance",))
        self.make("ally")
        self.mage("arc", [DISPEL])
        return self.bark()

    def test_new_persistent_magic_pins_its_original_opposition_terms(self):
        effect = self.setup_dispel()
        basis = dict(self.db.execute("SELECT * FROM effect_basis WHERE effect=?", (effect,)).fetchone())
        view = c.derived(self.db, c.load(self.db, "druid"))["effective"]
        self.assertEqual((basis["tier"], basis["attribute"], basis["affinity"], basis["modifier"], json.loads(basis["currents"])),
                         (2, view["INT"], 2, 0, ["Verdance"]))
        self.dm(dict(op="award_xp", actor="druid", amount=2000, source="druid-xp", reason="Synthetic"))
        self.op(dict(op="raise_attribute", actor="druid", attribute="INT", points=1))   # later advancement
        self.assertEqual(dict(self.db.execute("SELECT * FROM effect_basis WHERE effect=?", (effect,)).fetchone()), basis)

    def test_dispel_contest_removes_on_a_win_and_ties_favor_the_magic(self):
        effect = self.setup_dispel()
        basis = self.db.execute("SELECT * FROM effect_basis WHERE effect=?", (effect,)).fetchone()
        mp = self.mp("arc")
        out = self.dispel("arc", effect, [10, 10])                       # equal faces and equal terms: a tie
        defense = basis["attribute"] + basis["proficiency"] + basis["affinity"]
        self.assertEqual((out["opposition"]["challenger"], out["opposition"]["opposing"]), (10 + defense, 10 + defense))
        self.assertFalse(out["applied"])                                  # ties favor the existing magic
        self.assertIsNotNone(self.db.execute("SELECT 1 FROM effect WHERE id=?", (effect,)).fetchone())
        self.assertLess(self.mp("arc"), mp)                              # a failed valid attempt consumes its cost
        second = self.bark()
        win = self.dispel("arc", second, [11, 10])
        self.assertTrue(win["applied"])
        self.assertIsNone(self.db.execute("SELECT 1 FROM effect WHERE id=?", (second,)).fetchone())
        self.assertIsNone(self.db.execute("SELECT 1 FROM effect_basis WHERE effect=?", (second,)).fetchone())

    def test_one_attempt_per_dispeller_until_the_dm_records_changed_circumstances(self):
        effect = self.setup_dispel()
        self.dispel("arc", effect, [1, 20])
        with self.assertRaisesRegex(ValueError, "already attempted"):
            self.dispel("arc", effect, [20, 1])
        with self.assertRaisesRegex(ValueError, "DM adjudication required"):
            self.op(dict(op="cast", actor="arc", effect_id=effect, spell=DISPEL, distance_m=5, requirements=req(DISPEL),
                         vitality=False, public=True, observed="attested", circumstance=1), [20, 1])
        with self.assertRaisesRegex(ValueError, "already attempted"):
            self.dispel("arc", effect, [20, 1], circumstance=2)          # no skipping ahead
        self.assertTrue(self.dispel("arc", effect, [20, 1], circumstance=1)["applied"])
        rows = self.db.execute("SELECT circumstance,outcome FROM dispel_attempt WHERE dispeller='arc' ORDER BY circumstance").fetchall()
        self.assertEqual([tuple(r) for r in rows], [(0, "resisted"), (1, "removed")])

    def test_reach_observation_and_unpinned_magic_fail_before_payment_or_dice(self):
        effect = self.setup_dispel()
        mp, rolled = self.mp("arc"), self.dice()
        with self.assertRaisesRegex(ValueError, "DM adjudication required"):
            self.op(dict(op="cast", actor="arc", effect_id=effect, spell=DISPEL, distance_m=5, requirements=req(DISPEL),
                         vitality=False, public=True, observed="attested"), [20, 1])
        with self.assertRaisesRegex(ValueError, "no native sensory result"):
            self.op(dict(op="cast", actor="arc", effect_id=effect, spell=DISPEL, distance_m=5, requirements=req(DISPEL),
                         vitality=False, public=True, observed="sense"), [20, 1])
        with self.assertRaisesRegex(ValueError, "out of range"):
            self.dispel("arc", effect, [20, 1], distance_m=16)
        self.db.execute("UPDATE effect_basis SET tier=4 WHERE effect=?", (effect,))
        with self.assertRaisesRegex(ValueError, "beyond this dispel's reach"):
            self.dispel("arc", effect, [20, 1])
        self.db.execute("DELETE FROM effect_basis WHERE effect=?", (effect,))   # as for a legacy effect
        with self.assertRaisesRegex(ValueError, "no pinned opposition basis"):
            self.dispel("arc", effect, [20, 1])
        self.assertEqual((self.mp("arc"), self.dice()), (mp, rolled))
        with self.assertRaisesRegex(ValueError, "anti-magic targets"):
            self.op(dict(op="cast", actor="arc", target="ally", spell=DISPEL, distance_m=5, requirements=req(DISPEL),
                         vitality=False, public=True))

    def test_an_active_magical_sense_observes_within_its_range(self):
        effect = self.setup_dispel()
        self.op(dict(op="study_spell", actor="arc", spell=DETECT, method="master", source="Synthetic", seconds=10 ** 7, public=True), [20])
        effect = self.bark()
        self.op(dict(op="cast", actor="arc", target="arc", spell=DETECT, distance_m=0, vitality=False, requirements=req(DETECT), public=True))
        reach = self.db.execute("SELECT power FROM effect WHERE target='arc' AND channel='sense:active_magic'").fetchone()[0]
        a = dict(op="cast", actor="arc", effect_id=effect, spell=DISPEL, requirements=req(DISPEL), vitality=False, public=True, observed="sense")
        with self.assertRaisesRegex(ValueError, "no native sensory result"):
            self.op(dict(a, distance_m=reach + 1), [20, 1])
        self.assertTrue(self.op(dict(a, distance_m=reach), [20, 1])["applied"])

    def counter(self, **kw):
        return dict(dict(caster="arc", spell=COUNTER, distance_m=10, requirements=req(COUNTER), vitality=False, observed="manifest"), **kw)

    def bolt(self, faces, **kw):
        return self.op(dict(op="cast", actor="caster", target="foe", spell=DART, distance_m=5, requirements=req(DART) or
                            c.record(self.db, DART, {"spell"})["program"]["requirements"], vitality=False, public=True,
                            harm=HARM, **kw), list(faces) + TRAIL)

    def setup_counter(self):
        self.mage("caster", [DART])
        self.mage("arc", [COUNTER])
        self.make("foe")

    def test_a_won_counterspell_leaves_the_cast_without_effect_or_rolls_and_both_spend(self):
        self.setup_counter()
        mp_c, mp_a, hp = self.mp("caster"), self.mp("arc"), c.load(self.db, "foe")["resources"]["hp"]
        out = self.bolt([20, 1], counter=self.counter())
        self.assertEqual((out["applied"], out["countered"]["succeeded"]), (False, True))
        self.assertLess(self.mp("caster"), mp_c)
        self.assertLess(self.mp("arc"), mp_a)
        self.assertEqual(c.load(self.db, "foe")["resources"]["hp"], hp)
        whys = [r["why"] for r in json.loads(self.db.execute("SELECT result FROM dice ORDER BY rowid DESC LIMIT 1").fetchone()[0])]
        self.assertEqual(whys, ["Counterspell (challenger)", "Counterspell (opposing magic)"])   # no attack or damage roll

    def test_a_lost_counterspell_lets_the_cast_resolve_normally(self):
        self.setup_counter()
        mp_a = self.mp("arc")
        out = self.bolt([1, 20, 15, 3], counter=self.counter())   # counter lost; attack 15 hits; damage 3
        self.assertNotIn("countered", out)
        self.assertTrue(out["applied"])
        self.assertLess(self.mp("arc"), mp_a)                     # the counterspeller spends either way

    def test_counter_declarations_are_validated_before_any_rng(self):
        self.setup_counter()
        rolled, mp = self.dice(), (self.mp("caster"), self.mp("arc"))
        with self.assertRaisesRegex(ValueError, "out of range"):
            self.bolt([20, 1], counter=self.counter(distance_m=21))
        with self.assertRaisesRegex(ValueError, "cannot counter their own"):
            self.bolt([20, 1], counter=self.counter(caster="caster"))
        with self.assertRaisesRegex(ValueError, "DM adjudication required"):
            self.bolt([20, 1], counter=self.counter(observed="attested"))
        with self.assertRaisesRegex(ValueError, "declare how the magic is observed"):
            self.bolt([20, 1], counter=self.counter(observed="sense"))
        self.assertEqual((self.dice(), (self.mp("caster"), self.mp("arc"))), (rolled, mp))

    def test_greater_dispel_reaches_tier_five(self):
        self.assertEqual(cm.SPELLS["arcane.greater_dispel"]["program"]["antimagic"]["max_tier"], 5)
        self.assertEqual(cm.SPELLS["arcane.dispel"]["program"]["antimagic"]["max_tier"], 3)
        self.assertEqual(cm.SPELLS["arcane.dispel"]["program"]["stages"]["mastered"]["antimagic"]["modifier"], 1)
        self.assertEqual(cm.SPELLS["arcane.greater_dispel"]["program"]["stages"]["mastered"]["antimagic"]["modifier"], 2)
        self.assertEqual(cm.SPELLS["arcane.counterspell"]["program"]["stages"]["mastered"]["antimagic"]["modifier"], 1)


class Layout(ts.M3):
    """Schema 11: an M8.3 (schema 10) archive written by the round-one runtime 271e3b7 upgrades exactly; its live
    ward keeps working but gains no reconstructed basis, so it cannot be dispelled; new magic is pinned."""

    learn, mage, dispel, dm = ts.Protection.learn, AntiMagic.mage, AntiMagic.dispel, AntiMagic.dm

    def test_m83_archive_upgrades_and_legacy_magic_fails_closed(self):
        from pathlib import Path
        from engine import portable
        root = Path(__file__).resolve().parent / "fixtures"
        receipt = json.loads((root / "m83-ward.receipt.json").read_text())
        self.assertEqual((receipt["build"], receipt["sha256"]), ("6.0-master-M8.3", "04a4e98791cd301e4670cc069baecc461ac67664b38fff8aafb74cd421ebdcff"))
        out = portable.verified_restore(root / "m83-ward.zip", self.tmp_dir() / "up", receipt)
        self.assertEqual((out["build"], out["schema"]), ("6.0-master-M8.3", 10))       # the archive as authored
        db = k.connect(self.tmp_dir() / "up/state.sqlite")
        self.addCleanup(db.close)
        self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 11)
        ward = db.execute("SELECT id FROM effect WHERE spell='verdance.barkskin'").fetchone()[0]
        self.assertEqual(db.execute("SELECT count(*) FROM effect_basis").fetchone()[0], 0)   # nothing reconstructed
        portable.validate(db)
        receipt2 = portable.export(db, self.tmp_dir() / "next.zip")
        self.assertEqual(receipt2["build"], "6.0-master-M8.5")
        self.db = db
        with self.assertRaisesRegex(ValueError, "no pinned opposition basis"):
            self.mage("arc", [DISPEL])
            self.dispel("arc", ward, [20, 1])

    def tmp_dir(self):
        from pathlib import Path
        return Path(self.tmp.name)


if __name__ == "__main__":
    unittest.main()
