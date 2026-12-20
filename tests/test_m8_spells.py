"""M8B spell mappings: registry pins and entry-specific behaviour on the real v0.2 rows."""
import copy
import json
import unittest

import test_m3
from test_m3 import HARM, Faces, fixture_records
from engine import author, catalogue_map as cm, characters as c, kernel as k, spells


class M3(unittest.TestCase):
    """The M3 fixture and helpers without re-running M3's own tests."""
    setUp = test_m3.M3.setUp
    op = test_m3.M3.op
    make = test_m3.M3.make

TRAIL = [20] * 4  # Injury-resistance checks that a large hit may trigger; unconsumed faces are harmless.


class Registry(M3):
    def test_every_mapping_pins_its_staged_row_and_validates(self):
        for ident, m in cm.SPELLS.items():
            row = json.loads(self.db.execute("SELECT body FROM content WHERE id=? AND version=1", (ident,)).fetchone()[0])
            data = row["data"]
            self.assertNotIn("program", data, ident)  # Content rows stay untouched; the program lives in the registry.
            self.assertEqual(cm.row_digest(data["authored"]), m["digest"], ident)
            spells.validate_program(m["program"], data["tier"], data["concentration"])
            self.assertIs(cm.spell_program({"id": ident, "version": 1}, data), m["program"])
            self.assertTrue(m["family"] and m["rules"] and m["covers"], ident)

    def test_revised_source_row_stops_executing(self):
        data = json.loads(self.db.execute("SELECT body FROM content WHERE id='flame.fire_lash'").fetchone()[0])["data"]
        changed = copy.deepcopy(data)
        changed["authored"]["effect"] = "Deal 3d6+SPI fire damage."
        with self.assertRaisesRegex(ValueError, "mapping review"):
            cm.spell_program({"id": "flame.fire_lash", "version": 1}, changed)
        self.assertIsNone(cm.spell_program({"id": "flame.fire_lash", "version": 2}, data))


def spell_mp(db, spell):
    return c.record(db, spell, {"spell"})["mp"]


class SingleTargetDamage(M3):
    """S1: each entry's base, refined and mastered program against the authored row."""

    def caster(self, spell, who, **kw):
        origin = copy.deepcopy(next(r for r in fixture_records() if r["kind"] == "origin"))
        origin["version"] = 2
        origin["data"]["spells"] = [spell]
        author.author_import(self.db, [origin])
        self.make(who, spells=[spell], origin={"id": origin["id"], "version": 2}, **kw)

    def master(self, who, spell, awards):
        for _ in range(awards):
            n = self.db.execute("SELECT count(*) FROM character_award").fetchone()[0]
            self.op(dict(op="award_mastery", actor=who, spell=spell, difficulty="exceptional",
                         source=f"{who}-{n}", reason="Distinct example", public=False))

    def hit(self, spell, who, distance, faces, requirements=None, harm=HARM, target="target"):
        if c.load(self.db, who)["resources"]["mp"] < spell_mp(self.db, spell):
            self.op(dict(op="rest", actor=who, seconds=28800, safe=True))  # Real recovery, not a resource write.
        req = requirements or cm.SPELLS[spell["id"]]["program"]["requirements"]
        return self.op(dict(op="cast", actor=who, target=target, spell=spell, distance_m=distance,
                            requirements=req, vitality=False, public=True, harm=harm), list(faces) + TRAIL)

    def staged(self, spell, who, base_range, refined_range, faces_learned, faces_mastered, mp, **kw):
        self.make("target")
        self.caster(spell, who, **kw)
        before = c.load(self.db, who)["resources"]["mp"]
        out = self.hit(spell, who, base_range, faces_learned)
        self.assertTrue(out["applied"])
        self.assertEqual(out["payment"]["mp"], mp)
        self.assertEqual(c.load(self.db, who)["resources"]["mp"], before - mp)
        with self.assertRaisesRegex(ValueError, "out of range"):
            self.hit(spell, who, base_range + 1, faces_learned)
        self.master(who, spell, 2)
        self.assertEqual(c.mastery_stage(c.load(self.db, who), spell), "Refined")
        self.assertTrue(self.hit(spell, who, refined_range, faces_learned)["applied"])
        self.master(who, spell, 4)
        self.assertEqual(c.mastery_stage(c.load(self.db, who), spell), "Mastered")
        return out, self.hit(spell, who, refined_range, faces_mastered)

    def test_force_lance(self):
        spell = {"id": "arcane.force_lance", "version": 1}
        learned, mastered = self.staged(spell, "fl", 35, 50, [19, 6, 6], [19, 1, 1, 1], mp=3)  # Arcane affinity: 4-1.
        self.assertEqual(learned["damage"], 12)          # 2d6 + SPI 0
        self.assertEqual(mastered["damage"], 3)          # 3d6: a third die is rolled
        self.make("dummy")
        miss = self.hit(spell, "fl", 10, [2], target="dummy")
        self.assertFalse(miss["applied"])
        self.assertEqual(miss["payment"]["mp"], 3)       # Mana is spent on a miss (VII.3).

    def test_radiant_lance(self):
        spell = {"id": "radiance.radiant_lance", "version": 1}
        learned, mastered = self.staged(spell, "rl", 30, 50, [19, 1, 1, 1], [19, 8, 8, 8], mp=7,
                                        level=2, stats=dict.fromkeys(("STR", "AGI", "VIT", "CHA", "SPI"), 0) | {"INT": 3})
        self.assertEqual(learned["damage"], 3)
        self.assertGreater(mastered["damage"], 0)         # Faces of 8 are accepted only by d8 dice.
        with self.assertRaises(AssertionError):           # A d6 would reject the face 8.
            Faces([8]).randint(1, 6)

    def test_fire_lash_requirements_change_at_mastery(self):
        spell = {"id": "flame.fire_lash", "version": 1}
        base = cm.SPELLS["flame.fire_lash"]["program"]["requirements"]
        bent = cm.SPELLS["flame.fire_lash"]["program"]["stages"]["mastered"]["requirements"]
        with self.assertRaisesRegex(ValueError, "unconfirmed"):
            self.make("target")
            self.caster(spell, "fx")
            self.hit(spell, "fx", 5, [19, 1, 1], requirements=[r for r in base if r != "line of effect"])
        self.master("fx", spell, 6)
        with self.assertRaisesRegex(ValueError, "unconfirmed"):
            self.hit(spell, "fx", 5, [19, 1, 1], requirements=base)
        self.assertEqual(self.hit(spell, "fx", 15, [19, 3, 4], requirements=bent)["damage"], 7)

    def test_stone_fist_mastered_penetration(self):
        spell = {"id": "stone.stone_fist", "version": 1}
        armored = dict(HARM, dr=1)
        self.make("target")
        self.caster(spell, "sf")
        self.assertEqual(self.hit(spell, "sf", 15, [19, 2, 2], harm=armored)["damage"], 3)   # DR 1 applies
        self.master("sf", spell, 6)
        self.assertEqual(self.hit(spell, "sf", 25, [19, 2, 2], harm=armored)["damage"], 4)   # penetration 1 offsets it
        self.assertEqual(self.hit(spell, "sf", 25, [19, 2, 2], harm=dict(HARM, dr=1, penetration=1))["damage"], 4)


if __name__ == "__main__":
    unittest.main()
