"""Round two A2: persistent area zones on the real v0.2 rows (engine/zones.py)."""
import unittest

import test_m8_spells as ts
from test_m3 import Faces
from engine import catalogue_map as cm, characters as c, kernel as k

STATS = dict.fromkeys(("STR", "AGI", "VIT", "CHA"), 0) | {"INT": 3, "SPI": 2}
VORTEX = {"id": "hybrid.fire_vortex", "version": 1}
FIRESTORM = {"id": "flame.firestorm", "version": 1}
SOLAR = {"id": "flame.solar_furnace", "version": 1}


class Zones(ts.M3):
    learn = ts.Protection.learn

    def caster(self, spell, raise_int=0):
        self.learn("ev", [], level=4, stats=dict(STATS), affinities=["Flame", "Storm"])
        if raise_int:
            self.op(dict(op="award_xp", actor="ev", amount=6000 if raise_int <= 2 else 60000, source="ev-xp", reason="Synthetic advancement"))
            for _ in range(raise_int):
                self.op(dict(op="raise_attribute", actor="ev", attribute="INT", points=1))
        self.op(dict(op="study_spell", actor="ev", spell=spell, method="master", source="Synthetic", seconds=10 ** 7, public=True), [20])
        self.op(dict(op="rest", actor="ev", seconds=28800, safe=True))
        for who in ("a", "b"):
            self.make(who)

    def at(self, who):
        return dict(target=who, basis="Declared inside the zone", harm=ts.HARM, cover="none")

    def cast(self, spell, exposed, faces):
        return self.op(dict(op="cast", actor="ev", spell=spell, distance_m=20, vitality=False, public=True, shape="radius",
                            requirements=cm.SPELLS[spell["id"]]["program"]["requirements"], exposed=exposed), list(faces) + ts.TRAIL)

    def expose(self, zone, exposed, faces, dm=True):
        rev = k.state(self.db)["revision"]
        return k.transact(self.db, dict(id=f"z-{rev}", expected_revision=rev, actions=[
            dict(op="zone_exposure", zone=zone, exposed=exposed, public=True)]), Faces(list(faces) + ts.TRAIL), dm=dm)["outcomes"][0]

    def battle(self):
        self.op(dict(op="start_battle", actors=["ev", "a", "b"], tie_order=["ev", "a", "b"], public=True), [20, 10, 1])

    def next_round(self):
        for _ in range(3):
            active = self.db.execute("SELECT actor FROM combatant c JOIN battle b ON c.position=b.turn").fetchone()[0]
            self.op(dict(op="end_turn", actor=active, public=True))

    def hp(self, who):
        return c.load(self.db, who)["resources"]["hp"]

    def test_vortex_spi_once_per_cast_and_one_exposure_per_target_per_round(self):
        self.caster(VORTEX)
        self.battle()
        out = self.cast(VORTEX, [self.at("a"), self.at("b")], [19, 1, 1, 19, 1, 1])
        zone = out["zone"]
        self.assertEqual((out["targets"]["a"]["damage"], out["targets"]["b"]["damage"]), (4, 2))   # SPI 2 on the cast's first hit only
        self.assertEqual(self.db.execute("SELECT concentration, channel FROM effect WHERE id=?", (zone,)).fetchone()[:], (1, "zone:fire"))
        with self.assertRaisesRegex(ValueError, "already exposed to the zone this round"):
            self.expose(zone, [self.at("a")], [19, 1, 1])
        with self.assertRaisesRegex(ValueError, "DM adjudication required"):
            self.expose(zone, [self.at("a")], [19, 1, 1], dm=False)
        self.next_round()
        before = self.hp("b")
        later = self.expose(zone, [self.at("b")], [19, 1, 1])
        self.assertEqual((later["targets"]["b"]["damage"], before - self.hp("b")), (2, 2))   # no repeated SPI

    def test_firestorm_spi_on_each_targets_first_hit_and_misses_spend_the_round(self):
        self.caster(FIRESTORM, raise_int=2)
        self.battle()
        out = self.cast(FIRESTORM, [self.at("a"), self.at("b")], [19, 1, 1, 1, 1])
        zone = out["zone"]
        self.assertEqual((out["targets"]["a"]["damage"], out["targets"]["b"]["hit"]), (5, False))
        self.next_round()
        later = self.expose(zone, [self.at("a"), self.at("b")], [19, 1, 1, 1, 19, 1, 1, 1])
        self.assertEqual((later["targets"]["a"]["damage"], later["targets"]["b"]["damage"]), (3, 5))   # b's first hit: +SPI
        self.assertEqual(self.db.execute("SELECT count(*) FROM zone_hit WHERE zone=?", (zone,)).fetchone()[0], 4)

    def test_zone_is_bounded_place_local_battle_only_and_ends_with_concentration(self):
        self.caster(VORTEX)
        out = self.cast(VORTEX, [], [])
        zone = out["zone"]
        with self.assertRaisesRegex(ValueError, "need a managed battle round"):
            self.expose(zone, [self.at("a")], [19, 1, 1])
        self.battle()
        self.db.execute("UPDATE actor SET document=json_set(document,'$.place',json(?)) WHERE id='b'", ('{"id":"elsewhere","version":1}',))
        with self.assertRaisesRegex(ValueError, "not at the zone's place"):
            self.expose(zone, [self.at("b")], [19, 1, 1])
        from engine.encounter import stop_effect
        stop_effect(self.db, zone)
        self.assertFalse(self.db.execute("SELECT 1 FROM zone WHERE effect=?", (zone,)).fetchone())
        with self.assertRaisesRegex(ValueError, "no such active zone"):
            self.expose(zone, [self.at("a")], [19, 1, 1])

    def test_every_zone_row_opens_its_pinned_zone_with_its_authored_terms(self):
        expect = {"hybrid.fire_vortex": (4, "fire", "cast"), "hybrid.sandstorm": (5, "bludgeoning", "cast"),
                  "hybrid.northern_gale": (8, "cold", "cast"), "flame.firestorm": (10, "fire", "target"),
                  "flame.solar_furnace": (4, "fire", "target")}
        self.caster(VORTEX, raise_int=4)
        for ident, (size, channel, rule) in expect.items():
            with self.subTest(spell=ident):
                spell = {"id": ident, "version": 1}
                if spell not in c.load(self.db, "ev")["spells"]:
                    self.op(dict(op="study_spell", actor="ev", spell=spell, method="master", source="Synthetic", seconds=10 ** 7, public=True), [20])
                self.op(dict(op="rest", actor="ev", seconds=28800, safe=True))
                out = self.cast(spell, [], [])
                row = self.db.execute("SELECT size_m, terms FROM zone WHERE effect=?", (out["zone"],)).fetchone()
                terms = __import__("json").loads(row["terms"])
                self.assertEqual((row["size_m"], terms["channel"], terms["spi_rule"], out["zone_seconds"]), (size, channel, rule, 60))
                from engine.encounter import stop_effect
                stop_effect(self.db, out["zone"])

    def test_solar_furnace_pins_first_and_later_dice(self):
        p = cm.SPELLS["flame.solar_furnace"]["program"]
        self.assertEqual(((p["effect"]["count"], p["effect"]["sides"]), p["zone"]), ((5, 6), {"spi": "target", "seconds": 60, "later": {"count": 3, "sides": 6}}))
        from engine.zones import dice_for
        self.caster(VORTEX)
        out = self.cast(VORTEX, [], [])
        terms = dict(first=[5, 6], later=[3, 6], spi=4, spi_rule="target")
        self.assertEqual(dice_for(self.db, out["zone"], "a", terms), (5, 6, 4))
        self.db.execute("INSERT INTO zone_hit VALUES(?,?,?,1)", (out["zone"], "a", 0))
        self.assertEqual(dice_for(self.db, out["zone"], "a", terms), (3, 6, 0))


if __name__ == "__main__":
    unittest.main()
