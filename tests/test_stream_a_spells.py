"""Stream A spell cohorts on the real v0.2 rows: each family end to end (cost, legal target, expiry, mastery)."""
import unittest

import test_m8_spells as ts
from engine import catalogue_map as cm, characters as c, kernel as k


def ref(ident):
    return {"id": ident, "version": 1}


MINORS = sorted(k for k in cm.SPELLS if k.startswith("minor."))


class MinorTechniques(ts.M3):
    """M0: free, harmless, no roll, no state; refused in battle until the immediate timing is ruled (Q-S-01)."""
    learn = ts.Protection.learn
    master = ts.Protection.master

    def minor(self, who, spell, target=None, distance=0, faces=()):
        return self.op(dict(op="cast", actor=who, target=target or who, spell=spell, distance_m=distance,
                            requirements=cm.SPELLS[spell["id"]]["program"]["requirements"], vitality=False, public=True),
                       list(faces))

    def test_all_forty_minor_techniques_are_free_cosmetic_and_stateless(self):
        named = ("minor.arcane.arcane_glimmer",
                 "minor.arcane.feather_lift",
                 "minor.arcane.force_tap",
                 "minor.arcane.static_align",
                 "minor.arcane.tiny_orbit",
                 "minor.flame.candlelight",
                 "minor.flame.cool_trinket",
                 "minor.flame.ember_color",
                 "minor.flame.warm_sip",
                 "minor.flame.wax_softener",
                 "minor.frost.cool_sip",
                 "minor.frost.dew_drop",
                 "minor.frost.frost_pattern",
                 "minor.frost.ice_bead",
                 "minor.frost.mist_puff",
                 "minor.radiance.clear_speck",
                 "minor.radiance.glow",
                 "minor.radiance.greeting_spark",
                 "minor.radiance.soothe",
                 "minor.radiance.sun_dot",
                 "minor.stone.clay_pinch",
                 "minor.stone.dust_sweep",
                 "minor.stone.mineral_glint",
                 "minor.stone.pebble_polish",
                 "minor.stone.sand_script",
                 "minor.storm.air_ribbon",
                 "minor.storm.dry_fingertips",
                 "minor.storm.gentle_breeze",
                 "minor.storm.paper_flutter",
                 "minor.storm.soft_chime",
                 "minor.umbra.dimwick",
                 "minor.umbra.dusk_tint",
                 "minor.umbra.paper_silhouette",
                 "minor.umbra.shadow_doodle",
                 "minor.umbra.soft_outline",
                 "minor.verdance.bud_opening",
                 "minor.verdance.freshen_leaf",
                 "minor.verdance.garden_scent",
                 "minor.verdance.leaf_curl",
                 "minor.verdance.seed_turn")
        self.assertEqual(named, tuple(MINORS))
        self.assertEqual(len(MINORS), 40)
        for ident in MINORS:
            p = cm.SPELLS[ident]["program"]
            self.assertEqual((p["effect"]["op"], p["effect"]["count"], p["effect"]["flat"], p["effect"]["spi"],
                              p["effect"]["seconds"], p["resolve"]), ("cosmetic", 0, 0, False, 0, "automatic"), ident)
        for n in range(0, 40, 2):
            who = f"mage{n}"
            self.learn(who, [ref(i) for i in MINORS[n:n + 2]])
            before = c.load(self.db, who)["resources"]
            for ident in MINORS[n:n + 2]:
                out = self.minor(who, ref(ident))   # no faces supplied: any roll would fail the call
                self.assertEqual((out["applied"], out["payment"]["mp"], out["payment"]["hp"]), (True, 0, 0), ident)
            after = c.load(self.db, who)["resources"]
            self.assertEqual((after["mp"], after["hp"]), (before["mp"], before["hp"]))
        self.assertEqual(self.db.execute("SELECT count(*) FROM effect").fetchone()[0], 0)

    def test_range_and_target_follow_the_row(self):
        self.make("friend")
        self.learn("mage", [ref("minor.flame.candlelight"), ref("minor.radiance.soothe"), ref("minor.radiance.glow")])
        with self.assertRaisesRegex(ValueError, "out of range"):
            self.minor("mage", ref("minor.flame.candlelight"), distance=1)
        self.assertTrue(self.minor("mage", ref("minor.radiance.glow"), distance=1)["applied"])
        with self.assertRaisesRegex(ValueError, "only its caster"):
            self.minor("mage", ref("minor.radiance.glow"), target="friend")
        self.assertTrue(self.minor("mage", ref("minor.radiance.soothe"), target="friend")["applied"])
        self.master("mage", ref("minor.flame.candlelight"), 2)
        self.assertEqual(c.mastery_stage(c.load(self.db, "mage"), ref("minor.flame.candlelight")), "Refined")
        self.assertTrue(self.minor("mage", ref("minor.flame.candlelight"), distance=1)["applied"])

    def test_refused_in_battle_before_any_change(self):
        self.make("other")
        self.learn("mage", [ref("minor.storm.soft_chime")])
        self.op(dict(op="start_battle", actors=["mage", "other"], tie_order=["mage", "other"], public=True), [20, 1])
        rev = self.db.execute("SELECT revision FROM world").fetchone()[0] if self.has_world() else None
        with self.assertRaisesRegex(ValueError, "minor technique timing in battle"):
            self.minor("mage", ref("minor.storm.soft_chime"))
        self.assertEqual(self.db.execute("SELECT acted FROM combatant WHERE actor='mage'").fetchone()[0], 0)
        if rev is not None:
            self.assertEqual(self.db.execute("SELECT revision FROM world").fetchone()[0], rev)

    def has_world(self):
        return bool(self.db.execute("SELECT 1 FROM sqlite_master WHERE name='world'").fetchone())



class WardsAndBurdens(ts.M3):
    """W1: persistent wards with an authored movement burden; a scoped check modifier; an area with a blocked rider."""
    learn = ts.Protection.learn
    master = ts.Protection.master
    adept = ts.AreaDamage.adept
    swing = ts.Protection.swing
    check = ts.CheckModifiers.check

    def put(self, who, spell, target=None, distance=0):
        if c.load(self.db, who)["resources"]["mp"] < c.record(self.db, spell, {"spell"})["mp"]:
            self.op(dict(op="rest", actor=who, seconds=28800, safe=True))
        return self.op(dict(op="cast", actor=who, target=target or who, spell=spell, distance_m=distance,
                            requirements=cm.SPELLS[spell["id"]]["program"]["requirements"], vitality=False, public=True))

    def power(self, who, channel):
        from engine.encounter import protection
        return protection(self.db, who, channel)

    def test_bulwark_ward_burden_lifecycle(self):
        bulwark = ref("stone.bulwark")
        self.adept("geo", bulwark)
        self.make("ally")
        with self.assertRaisesRegex(ValueError, "out of range"):
            self.put("geo", bulwark, "ally", 16)
        out = self.put("geo", bulwark, "ally", 15)
        self.assertEqual((out["applied"], out["burden_m"]), (True, 2))
        self.assertEqual((self.power("ally", "ward:physical"), self.power("ally", "burden")), (3, 2))
        self.put("geo", bulwark, "ally", 15)                       # the same shell does not stack
        self.assertEqual((self.power("ally", "ward:physical"), self.power("ally", "burden")), (3, 2))
        self.op(dict(op="advance", seconds=601))
        self.assertEqual((self.power("ally", "ward:physical"), self.power("ally", "burden")), (0, 0))
        self.assertEqual(self.db.execute("SELECT count(*) FROM effect WHERE target='ally'").fetchone()[0], 0)
        self.master("geo", bulwark, 6)
        out = self.put("geo", bulwark, "ally", 15)
        self.assertEqual(out["burden_m"], 1)
        due = self.db.execute("SELECT s.due FROM effect e JOIN scheduled s ON s.id=e.expiry WHERE e.id=?",
                              (out["effect_id"],)).fetchone()[0]
        self.assertEqual(due - k.state(self.db)["seconds"], 3600)   # refined duration carried into mastered
        from engine.encounter import stop_effect
        stop_effect(self.db, out["effect_id"])
        self.assertEqual(self.power("ally", "burden"), 0)          # the burden ends with its benefit

    def test_burden_validation_and_restore(self):
        from engine import portable, spells
        program = cm.SPELLS["stone.bulwark"]["program"]
        for bad in (dict(program, effect=dict(program["effect"], seconds=0)),
                    dict(program, burden={"meters": 0}),
                    {k: v for k, v in program.items() if k != "burden"}):
            with self.assertRaises(ValueError):
                spells.validate_program(bad, 3)
        bulwark = ref("stone.bulwark")
        self.adept("geo", bulwark)
        self.make("ally")
        self.put("geo", bulwark, "ally", 15)
        portable.export(self.db, self.root / "b.zip")
        portable.restore(self.root / "b.zip", self.root / "b")
        restored = k.connect(self.root / "b" / "state.sqlite")
        self.addCleanup(restored.close)
        from engine.encounter import protection
        self.assertEqual(protection(restored, "ally", "burden"), 2)

    def test_burden_reduces_battle_movement(self):
        bulwark = ref("stone.bulwark")
        self.adept("geo", bulwark)
        self.make("ally")
        self.make("free")
        self.put("geo", bulwark, "ally", 15)
        self.op(dict(op="start_battle", actors=["ally", "free", "geo"], tie_order=["ally", "free", "geo"], public=True), [20, 10, 1])
        limit = self.db.execute("SELECT movement_limit FROM combatant WHERE actor='ally'").fetchone()[0]
        with self.assertRaises(ValueError):
            self.op(dict(op="move", actor="ally", public=True, meters=limit - 1))
        self.assertEqual(self.op(dict(op="move", actor="ally", public=True, meters=limit - 2))["moved_m"], limit - 2)

    def test_fire_shield_fire_ward_self_only(self):
        shield = ref("flame.fire_shield")
        self.adept("pyro", shield)
        self.make("ally")
        with self.assertRaisesRegex(ValueError, "only its caster"):
            self.put("pyro", shield, "ally")
        out = self.put("pyro", shield)
        self.assertEqual((self.power("pyro", "ward:fire"), self.power("pyro", "ward:physical")), (3, 0))
        self.assertNotIn("burden_m", out)
        self.master("pyro", shield, 6)
        out = self.put("pyro", shield)
        due = self.db.execute("SELECT s.due FROM effect e JOIN scheduled s ON s.id=e.expiry WHERE e.id=?",
                              (out["effect_id"],)).fetchone()[0]
        self.assertEqual(due - k.state(self.db)["seconds"], 1800)
        self.assertEqual(self.power("pyro", "ward:fire"), 3)       # strongest identical ward, not a sum

    def test_natural_adaptation_scoped_bonus(self):
        adapt = ref("verdance.natural_adaptation")
        self.adept("dru", adapt)
        self.make("ally")
        with self.assertRaisesRegex(ValueError, "out of range"):
            self.put("dru", adapt, "ally", 1)
        fx = self.put("dru", adapt, "ally")["effect_id"]
        self.assertEqual(self.check("ally", "Survival", [fx], [10])["total"], 13)
        self.assertEqual(self.check("ally", "Endurance", [fx], [10], context="resistance", attribute="VIT")["total"], 13)
        self.master("dru", adapt, 2)
        self.assertTrue(self.put("dru", adapt, "ally", 5)["applied"])

    def test_thunderclap_area_damage(self):
        clap = ref("storm.thunderclap")
        self.adept("ev", clap)
        self.make("a")
        self.make("b")
        req = cm.SPELLS["storm.thunderclap"]["program"]["requirements"]
        at = lambda who: dict(target=who, basis="Declared inside the radius", harm=ts.HARM, cover="none")
        cast = lambda exposed, faces, distance=15: self.op(dict(
            op="cast", actor="ev", spell=clap, distance_m=distance, requirements=req, vitality=False, public=True,
            shape="radius", exposed=exposed), faces)
        with self.assertRaisesRegex(ValueError, "out of range"):
            cast([at("a")], [19], 16)
        out = cast([at("b"), at("a")], [1, 19, 6, 6] + ts.TRAIL)
        self.assertEqual((out["targets"]["a"]["damage"], out["targets"]["b"]["hit"]), (12, False))
        self.master("ev", clap, 6)
        self.op(dict(op="rest", actor="ev", seconds=28800, safe=True))
        out = cast([at("b")], [19, 1, 1, 1] + ts.TRAIL)
        self.assertEqual(out["targets"]["b"]["damage"], 3)


if __name__ == "__main__":
    unittest.main()
