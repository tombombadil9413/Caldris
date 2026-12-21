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

    def test_in_battle_uses_no_action_and_creates_no_state(self):
        """Ruling A4: an immediate cosmetic minor technique in battle does not consume the ordinary action."""
        self.make("other")
        self.learn("mage", [ref("minor.storm.soft_chime")])
        self.op(dict(op="start_battle", actors=["mage", "other"], tie_order=["mage", "other"], public=True), [20, 1])
        for _ in range(2):
            out = self.minor("mage", ref("minor.storm.soft_chime"))
            self.assertEqual((out["applied"], out["payment"]["mp"]), (True, 0))
        self.assertEqual(self.db.execute("SELECT acted FROM combatant WHERE actor='mage'").fetchone()[0], 0)
        self.assertEqual(self.db.execute("SELECT count(*) FROM effect").fetchone()[0], 0)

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

    def retaliation_round(self):
        shield = ref("flame.fire_shield")
        self.adept("pyro", shield)
        self.make("foe")
        self.put("pyro", shield)
        self.op(dict(op="start_battle", actors=["foe", "pyro"], tie_order=["foe", "pyro"], public=True), [20, 1])
        return shield

    def hp(self, who):
        return c.load(self.db, who)["resources"]["hp"]

    def test_fire_shield_retaliates_once_per_round_against_an_adjacent_melee_hit(self):
        """Ruling A5: the first qualifying adjacent melee hit each round takes 1d4 fire automatically, no roll."""
        self.retaliation_round()
        before = self.hp("foe")
        out = self.swing("foe", "pyro", [19, 3, 4], retaliation_harm=ts.HARM)
        self.assertTrue(out["hit"])
        self.assertEqual(out["retaliation"]["spell"], "flame.fire_shield")
        self.assertEqual(before - self.hp("foe"), 4)
        self.assertIn("Retaliation: fire", self.db.execute("SELECT result FROM dice ORDER BY rowid DESC LIMIT 1").fetchone()[0])
        # the same round: no second retaliation; the next round renews it
        from engine.encounter import retaliation_due
        self.assertIsNone(retaliation_due(self.db, "pyro", True))
        self.db.execute("UPDATE battle SET round=round+1")
        self.assertIsNotNone(retaliation_due(self.db, "pyro", True))
        self.assertIsNone(retaliation_due(self.db, "pyro", False))   # never against a noncontact attack

    def test_fire_shield_retaliation_terms_are_validated_before_the_attack_rng(self):
        self.retaliation_round()
        dice = self.db.execute("SELECT count(*) FROM dice").fetchone()[0]
        with self.assertRaisesRegex(ValueError, "declare the attacker's harm terms"):
            self.swing("foe", "pyro", [19, 3, 4])
        with self.assertRaises(ValueError):
            self.swing("foe", "pyro", [19, 3, 4], retaliation_harm=dict(ts.HARM, susceptibility="maybe"))
        self.assertEqual(self.db.execute("SELECT count(*) FROM dice").fetchone()[0], dice)
        miss = self.swing("foe", "pyro", [1], retaliation_harm=ts.HARM)
        self.assertNotIn("retaliation", miss)       # a miss does not use the round's retaliation

    def test_fire_shield_retaliation_is_gated_outside_battle_rounds(self):
        shield = ref("flame.fire_shield")
        self.adept("pyro", shield)
        self.make("foe")
        self.put("pyro", shield)
        with self.assertRaisesRegex(ValueError, "no retaliation applies"):
            self.swing("foe", "pyro", [19, 3, 4], retaliation_harm=ts.HARM)
        self.assertNotIn("retaliation", self.swing("foe", "pyro", [19, 3]))

    def test_refined_fire_shield_retaliates_with_a_d6_and_ends_with_the_ward(self):
        shield = ref("flame.fire_shield")
        self.adept("pyro", shield)
        self.master("pyro", shield, 2)
        out = self.put("pyro", shield)
        self.assertEqual(self.db.execute("SELECT channel FROM effect WHERE id=?", (out["effect_id"] + ":retaliation",)).fetchone()[0],
                         "retaliation:fire:1d6")
        from engine.encounter import stop_effect
        stop_effect(self.db, out["effect_id"])
        self.assertIsNone(self.db.execute("SELECT 1 FROM effect WHERE id=?", (out["effect_id"] + ":retaliation",)).fetchone())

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


    def test_thunderclap_hearing_penalty_for_one_battle_round(self):
        """Ruling A5: each hit target takes -2 on checks relying on hearing until the caster's next turn; the
        sense reliance is declared, only the adjudicator may declare none; outside a battle the round is gated."""
        clap = ref("storm.thunderclap")
        self.adept("ev", clap)
        self.make("a")
        self.make("b")
        req = cm.SPELLS["storm.thunderclap"]["program"]["requirements"]
        at = lambda who: dict(target=who, basis="Declared inside the radius", harm=ts.HARM, cover="none")
        cast = lambda exposed, faces: self.op(dict(
            op="cast", actor="ev", spell=clap, distance_m=10, requirements=req, vitality=False, public=True,
            shape="radius", exposed=exposed), faces)
        self.assertIn("gated", cast([at("a")], [19, 1, 1] + ts.TRAIL)["targets"]["a"]["penalty"])
        self.assertFalse(self.db.execute("SELECT 1 FROM effect WHERE channel LIKE 'penalty:%'").fetchone())
        self.op(dict(op="rest", actor="ev", seconds=28800, safe=True))
        self.op(dict(op="start_battle", actors=["ev", "a", "b"], tie_order=["ev", "a", "b"], public=True), [20, 10, 1])
        out = cast([at("a"), at("b")], [19, 1, 1, 1] + ts.TRAIL)
        self.assertEqual(out["targets"]["a"]["penalty"]["power"], 2)
        self.assertNotIn("penalty", out["targets"]["b"])   # a miss: no penalty
        listen = lambda who, dm=True, **kw: self.checked(who, dm, dict(dict(op="character_check", actor=who, attribute="INT",
                                                                        skill="Investigation", modifier=0, dc=10, stakes="Listen", public=True), **kw))
        base = listen("b")["total"]
        self.assertEqual(listen("a", senses=["hearing"])["total"], base - 2)
        self.assertEqual(listen("a", senses=["sight"])["total"], base)          # the adjudicator: no hearing reliance
        with self.assertRaisesRegex(ValueError, "declare the check's sense reliance"):
            listen("a")
        with self.assertRaisesRegex(ValueError, "DM adjudication required"):
            listen("a", dm=False, senses=["sight"])
        for _ in range(3):   # a's and b's turns, then the caster's next turn clears the penalty
            self.op(dict(op="end_turn", actor=self.db.execute("SELECT actor FROM combatant c JOIN battle b ON c.position=b.turn").fetchone()[0], public=True))
        self.assertEqual(listen("a")["total"], base)

    def test_natural_splint_linked_check_on_the_named_patient(self):
        """Ruling A7: the benefit attaches to the named patient and its native Medicine check; any present
        practitioner may claim it; never for another subject; identical benefits do not stack."""
        splint = ref("verdance.natural_splint")
        self.adept("dru", splint)
        self.make("pc")
        self.make("doc")
        self.make("other")
        fx = self.put("dru", splint, "pc")["effect_id"]
        treat = lambda subject, linked, skill="Medicine": self.checked("doc", True, dict(
            op="character_check", actor="doc", attribute="INT", skill=skill, modifier=0, dc=10, stakes="Splint",
            public=True, **({"linked": linked, "subject": subject} if linked is not None else {})))
        base = treat(None, None)["total"]
        self.assertEqual(treat("pc", [fx])["total"], base + 2)
        self.assertEqual(treat("pc", [fx])["total"], base + 2)       # an authored ongoing benefit, not one use
        with self.assertRaisesRegex(ValueError, "not on this subject"):
            treat("other", [fx])
        with self.assertRaisesRegex(ValueError, "does not cover this skill"):
            treat("pc", [fx], "Survival")
        with self.assertRaisesRegex(ValueError, "declare the linked benefits"):
            treat("pc", [])
        again = self.put("dru", splint, "pc")["effect_id"]   # a recast replaces: one benefit per patient
        self.assertFalse(self.db.execute("SELECT 1 FROM effect WHERE id=?", (fx,)).fetchone())
        self.master("dru", splint, 6)
        self.op(dict(op="rest", actor="dru", seconds=28800, safe=True))
        best = self.put("dru", splint, "pc")["effect_id"]
        self.assertFalse(self.db.execute("SELECT 1 FROM effect WHERE id=?", (again,)).fetchone())
        self.assertEqual(treat("pc", [best])["total"], base + 3)

    def checked(self, who, dm, action):
        rev = k.state(self.db)["revision"]
        from test_m3 import Faces
        return k.transact(self.db, dict(id=f"check-{rev}", expected_revision=rev, actions=[action]), Faces([10]), dm=dm)["outcomes"][0]


if __name__ == "__main__":
    unittest.main()


SENSES = ("arcane.detect_magic", "arcane.spatial_sense", "flame.heat_sense", "frost.cold_trace", "stone.seismic_listen",
          "stone.stone_sense", "storm.echo_locate", "verdance.plant_sense", "verdance.scent_trail", "umbra.shadow_sight")


class Senses(ts.M3):
    """S7: an active sense records its authored kind, range, concentration and expiry; perception stays adjudicated."""
    learn = ts.Protection.learn
    master = ts.Protection.master

    def sensor(self, who, spell, spi):
        data = c.record(self.db, spell, {"spell"})
        self.make(who, level=4, stats=dict.fromkeys(("STR", "AGI", "VIT", "CHA"), 0) | {"INT": 3, "SPI": spi},
                  affinities=sorted(set(data["currents"]))[:2], spells=[])
        if data["int_gate"] > 3:
            self.op(dict(op="award_xp", actor=who, amount=250 * 6 * 5, source=f"{who}-xp", reason="Synthetic advancement"))
            self.op(dict(op="raise_attribute", actor=who, attribute="INT", points=data["int_gate"] - 3))
        self.op(dict(op="study_spell", actor=who, spell=spell, method="master", source="Synthetic teacher",
                     seconds=10 ** 7, public=True), [20])

    def sense(self, who, spell):
        if c.load(self.db, who)["resources"]["mp"] < c.record(self.db, spell, {"spell"})["mp"]:
            self.op(dict(op="rest", actor=who, seconds=28800, safe=True, release_concentration=True))
        from engine.encounter import maintained
        held = maintained(self.db, who)
        return self.op(dict(op="cast", actor=who, target=who, spell=spell, distance_m=0, vitality=False, public=True,
                            requirements=cm.SPELLS[spell["id"]]["program"]["requirements"], **({"dismiss": held[0]} if held else {})))

    def test_every_sense_range_stage_and_expiry(self):
        from engine import spells
        expected = {   # SPI 2: learned, refined, mastered range in metres
            "arcane.detect_magic": (10, 20, 20), "arcane.spatial_sense": (20, 40, 40), "flame.heat_sense": (12, 17, 17),
            "frost.cold_trace": (12, 17, 17), "stone.seismic_listen": (19, 29, 29), "stone.stone_sense": (7, 12, 12),
            "storm.echo_locate": (12, 17, 17), "verdance.plant_sense": (12, 17, 17), "verdance.scent_trail": (12, 12, 22),
            "umbra.shadow_sight": (19, 19, 19)}
        self.assertEqual(set(expected), set(SENSES))
        for n, ident in enumerate(SENSES):
            spell, who = ref(ident), f"s{n}"
            self.sensor(who, spell, 2)
            data = c.record(self.db, spell, {"spell"})
            seen = []
            for stage, awards in (("Learned", 0), ("Refined", 2), ("Mastered", 4)):
                self.master(who, spell, awards)
                self.assertEqual(c.mastery_stage(c.load(self.db, who), spell), stage, ident)
                out = self.sense(who, spell)
                seen.append(out["sense"]["range_m"])
                rows = self.db.execute("SELECT id, concentration FROM effect WHERE target=? AND spell=?", (who, ident)).fetchall()
                self.assertEqual(len(rows), 1, ident)                       # a recast replaces, never stacks
                self.assertEqual(rows[0][1], int(data["concentration"]), ident)
            self.assertEqual(tuple(seen), expected[ident], ident)
            detail = cm.SPELLS[ident]["program"]["stages"]["mastered"].get("sense", {}).get("detail") or \
                cm.SPELLS[ident]["program"]["stages"]["refined"].get("sense", {}).get("detail")
            self.assertEqual(out["sense"].get("detail"), detail, ident)
            seconds = cm.SPELLS[ident]["program"]["stages"]["mastered"].get("effect", cm.SPELLS[ident]["program"]["stages"]["refined"].get(
                "effect", cm.SPELLS[ident]["program"]["effect"]))["seconds"]
            self.op(dict(op="rest", actor=who, seconds=seconds + 1, safe=True, release_concentration=True))
            self.assertEqual(self.db.execute("SELECT count(*) FROM effect WHERE target=?", (who,)).fetchone()[0], 0, ident)
        floor = cm.SPELLS["flame.heat_sense"]["program"]["sense"]
        self.assertEqual((spells.sense_range(floor, -9), spells.sense_range(floor, -3)), (3, 7))   # authored floor
        dark = cm.SPELLS["umbra.shadow_sight"]["program"]["sense"]
        self.assertEqual(spells.sense_range(dark, -3), 15)                  # 2*max(0,SPI): no negative SPI

    def test_sense_is_self_only_needs_its_requirements_and_shows_in_spellbook(self):
        from engine import views
        spell = ref("stone.seismic_listen")
        self.sensor("geo", spell, 0)
        self.make("other")
        req = cm.SPELLS["stone.seismic_listen"]["program"]["requirements"]
        self.assertIn("caster touching solid ground", req)
        with self.assertRaisesRegex(ValueError, "unconfirmed casting conditions"):
            self.op(dict(op="cast", actor="geo", target="geo", spell=spell, distance_m=0, vitality=False, public=True,
                         requirements=[r for r in req if r != "caster touching solid ground"]))
        with self.assertRaisesRegex(ValueError, "only its caster"):
            self.op(dict(op="cast", actor="geo", target="other", spell=spell, distance_m=0, vitality=False, public=True,
                         requirements=req))
        self.assertNotIn("senses", views.view(self.db, dict(view="spellbook", viewer="geo"))["data"])
        self.sense("geo", spell)
        shown = views.view(self.db, dict(view="spellbook", viewer="geo"))
        self.assertEqual([(x["kind"], x["range_m"]) for x in shown["data"]["senses"]], [("ground_vibration", 15)])
        self.assertNotIn("senses", views.view(self.db, dict(view="spellbook", viewer="other"))["data"])
