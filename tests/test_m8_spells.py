"""M8B spell mappings: registry pins and entry-specific behaviour on the real v0.2 rows."""
import copy
import json
import unittest

import test_m3
from test_m3 import HARM, ROOT, Faces, fixture_records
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


FIRE = {"id": "flame.firebolt", "version": 1}
FORCE = {"id": "arcane.force_dart", "version": 1}


def ref(ident):
    return {"id": ident, "version": 1}


class Protection(M3):
    """S2: reactions declared before the incoming event's RNG, absorption after D08 mitigation, restoration."""

    def learn(self, who, spells, **kw):
        origin = copy.deepcopy(next(r for r in fixture_records() if r["kind"] == "origin"))
        origin["version"] = 1 + self.db.execute("SELECT count(*) FROM content WHERE id=?", (origin["id"],)).fetchone()[0]
        origin["data"]["spells"] = spells
        author.author_import(self.db, [origin])
        self.make(who, spells=spells, origin={"id": origin["id"], "version": origin["version"]}, **kw)

    def master(self, who, spell, awards):
        SingleTargetDamage.master(self, who, spell, awards)

    def guard(self, spell, caster, distance=0, **kw):
        return dict(caster=caster, spell=spell, distance_m=distance, vitality=False,
                    requirements=cm.SPELLS[spell["id"]]["program"]["requirements"], **kw)

    def swing(self, attacker, target, faces, harm=HARM, **kw):
        return self.op(dict(op="attack", actor=attacker, target=target, reason="Synthetic contest", weapon=None,
                            skill="Unarmed", attribute="STR", modifier=0, advantage=False, disadvantage=False,
                            harm=harm, public=True, **kw), list(faces) + TRAIL)

    def bolt(self, attacker, target, spell, faces, **kw):
        return self.op(dict(op="cast", actor=attacker, target=target, spell=spell, distance_m=5,
                            requirements=c.record(self.db, spell, {"spell"})["program"]["requirements"],
                            vitality=False, public=True, harm=HARM, **kw), list(faces) + TRAIL)

    def mp(self, who):
        return c.load(self.db, who)["resources"]["mp"]

    def hp(self, who):
        return c.load(self.db, who)["resources"]["hp"]

    def test_spi_scaling_terms(self):
        half = {"spi": "half"}
        self.assertEqual([spells.spi_term(half, v) for v in (-2, 0, 1, 2, 3)], [0, 0, 0, 1, 1])
        self.assertEqual(spells.spi_term({"spi": True}, -2), -2)
        self.assertEqual(spells.spi_term({"spi": False}, 4), 0)
        program = copy.deepcopy(cm.SPELLS["arcane.shield"]["program"])
        program["effect"]["seconds"] = 6
        with self.assertRaisesRegex(ValueError, "triggering event"):
            spells.validate_program(program, 1)
        program["effect"].update(seconds=0, spi="double")
        with self.assertRaisesRegex(ValueError, "SPI"):
            spells.validate_program(program, 1)

    def test_arcane_shield_defends_one_physical_attack(self):
        shield = ref("arcane.shield")
        self.make("brute")
        self.learn("sh", [shield])
        pd = c.derived(self.db, c.load(self.db, "sh"))["physical_defense"]
        with self.assertRaisesRegex(ValueError, "triggering event"):
            self.op(dict(op="cast", actor="sh", target="sh", spell=shield, distance_m=0, vitality=False, public=True,
                         requirements=cm.SPELLS["arcane.shield"]["program"]["requirements"]))
        before = self.mp("sh")
        out = self.swing("brute", "sh", [pd + 1], reaction="spell", reaction_spell=self.guard(shield, "sh"))
        self.assertFalse(out["hit"])                                   # DC raised by 2 + floor(0/2)
        self.assertEqual((out["reaction"]["defense"], out["reaction"]["payment"]["mp"]), (2, 1))  # Arcane: 2-1
        self.assertEqual(self.mp("sh"), before - 1)
        self.assertTrue(self.swing("brute", "sh", [pd + 1, 1])["hit"])  # protects only that attack
        with self.assertRaisesRegex(ValueError, "ineligible reaction trigger"):
            self.op(dict(op="trauma", actor="brute", target="sh", reason="Falling masonry", category="traumatic",
                         harm=HARM, count=1, sides=6, flat=0, public=True, reaction_spell=self.guard(shield, "sh")), [3])
        with self.assertRaisesRegex(ValueError, "unaware"):
            self.swing("brute", "sh", [pd + 1], reaction="spell", reaction_spell=self.guard(shield, "sh"), category="unaware")
        with self.assertRaisesRegex(ValueError, "declare the reaction spell"):
            self.swing("brute", "sh", [pd + 1], reaction_spell=self.guard(shield, "sh"))
        self.assertEqual(self.mp("sh"), before - 1)                    # refusals spend nothing

    def test_shield_ally_protection_after_refinement_and_reaction_budget(self):
        shield = ref("arcane.shield")
        self.make("brute")
        self.make("ally")
        self.learn("sh", [shield])
        pd = c.derived(self.db, c.load(self.db, "ally"))["physical_defense"]
        cover = self.guard(shield, "sh", distance=5, willing=True)
        with self.assertRaisesRegex(ValueError, "out of range|eligible and willing"):
            self.swing("brute", "ally", [pd + 1], reaction="spell", reaction_spell=cover)
        self.master("sh", shield, 2)
        with self.assertRaisesRegex(ValueError, "eligible and willing"):
            self.swing("brute", "ally", [pd + 1], reaction="spell", reaction_spell={**cover, "willing": False})
        with self.assertRaisesRegex(ValueError, "out of range"):
            self.swing("brute", "ally", [pd + 1], reaction="spell", reaction_spell={**cover, "distance_m": 6})
        with self.assertRaisesRegex(ValueError, "cannot react"):
            self.swing("brute", "ally", [pd + 1], reaction="spell", reaction_spell={**cover, "caster": "brute"})
        self.op(dict(op="start_battle", actors=["brute", "ally", "sh"], tie_order=["brute", "ally", "sh"], public=True), [20, 2, 2])
        self.assertFalse(self.swing("brute", "ally", [pd + 1], reaction="spell", reaction_spell=cover)["hit"])
        self.assertEqual(c.load(self.db, "ally")["resources"]["mp"], c.load(self.db, "brute")["resources"]["mp"])
        self.op(dict(op="end_turn", actor="brute", public=True))
        self.op(dict(op="end_turn", actor="ally", public=True))
        self.op(dict(op="end_turn", actor="sh", public=True))
        self.master("sh", shield, 4)                                   # Mastered: +1
        out = self.swing("brute", "ally", [pd + 2], reaction="spell", reaction_spell=cover)
        self.assertEqual((out["hit"], out["reaction"]["defense"]), (False, 3))
        self.op(dict(op="end_turn", actor="brute", public=True))
        with self.assertRaisesRegex(ValueError, "reaction spent"):  # one reaction per round, refreshed at the round
            self.swing("ally", "sh", [pd + 2], reaction="spell", reaction_spell=self.guard(shield, "sh"))

    def test_fire_ward_absorbs_spell_fire_after_mitigation(self):
        ward = ref("flame.fire_ward")
        self.learn("pyro", [FIRE, FORCE])
        self.learn("fw", [ward])
        before = self.mp("fw")
        out = self.bolt("pyro", "fw", FIRE, [4, 19, 8], target_reaction=self.guard(ward, "fw"))
        self.assertEqual((out["damage"], out["reaction"]["absorbed"], out["reaction"]["payment"]["mp"]), (4, 4, 2))
        self.assertEqual(self.mp("fw"), before - 2)                    # Flame without affinity: base 2
        out = self.bolt("pyro", "fw", FIRE, [6, 19, 2], target_reaction=self.guard(ward, "fw"))
        self.assertEqual((out["damage"], out["reaction"]["absorbed"]), (0, 2))   # unused absorption is lost
        mp = (self.mp("pyro"), self.mp("fw"))
        with self.assertRaisesRegex(ValueError, "damage type"):
            self.bolt("pyro", "fw", FORCE, [4, 19, 8], target_reaction=self.guard(ward, "fw"))
        self.assertEqual((self.mp("pyro"), self.mp("fw")), mp)        # the whole action rolled back
        miss = self.bolt("pyro", "fw", FIRE, [4, 2], target_reaction=self.guard(ward, "fw"))
        self.assertFalse(miss["applied"])
        self.assertEqual(miss["reaction"]["payment"]["mp"], 2)         # declared before the roll, so still paid
        self.op(dict(op="rest", actor="fw", seconds=28800, safe=True))
        self.master("fw", ward, 2)
        with self.assertRaises(AssertionError):
            Faces([8]).randint(1, 6)
        out = self.bolt("pyro", "fw", FIRE, [8, 19, 8], target_reaction=self.guard(ward, "fw"))  # refined 1d8
        self.assertEqual((out["damage"], out["reaction"]["absorbed"]), (0, 8))

    def test_frost_ward_matches_only_cold(self):
        self.learn("brute", [FORCE])
        self.learn("fr", [ref("frost.frost_ward")])
        with self.assertRaisesRegex(ValueError, "damage type"):
            self.swing("brute", "fr", [19], reaction="spell", reaction_spell=self.guard(ref("frost.frost_ward"), "fr"))
        out = self.op(dict(op="trauma", actor="brute", target="fr", reason="Ice storm", category="catastrophic environment",
                           harm=HARM, public=True, reaction_spell=self.guard(ref("frost.frost_ward"), "fr"),
                           components=[dict(type="cold", count=1, sides=6, flat=0, armor=False, traits=[]),
                                       dict(type="bludgeoning", count=1, sides=6, flat=0, armor=True, traits=[])]),
                      [5, 6, 3] + TRAIL)
        self.assertEqual((out["damage"], out["reaction"]["absorbed"]), (4, 5))  # 6 cold - 5, bludgeoning 3 untouched

    def test_stone_ward_and_bark_guard_cover_physical_types(self):
        for spell, who, need in (("stone.stone_ward", "sw", "suitable nearby loose mineral"),
                                 ("verdance.bark_guard", "bg", "available plant matter")):
            self.make("brute" + who)
            self.learn(who, [ref(spell)])
            pd = c.derived(self.db, c.load(self.db, who))["physical_defense"]
            g = self.guard(ref(spell), who)
            self.assertIn(need, g["requirements"])
            with self.assertRaisesRegex(ValueError, "unconfirmed"):
                self.swing("brute" + who, who, [pd], reaction="spell",
                           reaction_spell={**g, "requirements": [r for r in g["requirements"] if r != need]})
            hp = self.hp(who)
            out = self.swing("brute" + who, who, [3, pd, 4], reaction="spell", reaction_spell=g)
            self.assertEqual((out["damage"], out["reaction"]["absorbed"]), (1, 3))   # 1d4 bludgeoning 4 - 3
            self.assertEqual(self.hp(who), hp - 1)

    def test_radiant_ward_only_against_spell_damage(self):
        ward = ref("radiance.radiant_ward")
        self.learn("caster", [FORCE])
        self.learn("rw", [ward])
        with self.assertRaisesRegex(ValueError, "ineligible reaction trigger"):
            self.swing("caster", "rw", [19], reaction="spell", reaction_spell=self.guard(ward, "rw"))
        out = self.bolt("caster", "rw", FORCE, [3, 19, 7], target_reaction=self.guard(ward, "rw"))
        self.assertEqual((out["damage"], out["reaction"]["absorbed"]), (4, 3))   # any spell damage type

    def test_wind_ward_only_against_ranged_weapon_attacks(self):
        from engine import encounter, equipment as eq
        ward = ref("storm.wind_ward")
        self.make("archer")
        self.learn("ww", [ward])
        with self.assertRaisesRegex(ValueError, "ineligible reaction trigger"):
            self.swing("archer", "ww", [19], reaction="spell", reaction_spell=self.guard(ward, "ww"))
        eq.import_equipment(self.db, test_m3.ROOT / "review/Caldris-Equipment-Materials-v0.1.zip")
        bow = ref("weapon.shortbow")
        ammo = ref(c.record(self.db, bow, {"weapon"})["profile"]["ammunition_id"])
        archer = c.load(self.db, "archer")
        archer["gear"] += [dict(entry=bow, location="both", count=1), dict(entry=ammo, location="pouch", count=3)]
        archer["carried_g"] = eq.mass(self.db, archer)
        encounter.save(self.db, "archer", archer)
        pd = c.derived(self.db, c.load(self.db, "ww"))["physical_defense"]
        shot = dict(op="attack", actor="archer", target="ww", reason="Synthetic volley", weapon=bow, skill="Archery",
                    attribute="AGI", modifier=0, advantage=False, disadvantage=False, distance_m=5, harm=HARM, public=True)
        self.assertTrue(self.op(shot, [pd + 2, 1] + TRAIL)["hit"])
        out = self.op({**shot, "reaction": "spell", "reaction_spell": self.guard(ward, "ww")}, [pd + 2])
        self.assertEqual((out["hit"], out["reaction"]["defense"]), (False, 3))

    def test_stoneskin_pool_persists_and_discharges(self):
        skin = ref("stone.stoneskin")
        self.make("brute")
        self.learn("sk", [skin, FIRE])
        pd = c.derived(self.db, c.load(self.db, "sk"))["physical_defense"]
        req = cm.SPELLS["stone.stoneskin"]["program"]["requirements"]
        cast = dict(op="cast", actor="sk", target="sk", spell=skin, distance_m=0, requirements=req, vitality=False, public=True)
        effect = self.op(cast, [5])["effect_id"]
        pool = lambda: self.db.execute("SELECT power FROM effect WHERE id=?", (effect,)).fetchone()
        hp = self.hp("sk")
        self.assertEqual(self.swing("brute", "sk", [pd, 4], harm=dict(HARM, dr=2))["damage"], 0)  # 4 - DR 2 = 2 absorbed
        self.assertEqual(pool()[0], 3)
        self.assertEqual(self.swing("brute", "sk", [pd, 4])["damage"], 1)
        self.assertIsNone(pool())                                      # discharged
        self.assertEqual(self.hp("sk"), hp - 1)
        self.op(dict(op="rest", actor="sk", seconds=28800, safe=True))
        first = self.op(cast, [2])["effect_id"]
        second = self.op(cast, [6])["effect_id"]                       # recast replaces, never stacks
        rows = self.db.execute("SELECT id,power FROM effect WHERE target='sk'").fetchall()
        self.assertEqual([tuple(r) for r in rows], [(second, 6)])
        self.assertNotEqual(first, second)
        self.learn("pyro", [FIRE])
        self.assertEqual(self.bolt("pyro", "sk", FIRE, [19, 3])["damage"], 3)   # fire passes the physical pool
        self.op(dict(op="rest", actor="sk", seconds=601, safe=True))
        self.assertEqual(self.db.execute("SELECT count(*) FROM effect WHERE target='sk'").fetchone()[0], 0)

    def test_barkskin_physical_dr_does_not_stack(self):
        bark = ref("verdance.barkskin")
        self.make("brute")
        self.learn("bk", [bark])
        pd = c.derived(self.db, c.load(self.db, "bk"))["physical_defense"]
        req = cm.SPELLS["verdance.barkskin"]["program"]["requirements"]
        cast = dict(op="cast", actor="bk", target="bk", spell=bark, distance_m=0, requirements=req, vitality=False, public=True)
        with self.assertRaisesRegex(ValueError, "unconfirmed"):
            self.op({**cast, "requirements": cm.BASE})
        self.op(cast)
        self.op(cast)
        self.assertEqual(self.swing("brute", "bk", [pd, 4])["damage"], 2)
        self.master("bk", bark, 6)
        self.op(dict(op="rest", actor="bk", seconds=28800, safe=True))
        self.op(cast)
        self.assertEqual(self.swing("brute", "bk", [pd, 4])["damage"], 1)   # mastered DR 3

    def test_greater_mend_repairs_one_identified_structural_injury(self):
        mend = ref("radiance.greater_mend")
        self.make("brute")
        self.make("hurt")
        self.learn("gm", [mend], level=2, stats=dict.fromkeys(("STR", "AGI", "VIT", "CHA", "SPI"), 0) | {"INT": 3})
        for wound in ("structural", "structural", "catastrophic"):
            self.op(dict(op="trauma", actor="brute", target="hurt", reason="Collapse", category="traumatic",
                         harm=dict(HARM, wound=wound, lethal=False), count=1, sides=4, flat=0, public=True), [1] + TRAIL)
        injuries = c.load(self.db, "hurt")["injuries"]
        broken = [i["id"] for i in injuries if i["type"] == "structural"]
        fatal = next(i["id"] for i in injuries if i["type"] == "catastrophic")
        req = cm.SPELLS["radiance.greater_mend"]["program"]["requirements"]
        cast = dict(op="cast", actor="gm", target="hurt", spell=mend, distance_m=0, requirements=req, vitality=False, public=True)
        with self.assertRaisesRegex(ValueError, "out of range"):
            self.op({**cast, "distance_m": 1, "injury_id": broken[0]}, [1, 1, 1])
        with self.assertRaisesRegex(ValueError, "ineligible injury"):
            self.op({**cast, "injury_id": fatal}, [1, 1, 1])
        hp = self.hp("hurt")
        out = self.op({**cast, "injury_id": broken[0]}, [1, 1, 1])
        self.assertEqual((out["repaired"], out["healed"]), (broken[0], 3))
        left = [i["id"] for i in c.load(self.db, "hurt")["injuries"]]
        self.assertEqual(left, [broken[1], fatal])                    # exactly one structural injury repaired
        self.assertEqual(self.hp("hurt"), hp + 3)

    def test_reaction_retry_and_restore_never_charge_twice(self):
        from engine import portable
        ward = ref("flame.fire_ward")
        self.learn("pyro", [FIRE])
        self.learn("fw", [ward])
        rev = k.state(self.db)["revision"]
        request = dict(id="ward-once", expected_revision=rev, actions=[dict(
            op="cast", actor="pyro", target="fw", spell=FIRE, distance_m=5, vitality=False, public=True, harm=HARM,
            requirements=c.record(self.db, FIRE, {"spell"})["program"]["requirements"],
            target_reaction=self.guard(ward, "fw"))])
        first = k.transact(self.db, request, Faces([4, 19, 8] + TRAIL))["outcomes"][0]
        mp = (self.mp("pyro"), self.mp("fw"))
        again = k.transact(self.db, request, Faces([]))["outcomes"][0]   # exact retry: no new RNG or payment
        self.assertEqual(again, first)
        self.assertEqual((self.mp("pyro"), self.mp("fw")), mp)
        portable.export(self.db, self.root / "ward.zip")
        portable.restore(self.root / "ward.zip", self.root / "ward")
        restored = k.connect(self.root / "ward" / "state.sqlite")
        self.addCleanup(restored.close)
        self.assertEqual(k.transact(restored, request, Faces([]))["outcomes"][0], first)
        self.assertEqual(c.load(restored, "fw")["resources"]["mp"], mp[1])


class Riders(M3):
    """S1b: attack damage with typed on-hit riders."""
    caster, master, hit, staged = (SingleTargetDamage.caster, SingleTargetDamage.master,
                                   SingleTargetDamage.hit, SingleTargetDamage.staged)

    def test_ice_lance_slow_lasts_until_casters_next_turn_and_does_not_stack(self):
        from engine import encounter as e
        spell = ref("frost.ice_lance")
        learned, mastered = self.staged(spell, "il", 35, 50, [19, 3, 3], [19, 3, 3], mp=4)
        self.assertEqual((learned["damage"], learned["slowed_m"]), (6, 2))
        self.assertEqual(mastered["slowed_m"], 3)
        self.assertEqual(e.protection(self.db, "target", "slow"), 3)   # max per spell, never 2+3+...
        self.op(dict(op="rest", actor="il", seconds=28800, safe=True))
        self.make("runner")
        self.op(dict(op="start_battle", actors=["runner", "il"], tie_order=["runner", "il"], public=True), [20, 1])
        self.op(dict(op="end_turn", actor="runner", public=True))
        self.hit(spell, "il", 10, [19, 1, 1], target="runner")          # runner already moved this round
        self.op(dict(op="end_turn", actor="il", public=True))           # round 2: runner acts before the caster
        with self.assertRaisesRegex(ValueError, "invalid|out of range|range"):
            self.op(dict(op="move", actor="runner", meters=8, public=True))
        self.assertEqual(self.op(dict(op="move", actor="runner", meters=7, public=True))["moved_m"], 7)
        self.op(dict(op="end_turn", actor="runner", public=True))       # caster's turn begins: penalty ends
        self.assertEqual(e.protection(self.db, "runner", "slow"), 0)

    def test_water_jet_declared_push(self):
        spell = ref("frost.water_jet")
        self.make("target")
        self.caster(spell, "wj")
        req = cm.SPELLS["frost.water_jet"]["program"]["requirements"]
        self.assertIn("at least 5 L of water nearby", req)
        base = dict(op="cast", actor="wj", target="target", spell=spell, distance_m=15, requirements=req,
                    vitality=False, public=True, harm=HARM)
        with self.assertRaisesRegex(ValueError, "feasibility"):
            self.op(base, [19, 2, 2])
        out = self.op({**base, "displacement_feasible": True}, [19, 4, 4] + TRAIL)
        self.assertEqual((out["damage"], out["displacement"], out["displaced_m"]), (8, "push", 2))
        out = self.op({**base, "displacement_feasible": False}, [19, 1, 1] + TRAIL)
        self.assertEqual(out["displaced_m"], 0)                         # infeasible: damage only
        miss = self.op({**base, "displacement_feasible": True}, [2])
        self.assertNotIn("displaced_m", miss)
        self.master("wj", spell, 6)
        self.op(dict(op="rest", actor="wj", seconds=28800, safe=True))
        self.assertEqual(self.op({**base, "distance_m": 25, "displacement_feasible": True}, [19, 1, 1] + TRAIL)["displaced_m"], 3)

    def test_vine_lash_mastered_pull_replaces_spi(self):
        spell = ref("verdance.vine_lash")
        self.make("target")
        self.caster(spell, "vl", level=2, stats=dict.fromkeys(("STR", "AGI", "VIT", "CHA"), 0) | {"INT": 2, "SPI": 1})
        req = cm.SPELLS["verdance.vine_lash"]["program"]["requirements"]
        base = dict(op="cast", actor="vl", target="target", spell=spell, distance_m=15, requirements=req,
                    vitality=False, public=True, harm=HARM)
        with self.assertRaisesRegex(ValueError, "not available"):
            self.op({**base, "alternative": "pull", "displacement_feasible": True}, [19, 3, 3])
        self.assertEqual(self.op(base, [19, 3, 3] + TRAIL)["damage"], 7)          # 2d6 + SPI 1
        self.master("vl", spell, 6)
        self.op(dict(op="rest", actor="vl", seconds=28800, safe=True))
        out = self.op({**base, "alternative": "pull", "displacement_feasible": True}, [19, 3, 3] + TRAIL)
        self.assertEqual((out["damage"], out["displacement"], out["displaced_m"]), (6, "pull", 2))
        with self.assertRaisesRegex(ValueError, "not combined"):
            self.op({**base, "alternative": "pull", "displacement_feasible": True, "overcast": "enhanced"}, [19, 3, 3])

    def test_glacial_spear(self):
        spell = ref("frost.glacial_spear")
        learned, mastered = self.staged(spell, "gs", 40, 40, [19, 1, 1, 1], [19, 6, 6, 6], mp=7,
                                        level=2, stats=dict.fromkeys(("STR", "AGI", "VIT", "CHA", "SPI"), 0) | {"INT": 3})
        self.assertEqual((learned["damage"], mastered["damage"]), (3, 18))
        self.make("dummy")
        self.assertTrue(self.hit(spell, "gs", 60, [19, 1, 1, 1], target="dummy")["applied"])
        m = cm.SPELLS["frost.glacial_spear"]                       # R-M8-02: cold only, no penetration
        self.assertIn("R-M8-02", m["rules"])
        self.assertNotIn("penetration", json.dumps(m["program"]))
        self.assertEqual(self.hit(spell, "gs", 60, [19, 6, 6, 6], harm=dict(HARM, dr=2), target="dummy")["damage"], 16)


class CheckModifiers(M3):
    """S3: typed scoped check modifiers and movement enhancement."""
    learn = Protection.learn
    master = Protection.master

    def put(self, who, spell, target=None, distance=0):
        req = cm.SPELLS[spell["id"]]["program"]["requirements"]
        if c.load(self.db, who)["resources"]["mp"] < 4:
            self.op(dict(op="rest", actor=who, seconds=28800, safe=True))
        return self.op(dict(op="cast", actor=who, target=target or who, spell=spell, distance_m=distance,
                            requirements=req, vitality=False, public=True))["effect_id"]

    def check(self, who, skill, effects, faces, context=None, attribute="AGI"):
        action = dict(op="character_check", actor=who, attribute=attribute, skill=skill, modifier=0, dc=10,
                      stakes="Synthetic stakes", public=True, effects=effects)
        if context:
            action.update(context=context, circumstances="Synthetic adjudicated circumstance")
        rev = k.state(self.db)["revision"]
        return k.transact(self.db, dict(id=f"check-{rev}", expected_revision=rev, actions=[action]),
                          Faces(faces), dm=True)["outcomes"][0]

    def test_veil_scope_self_target_and_exclusivity(self):
        veil, mask = ref("umbra.veil"), ref("umbra.mask_presence")
        self.learn("ve", [veil, mask])
        self.make("other")
        with self.assertRaisesRegex(ValueError, "only its caster"):
            self.put("ve", veil, target="other")
        fx = self.put("ve", veil)
        self.assertEqual(self.check("ve", "Stealth", [fx], [10])["total"], 12)
        self.assertEqual(self.check("ve", "Stealth", [], [10])["total"], 10)
        with self.assertRaisesRegex(ValueError, "cover this skill"):
            self.check("ve", "Athletics", [fx], [10])
        with self.assertRaisesRegex(ValueError, "does not apply"):
            self.check("other", "Stealth", [fx], [10])
        other = self.put("ve", mask)
        self.assertIn(other, __import__("engine.encounter", fromlist=["x"]).maintained(self.db, "ve"))  # concentration
        with self.assertRaisesRegex(ValueError, "do not stack"):
            self.check("ve", "Stealth", [fx, other], [10])
        self.assertEqual(self.check("ve", "Deception", [other], [10])["total"], 12)
        self.assertEqual(self.check("ve", "Stealth", [fx], [10])["total"], 12)   # a duration effect is not expended
        self.master("ve", veil, 2)
        refined = self.put("ve", veil)
        channel = self.db.execute("SELECT channel FROM effect WHERE id=?", (refined,)).fetchone()[0]
        self.assertEqual(channel, "check:partial")
        self.op(dict(op="rest", actor="ve", seconds=601, safe=True, release_concentration=True))
        self.assertEqual(__import__("engine.encounter", fromlist=["x"]).maintained(self.db, "ve"), [])
        with self.assertRaisesRegex(ValueError, "does not apply"):
            self.check("ve", "Stealth", [refined], [10])                     # expired

    def test_bless_is_expended_and_never_stacks(self):
        bless = ref("radiance.bless")
        self.learn("pr", [bless])
        self.make("ally")
        with self.assertRaisesRegex(ValueError, "out of range"):
            self.put("pr", bless, target="ally", distance=11)
        first = self.put("pr", bless, target="ally", distance=10)
        second = self.put("pr", bless, target="ally", distance=10)
        self.assertEqual(self.db.execute("SELECT id FROM effect WHERE target='ally'").fetchall()[0][0], second)
        self.assertEqual(self.db.execute("SELECT count(*) FROM effect WHERE target='ally'").fetchone()[0], 1)
        with self.assertRaisesRegex(ValueError, "does not apply"):
            self.check("ally", "Endurance", [first], [10], context="resistance")
        with self.assertRaisesRegex(ValueError, "kind of check"):
            self.check("ally", "Endurance", [second], [10])
        self.assertEqual(self.check("ally", "Endurance", [second], [10], context="resistance", attribute="VIT")["total"], 11)
        with self.assertRaisesRegex(ValueError, "does not apply"):
            self.check("ally", "Endurance", [second], [10], context="resistance", attribute="VIT")   # expended
        self.master("pr", bless, 6)
        fx = self.put("pr", bless, target="ally", distance=20)
        self.assertEqual(self.check("ally", "Endurance", [fx], [10], context="resistance", attribute="VIT")["total"], 12)

    def test_clear_mind_and_courage(self):
        clear, courage = ref("radiance.clear_mind"), ref("radiance.courage")
        self.learn("cm", [clear, courage])
        fx = self.put("cm", clear)
        self.assertEqual(self.check("cm", "Concentration", [fx], [9], context="resistance", attribute="SPI")["total"], 11)
        brave = self.put("cm", courage)
        out = self.check("cm", "Concentration", [brave], [3, 17], context="resistance", attribute="SPI")
        self.assertEqual((out["faces"], out["selected"]), ([3, 17], 17))     # advantage, not a numeric bonus

    def test_camouflage_scent_sound_and_shroud_scopes(self):
        cases = (("hybrid.wild_camouflage", "Stealth", None, 3), ("hybrid.scentless_passage", "Survival", None, 3),
                 ("storm.sound_mask", "Stealth", None, 2), ("radiance.luminous_shroud", "Investigation", "resistance", 2))
        for n, (spell, skill, context, bonus) in enumerate(cases):
            who = f"s{n}"
            self.learn(who, [ref(spell)], level=2, stats=dict.fromkeys(("STR", "AGI", "VIT", "CHA", "SPI"), 0) | {"INT": 2})
            fx = self.put(who, ref(spell))
            self.assertEqual(self.check(who, skill, [fx], [10], context=context)["total"], 10 + bonus, spell)
            self.assertEqual(self.check(who, skill, [fx], [10], context=context)["total"], 10 + bonus, spell)

    def test_wind_step_movement_does_not_stack(self):
        from engine import encounter as e
        step = ref("storm.wind_step")
        self.learn("ws", [step])
        self.make("other")
        with self.assertRaisesRegex(ValueError, "only its caster"):
            self.put("ws", step, target="other")
        self.put("ws", step)
        self.put("ws", step)
        self.assertEqual(e.protection(self.db, "ws", "stride:ordinary"), 3)
        self.op(dict(op="start_battle", actors=["ws", "other"], tie_order=["ws", "other"], public=True), [20, 1])
        with self.assertRaises(ValueError):
            self.op(dict(op="move", actor="ws", meters=14, public=True))
        self.assertEqual(self.op(dict(op="move", actor="ws", meters=13, public=True))["moved_m"], 13)

    def test_spell_and_dose_enhancements_are_one_group(self):
        # R-M8-07(d): a stride spell and a stride dose are identical enhancements: only the strongest counts, each
        # keeping its own expiry; a weaker dose neither adds to nor shortens the spell.
        import test_m8_production as pr
        from engine import catalogue_integration as ci, encounter as e, equipment as eq
        eq.import_equipment(self.db, ROOT / "review/Caldris-Equipment-Materials-v0.1.zip")
        ci.import_production(self.db, ROOT / "review/Caldris-Final-Catalogue-Additions-v0.1.zip")
        step = ref("storm.wind_step")
        self.learn("ws", [step])
        self.put("ws", step)                                                    # +3 m, 600 s
        for key, lot in (("consumable.windstride", "wind"), ("consumable.storm_dash", "dash")):
            pr.Consumables.give(self, "ws", key, lot)
        use = lambda lot: self.op(dict(op="use_item", actor="ws", lot=lot, public=True, safe=True))
        use("wind")                                                             # +2 m: weaker, no sum
        self.assertEqual(e.protection(self.db, "ws", "stride:ordinary"), 3)
        use("dash")                                                             # +5 m for 60 s: strongest
        self.assertEqual(e.protection(self.db, "ws", "stride:ordinary"), 5)
        rev = k.state(self.db)["revision"]
        k.transact(self.db, dict(id="tick", expected_revision=rev, actions=[dict(op="advance", seconds=60)]), Faces([]), dm=True)
        self.assertEqual(e.protection(self.db, "ws", "stride:ordinary"), 3)    # the spell resumes, not extended


class AttackConditions(M3):
    """S4: dread and pain on the attacker; blur, mirror double and afterimage against sight-dependent attacks."""
    learn = Protection.learn
    master = Protection.master
    swing = Protection.swing
    guard = Protection.guard

    def afflict(self, spell, target, faces, distance=15):
        req = cm.SPELLS[spell["id"]]["program"]["requirements"]
        return self.op(dict(op="cast", actor="um", target=target, spell=spell, distance_m=distance, requirements=req,
                            vitality=False, public=True), faces)

    def selfcast(self, who, spell):
        req = cm.SPELLS[spell["id"]]["program"]["requirements"]
        return self.op(dict(op="cast", actor=who, target=who, spell=spell, distance_m=0, requirements=req,
                            vitality=False, public=True))["effect_id"]

    def test_dread_disadvantage_on_next_attack_only(self):
        dread = ref("umbra.dread")
        self.learn("um", [dread])
        self.make("foe")
        self.make("victim")
        pd = c.derived(self.db, c.load(self.db, "victim"))["physical_defense"]
        self.assertFalse(self.afflict(dread, "foe", [2])["applied"])               # resisted: no condition
        self.assertTrue(self.afflict(dread, "foe", [19])["applied"])               # against magical resistance
        self.assertFalse(self.swing("foe", "victim", [pd + 5, 2])["hit"])          # two dice, lower taken
        self.assertTrue(self.swing("foe", "victim", [pd + 5, 1])["hit"])           # expended: one die
        self.afflict(dread, "foe", [19])
        self.op(dict(op="rest", actor="victim", seconds=6, safe=True))
        self.assertTrue(self.swing("foe", "victim", [pd + 5, 1])["hit"])           # expired after one round

    def test_phantom_pain_penalises_attacks_and_demanding_checks(self):
        pain = ref("umbra.phantom_pain")
        self.learn("um", [pain])
        self.make("foe")
        self.make("victim")
        pd = c.derived(self.db, c.load(self.db, "victim"))["physical_defense"]
        fx = self.afflict(pain, "foe", [19])["effect_id"]
        from engine import encounter as e
        self.assertIn(fx, e.maintained(self.db, "um"))
        self.assertFalse(self.swing("foe", "victim", [pd + 1])["hit"])             # -2 to the attack roll
        self.assertTrue(self.swing("foe", "victim", [pd + 2, 1])["hit"])
        check = lambda skill: CheckModifiers.check(self, "foe", skill, [], [10], attribute="STR")["total"]
        self.assertEqual((check("Athletics"), check("Lore")), (8, 10))             # only physically demanding checks
        self.op(dict(op="rest", actor="um", seconds=28800, safe=True, release_concentration=True))
        self.assertEqual(check("Athletics"), 10)                                   # concentration ended the effect

    def test_blur_first_sight_attack_each_round(self):
        blur = ref("umbra.blur")
        self.learn("bl", [blur])
        self.make("foe")
        with self.assertRaisesRegex(ValueError, "only its caster"):
            self.op(dict(op="cast", actor="bl", target="foe", spell=blur, distance_m=0, vitality=False, public=True,
                         requirements=cm.SPELLS["umbra.blur"]["program"]["requirements"]))
        self.selfcast("bl", blur)
        pd = c.derived(self.db, c.load(self.db, "bl"))["physical_defense"]
        self.assertFalse(self.swing("foe", "bl", [pd + 5, 2], sight_dependent=True)["hit"])
        self.assertTrue(self.swing("foe", "bl", [pd + 5, 1], sight_dependent=True)["hit"])   # first only, this round
        self.assertTrue(self.swing("foe", "bl", [pd + 5, 1])["hit"])                           # not sight-dependent
        self.op(dict(op="rest", actor="foe", seconds=6, safe=True))
        self.assertFalse(self.swing("foe", "bl", [pd + 5, 2], sight_dependent=True)["hit"])  # next round again

    def test_mirror_double_spent_after_blur(self):
        blur, double = ref("umbra.blur"), ref("umbra.mirror_double")
        self.learn("md", [blur, double])
        self.make("foe")
        self.master("md", double, 6)
        fx = self.selfcast("md", double)
        self.assertEqual(self.db.execute("SELECT power FROM effect WHERE id=?", (fx,)).fetchone()[0], 2)  # mastered
        pd = c.derived(self.db, c.load(self.db, "md"))["physical_defense"]
        for _ in range(2):
            self.assertFalse(self.swing("foe", "md", [pd + 5, 2], sight_dependent=True)["hit"])
        self.assertIsNone(self.db.execute("SELECT 1 FROM effect WHERE id=?", (fx,)).fetchone())         # vanished
        self.assertTrue(self.swing("foe", "md", [pd + 5, 1], sight_dependent=True)["hit"])

    def test_afterimage_reaction_only_against_sight_attacks(self):
        after = ref("umbra.afterimage")
        self.learn("af", [after])
        self.make("foe")
        pd = c.derived(self.db, c.load(self.db, "af"))["physical_defense"]
        with self.assertRaisesRegex(ValueError, "ineligible reaction trigger"):
            self.swing("foe", "af", [pd + 5], reaction="spell", reaction_spell=self.guard(after, "af"))
        out = self.swing("foe", "af", [pd + 5, 2], reaction="spell", reaction_spell=self.guard(after, "af"), sight_dependent=True)
        self.assertEqual((out["hit"], out["reaction"]["disadvantage"]), (False, True))


class GroupAndTransfer(M3):
    """S5: fall reactions, named-group restoration and mana transfer."""
    learn = Protection.learn
    master = Protection.master
    guard = Protection.guard

    def fall(self, target, faces, cause="fall", **kw):
        return self.op(dict(op="trauma", actor="pusher", target=target, reason="A fall from the gallery", category="traumatic",
                            harm=dict(HARM, lethal=False), count=3, sides=6, flat=0, public=True, cause=cause, **kw),
                       list(faces) + TRAIL)

    def test_featherfall_and_water_cushion_absorb_a_declared_fall(self):
        self.make("pusher")
        self.make("jumper")
        for spell in ("storm.featherfall", "frost.water_cushion"):
            who = spell.split(".")[1]
            self.learn(who, [ref(spell)])
            g = self.guard(ref(spell), who, distance=8, willing=True)
            with self.assertRaisesRegex(ValueError, "ineligible reaction trigger"):
                self.fall("jumper", [3, 3, 6, 6, 6], cause="other", reaction_spell=g)
            with self.assertRaisesRegex(ValueError, "out of range"):
                self.fall("jumper", [3, 3], reaction_spell={**g, "distance_m": 11})
            with self.assertRaisesRegex(ValueError, "willing"):
                self.fall("jumper", [3, 3], reaction_spell={**g, "willing": False})
            out = self.fall("jumper", [3, 3, 2, 2, 2], reaction_spell=g)
            self.assertEqual((out["damage"], out["reaction"]["absorbed"]), (0, 6))
            self.assertEqual(out["reaction"]["payment"]["mp"], 4)
        self.assertIn("available water positioned plausibly", cm.SPELLS["frost.water_cushion"]["program"]["requirements"])

    def test_dawn_chorus_named_recipients(self):
        chorus = ref("radiance.dawn_chorus")
        self.make("dc", level=4, stats=dict.fromkeys(("STR", "AGI", "VIT", "CHA", "SPI"), 0) | {"INT": 3},
                  affinities=["Radiance"])
        self.op(dict(op="raise_attribute", actor="dc", attribute="INT", points=2))   # real advancement to INT 5
        study = dict(op="study_spell", actor="dc", spell=chorus, method="master", source="Synthetic teacher",
                     seconds=10 ** 6, public=True)
        self.op(study, [20])                                            # real study time and learning check
        self.assertIn(chorus, c.load(self.db, "dc")["spells"])
        self.make("pusher")
        for who in ("a", "b", "c", "d", "e"):
            self.make(who)
            self.fall(who, [6, 6, 6])                                  # 18 nonlethal: 6 HP left
        self.op(dict(op="trauma", actor="pusher", target="c", reason="Collapse", category="traumatic",
                     harm=HARM, count=1, sides=6, flat=0, public=True), [6] + TRAIL)   # c is now dying
        self.assertEqual(c.load(self.db, "c")["life"], "dying")
        req = cm.SPELLS["radiance.dawn_chorus"]["program"]["requirements"]
        base = dict(op="cast", actor="dc", spell=chorus, requirements=req, vitality=False, public=True)
        named = lambda *ids, d=15, w=True: [dict(target=i, distance_m=d, willing=w) for i in ids]
        with self.assertRaisesRegex(ValueError, "every recipient"):
            self.op({**base, "target": "a", "distance_m": 0})
        for bad, why in ((named("a", "b", "c", "d", "e"), "too many"), (named("a", "a"), "distinct"),
                         (named("a", w=False), "willing"), (named("a", d=16), "out of range")):
            with self.assertRaisesRegex(ValueError, why):
                self.op({**base, "targets": bad}, [1] * 10)
        out = self.op({**base, "targets": named("a", "b", "c")}, [1, 1, 2, 2, 3, 3])
        self.assertEqual(out["healed"], {"a": 2, "b": 4, "c": 6})      # a separate roll per recipient
        self.assertEqual(out["payment"]["mp"], 10)                     # Radiance affinity: 11-1
        self.assertEqual(c.load(self.db, "c")["life"], "alive")        # Mend stabilisation, then healing

    def test_mana_transfer_personal_mana_within_capacity(self):
        transfer = ref("arcane.mana_transfer")
        self.learn("mt", [transfer])
        self.make("mage")
        self.op(dict(op="spend_resource", actor="mage", pool="mp", amount=6, reason="fixture"))
        req = cm.SPELLS["arcane.mana_transfer"]["program"]["requirements"]
        base = dict(op="cast", actor="mt", target="mage", spell=transfer, distance_m=0, requirements=req, vitality=False, public=True)
        with self.assertRaisesRegex(ValueError, "invalid|range|integer"):
            self.op({**base, "amount": 5})                              # limit max(1,4+SPI 0)
        with self.assertRaisesRegex(ValueError, "another compatible mage"):
            self.op({**base, "target": "mt", "amount": 2})
        out = self.op({**base, "amount": 4})
        self.assertEqual((out["transferred_mp"], out["payment"]["mp"]), (4, 3))   # Arcane affinity: 4-1
        self.assertEqual((c.load(self.db, "mt")["resources"]["mp"], c.load(self.db, "mage")["resources"]["mp"]), (5, 10))
        with self.assertRaisesRegex(ValueError, "capacity"):
            self.op({**base, "amount": 3})
        self.op(dict(op="spend_resource", actor="mt", pool="mp", amount=2, reason="fixture"))
        with self.assertRaisesRegex(ValueError, "personal mana"):
            self.op({**base, "amount": 1}, [])                          # 3 MP pays the cast, none left to move
        with self.assertRaisesRegex(ValueError, "out of range"):
            self.op({**base, "distance_m": 1, "amount": 1})


class Rulings(M3):
    """R-M8-04 attack nature and the R-M8-05 Dread intimidation rider."""
    learn = Protection.learn
    master = Protection.master
    guard = Protection.guard
    swing = Protection.swing
    bolt = Protection.bolt

    def test_wind_ward_follows_material_delivery_not_origin(self):
        ward = ref("storm.wind_ward")
        self.learn("caster", [ref("stone.stone_dart"), FORCE])
        self.learn("ww", [ward])
        out = self.bolt("caster", "ww", ref("stone.stone_dart"), [9], target_reaction=self.guard(ward, "ww"))
        self.assertEqual((out["applied"], out["reaction"]["defense"]), (False, 3))   # propelled pebble: deflectable
        with self.assertRaisesRegex(ValueError, "ineligible reaction trigger"):
            self.bolt("caster", "ww", FORCE, [19], target_reaction=self.guard(ward, "ww"))   # immaterial force

    def test_arcane_shield_covers_physical_defense_spell_attacks(self):
        shield = ref("arcane.shield")
        self.learn("caster", [FORCE])
        self.learn("sh", [shield])
        out = self.bolt("caster", "sh", FORCE, [7], target_reaction=self.guard(shield, "sh"))
        self.assertEqual(out["reaction"]["defense"], 2)

    def test_radiant_ward_supernatural_ability_but_not_mundane_attack(self):
        ward = ref("radiance.radiant_ward")
        self.make("wraith")
        self.learn("rw", [ward])
        pd = c.derived(self.db, c.load(self.db, "rw"))["physical_defense"]
        with self.assertRaisesRegex(ValueError, "ineligible reaction trigger"):
            self.swing("wraith", "rw", [pd], reaction="spell", reaction_spell=self.guard(ward, "rw"))
        out = self.swing("wraith", "rw", [3, pd, 4], reaction="spell", reaction_spell=self.guard(ward, "rw"), supernatural=True)
        self.assertEqual((out["damage"], out["reaction"]["absorbed"]), (1, 3))

    def test_radiant_ward_pool_takes_only_the_supernatural_part_of_a_mixed_hit(self):
        """R-M8-04 handler rule for radiance.radiant_ward: a mixed hit's mundane contribution is never soaked."""
        from engine import encounter as e
        self.assertEqual(cm.SPELLS["radiance.radiant_ward"]["program"]["effect"]["channel"], "supernatural")
        self.make("rw")
        raw = [dict(type="slashing", raw=5, armor=True, traits=[]), dict(type="fire", raw=4, armor=True, traits=[])]
        pool = {"group": "supernatural", "pool": 10}
        left = e.absorb(self.db, "rw", [5, 4], raw, [pool], [False, True])
        self.assertEqual((list(left), pool["absorbed"]), ([5, 0], 4))
        pool = {"group": "supernatural", "pool": 10}
        self.assertEqual((list(e.absorb(self.db, "rw", [6], raw[:1], [pool], [False])), pool["absorbed"]), ([6], 0))

    def test_mastered_dread_also_burdens_one_intimidation_resistance(self):
        dread = ref("umbra.dread")
        self.learn("um", [dread])
        self.make("foe")
        self.make("victim")
        self.master("um", dread, 6)
        req = cm.SPELLS["umbra.dread"]["program"]["requirements"]
        self.op(dict(op="cast", actor="um", target="foe", spell=dread, distance_m=30, requirements=req, vitality=False, public=True), [19])
        resist = self._resist
        self.assertEqual(resist([17, 3])["selected"], 3)                 # disadvantage, expended
        self.assertEqual(resist([17])["selected"], 17)
        pd = c.derived(self.db, c.load(self.db, "victim"))["physical_defense"]
        self.assertFalse(self.swing("foe", "victim", [pd + 5, 2])["hit"])  # the attack part remains until used

    def _resist(self, faces):
        action = dict(op="character_check", actor="foe", attribute="SPI", skill="Concentration", modifier=0, dc=10,
                      stakes="Resist a threat", public=True, context="resistance", circumstances="Intimidation attempt",
                      against="intimidation")
        rev = k.state(self.db)["revision"]
        return k.transact(self.db, dict(id=f"r-{rev}", expected_revision=rev, actions=[action]), Faces(faces), dm=True)["outcomes"][0]


class AreaDamage(M3):
    """A1 (R-M8-01): declared exposure, independent dice, own attack and D08 per target."""
    learn = Protection.learn
    master = Protection.master
    LV2 = dict(level=2, stats=dict.fromkeys(("STR", "AGI", "VIT", "CHA", "SPI"), 0) | {"INT": 3})

    def blast(self, spell, exposed, faces, shape="radius", distance=20, **kw):
        req = cm.SPELLS[spell["id"]]["program"]["requirements"]
        return self.op(dict(op="cast", actor="ev", spell=spell, distance_m=distance, requirements=req, vitality=False,
                            public=True, shape=shape, exposed=exposed, **kw), faces)

    def at(self, who, cover="none", harm=HARM, **kw):
        return dict(target=who, basis="Declared inside the blast radius", harm=harm, cover=cover, **kw)

    def adept(self, who, spell):
        """A caster who meets the INT gate through real advancement and study, never a fixture write."""
        data = c.record(self.db, spell, {"spell"})
        gate = data["int_gate"]
        self.make(who, level=2, stats=dict.fromkeys(("STR", "AGI", "VIT", "CHA", "SPI"), 0) | {"INT": 3},
                  affinities=sorted(set(data["currents"]))[:2], spells=[])
        if gate > 3:
            self.op(dict(op="award_xp", actor=who, amount=250 * 6 * 5, source=f"{who}-xp", reason="Synthetic advancement"))
            self.op(dict(op="raise_attribute", actor=who, attribute="INT", points=gate - 3))
        self.op(dict(op="study_spell", actor=who, spell=spell, method="master", source="Synthetic teacher",
                     seconds=10 ** 7, public=True), [20])
        self.assertIn(spell, c.load(self.db, who)["spells"])

    def test_every_area_entry_learned_and_mastered(self):
        entries = ("flame.fireball", "flame.inferno", "arcane.force_cataclysm", "frost.glacial_silence",
                   "hybrid.hail_squall", "frost.avalanche", "storm.skybreaker", "storm.tempest",
                   "storm.lightning_bolt", "stone.fault_strike", "stone.earthshatter", "storm.lightning_chain",
                   "flame.combustion_pulse")
        for n, ident in enumerate(entries):
            spell, m = ref(ident), cm.SPELLS[ident]
            program, who = m["program"], f"ev{n}"
            self.adept(who, spell)
            req = program["requirements"]
            shape = program["area"]["shapes"][0]
            cast = lambda target, faces, distance=program["range_m"]: self.op(dict(
                op="cast", actor=who, spell=spell, distance_m=distance, requirements=req, public=True, shape=shape,
                vitality=True, exposed=[self.at(target)]), faces)          # tier 5 costs more than 12 MP at SPI 0
            self.make(f"t{n}")
            with self.assertRaisesRegex(ValueError, "out of range"):
                cast(f"t{n}", [19], distance=program["range_m"] + 1)
            e = program["effect"]
            out = cast(f"t{n}", [19] + [e["sides"]] * e["count"] + TRAIL)    # max faces prove the die size
            self.assertEqual(out["targets"][f"t{n}"]["damage"], min(e["count"] * e["sides"], 10 ** 6), ident)
            mastered = program["stages"]["mastered"].get("effect")
            if mastered:
                self.master(who, spell, 6)
                self.op(dict(op="rest", actor=who, seconds=28800, safe=True))
                self.make(f"u{n}")
                out = cast(f"u{n}", [19] + [1] * mastered["count"] + TRAIL)
                self.assertEqual(out["targets"][f"u{n}"]["damage"], mastered["count"], ident)

    def test_fireball_independent_rolls_per_target(self):
        fire = ref("flame.fireball")
        self.learn("ev", [fire], **self.LV2)
        for who in ("a", "b", "c"):
            self.make(who)
        out = self.blast(fire, [self.at("a"), self.at("b"), self.at("c", cover="partial", harm=dict(HARM, dr=2))],
                         [19, 1, 2, 3, 2, 19, 6, 6, 6] + TRAIL)
        t = out["targets"]
        self.assertEqual((t["a"], t["b"]["hit"], t["c"]["damage"]), ({"hit": True, "damage": 6}, False, 16))
        self.assertEqual(out["payment"]["mp"], 7)                          # one payment for the whole cast
        self.assertEqual(c.load(self.db, "b")["resources"]["hp"], c.load(self.db, "ev")["resources"]["hp"])  # b untouched
        self.op(dict(op="rest", actor="ev", seconds=28800, safe=True))
        crit = self.blast(fire, [self.at("b")], [20, 1, 1, 1, 1, 1, 1])
        self.assertEqual(crit["targets"]["b"]["damage"], 6)                # crit doubles base dice, never SPI

    def test_fireball_retry_and_restore_never_reroll_or_recharge(self):
        """R-M8-01: an exact retry of flame.fireball repeats no hit, roll or payment, before or after restore."""
        from engine import portable
        fire = ref("flame.fireball")
        self.learn("ev", [fire], **self.LV2)
        for who in ("a", "b"):
            self.make(who)
        rev = k.state(self.db)["revision"]
        request = dict(id="blast-once", expected_revision=rev, actions=[dict(
            op="cast", actor="ev", spell=fire, distance_m=20, requirements=cm.SPELLS["flame.fireball"]["program"]["requirements"],
            vitality=False, public=True, shape="radius", exposed=[self.at("a"), self.at("b")])])
        first = k.transact(self.db, request, Faces([19, 2, 2, 2, 19, 3, 3, 3] + TRAIL))["outcomes"][0]
        state = [c.load(self.db, x)["resources"] for x in ("ev", "a", "b")]
        self.assertEqual(k.transact(self.db, request, Faces([]))["outcomes"][0], first)
        self.assertEqual([c.load(self.db, x)["resources"] for x in ("ev", "a", "b")], state)
        portable.export(self.db, self.root / "blast.zip")
        portable.restore(self.root / "blast.zip", self.root / "blast")
        restored = k.connect(self.root / "blast" / "state.sqlite")
        self.addCleanup(restored.close)
        self.assertEqual(k.transact(restored, request, Faces([]))["outcomes"][0], first)
        self.assertEqual([c.load(restored, x)["resources"] for x in ("ev", "a", "b")], state)

    def test_exposure_is_validated_before_any_payment(self):
        fire = ref("flame.fireball")
        self.learn("ev", [fire], **self.LV2)
        self.make("a")
        origin = copy.deepcopy(next(r for r in fixture_records() if r["kind"] == "origin"))
        origin["version"] = 1 + self.db.execute("SELECT count(*) FROM content WHERE id=?", (origin["id"],)).fetchone()[0]
        origin["data"]["places"] = [{"id": "fixture.place-b", "version": 1}]
        author.author_import(self.db, [origin])
        self.make("far", place={"id": "fixture.place-b", "version": 1}, origin={"id": origin["id"], "version": origin["version"]})
        mp = c.load(self.db, "ev")["resources"]["mp"]
        for bad, why in (([self.at("a"), self.at("a")], "only once"),
                         ([self.at("far")], "not present|different locations"),
                         ([self.at("a", cover="total")], "totally covered"),
                         ([], "target limit")):
            with self.assertRaisesRegex(ValueError, why):
                self.blast(fire, bad, [19, 1, 1, 1])
        with self.assertRaisesRegex(ValueError, "both exposed and excluded"):
            self.blast(fire, [self.at("a")], [19], excluded=[dict(target="a", reason="ally")])
        with self.assertRaisesRegex(ValueError, "shape"):
            self.blast(fire, [self.at("a")], [19], shape="cone")
        with self.assertRaisesRegex(ValueError, "exposed creatures"):
            self.op(dict(op="cast", actor="ev", target="a", spell=fire, distance_m=20, vitality=False, public=True,
                         requirements=cm.SPELLS["flame.fireball"]["program"]["requirements"], harm=HARM))
        with self.assertRaisesRegex(ValueError, "out of range"):
            self.blast(fire, [self.at("a")], [19], distance=41)
        self.assertEqual(c.load(self.db, "ev")["resources"]["mp"], mp)
        out = self.blast(fire, [self.at("a")], [2], excluded=[dict(target="far", reason="Outside the radius")])
        self.assertEqual(out["excluded"][0]["reason"], "Outside the radius")

    def test_caster_may_be_caught_and_mastery_changes_shape(self):
        hail = ref("hybrid.hail_squall")
        self.learn("ev", [hail], **self.LV2)
        self.make("a")
        out = self.blast(hail, [self.at("ev"), self.at("a")], [19, 1, 1, 1, 2])  # friendly fire on the caster
        self.assertEqual(out["targets"]["ev"]["damage"], 3)
        self.master("ev", hail, 6)
        self.op(dict(op="rest", actor="ev", seconds=28800, safe=True))
        self.assertTrue(self.blast(hail, [self.at("a")], [2], shape="cone")["applied"])

    def test_lightning_chain_cap_and_separation(self):
        chain = ref("storm.lightning_chain")
        self.learn("ev", [chain])
        for who in ("a", "b", "c"):
            self.make(who)
        with self.assertRaisesRegex(ValueError, "target limit"):
            self.blast(chain, [self.at(w) for w in ("a", "b", "c")], [19] * 9, shape="chain")
        with self.assertRaisesRegex(ValueError, "separation"):
            self.blast(chain, [self.at("a"), self.at("b", separation_m=6)], [19] * 6, shape="chain")
        out = self.blast(chain, [self.at("a"), self.at("b", separation_m=5)], [19, 2, 2, 19, 4, 4], shape="chain")
        self.assertEqual((out["targets"]["a"]["damage"], out["targets"]["b"]["damage"]), (4, 8))


class Restraints(M3):
    """R1 (R-M8-05): linked restraint conditions, opposed escape, concentration and expiry."""
    learn = Protection.learn
    master = Protection.master
    LV2 = AreaDamage.LV2

    def bind(self, spell, target, faces, distance=15, vitality=False):
        req = cm.SPELLS[spell["id"]]["program"]["requirements"]
        return self.op(dict(op="cast", actor="sn", target=target, spell=spell, distance_m=distance, requirements=req,
                            vitality=vitality, public=True), faces)

    def escape(self, who, faces, **ability):
        return self.op(dict(op="release_condition", actor=who, target=who, source="sn", condition="restrained",
                            route="escape", reason="Struggles free", public=True, ability=ability), faces)

    def restraint(self, who):
        return self.db.execute("SELECT * FROM condition_instance WHERE target=? AND cause='spell'", (who,)).fetchone()

    def test_arcane_snare_hold_escape_and_end(self):
        from engine import encounter as e
        snare = ref("arcane.arcane_snare")
        self.learn("sn", [snare], **self.LV2)
        self.make("foe")
        with self.assertRaisesRegex(ValueError, "restrain themselves"):
            self.op(dict(op="cast", actor="sn", target="sn", spell=snare, distance_m=0, vitality=False, public=True,
                         requirements=cm.SPELLS["arcane.arcane_snare"]["program"]["requirements"]), [19])
        self.assertFalse(self.bind(snare, "foe", [2])["applied"])                 # resisted: nothing applied
        out = self.bind(snare, "foe", [19])
        self.assertEqual(out["restraint"], {"condition": "restrained", "hp": 12})
        self.assertIn(out["effect_id"], e.maintained(self.db, "sn"))
        with self.assertRaisesRegex(ValueError, "choose concentration"):
            self.bind(snare, "foe", [19], vitality=True)
        req = cm.SPELLS["arcane.arcane_snare"]["program"]["requirements"]
        again = self.op(dict(op="cast", actor="sn", target="foe", spell=snare, distance_m=15, requirements=req,
                             vitality=True, dismiss=out["effect_id"], public=True), [19])
        self.assertEqual(e.maintained(self.db, "sn"), [again["effect_id"]])     # recast replaces the hold
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM condition_instance WHERE target='foe'").fetchone()[0], 1)
        with self.assertRaisesRegex(ValueError, "declared feasible"):
            self.escape("foe", [20, 1], attribute="AGI", skill="Acrobatics")
        with self.assertRaisesRegex(ValueError, "does not allow"):
            self.escape("foe", [20, 1], attribute="SPI", skill="Concentration")
        held = self.escape("foe", [10, 5], attribute="STR", skill="Athletics")    # 10 vs 5+INT 3+affinity 2: tie
        self.assertEqual((held["released"], held["escape"], held["hold"]), (False, 10, 10))
        self.assertIsNotNone(self.restraint("foe"))
        freed = self.escape("foe", [12, 1], attribute="AGI", skill="Acrobatics", feasible=True)
        self.assertTrue(freed["released"])
        self.assertIsNone(self.restraint("foe"))
        self.assertEqual(e.maintained(self.db, "sn"), [])                          # the escape ended the effect
        self.op(dict(op="rest", actor="sn", seconds=28800, safe=True))            # allowed: nothing maintained
        self.bind(snare, "foe", [19])
        self.op(dict(op="rest", actor="sn", seconds=28800, safe=True, release_concentration=True))
        self.assertIsNone(self.restraint("foe"))                                   # concentration ended it

    def test_stone_snare_escape_costs_the_action_in_battle(self):
        from engine import encounter as e
        snare = ref("stone.stone_snare")
        self.learn("sn", [snare])
        self.make("foe")
        self.make("ally")
        self.bind(snare, "foe", [19])
        self.op(dict(op="start_battle", actors=["foe", "ally", "sn"], tie_order=["foe", "ally", "sn"], public=True),
                [20, 10, 1])
        with self.assertRaises(ValueError):
            self.op(dict(op="move", actor="foe", meters=1, public=True))           # restrained: no movement
        with self.assertRaisesRegex(ValueError, "does not allow"):              # refused declaration: action kept
            self.escape("foe", [20, 1], attribute="SPI", skill="Concentration")
        self.assertFalse(self.escape("foe", [2, 15], attribute="STR", skill="Athletics")["released"])
        with self.assertRaises(ValueError):
            self.escape("foe", [20, 1], attribute="STR", skill="Athletics")      # one attempt per action
        self.op(dict(op="end_turn", actor="foe", public=True))
        with self.assertRaisesRegex(ValueError, "unauthorized"):                 # allies break it (R-M8-03), not assist
            self.op(dict(op="release_condition", actor="ally", target="foe", source="sn", condition="restrained",
                         route="assist", adjacent=True, reason="Pulls at the stone", public=True))
        self.op(dict(op="end_turn", actor="ally", public=True))
        with self.assertRaisesRegex(ValueError, "unauthorized"):
            self.op(dict(op="release_condition", actor="sn", target="foe", source="sn", condition="restrained",
                         reason="Lets go", public=True))
        e.audit_world(self.db)
        self.op(dict(op="end_battle", actor="sn", resolution="truce", reason="Synthetic end", public=True))

    def test_ice_prison_persists_through_restore_and_retry(self):
        """R-M8-05: frost.ice_prison's hold, its HP and its escape survive restore; an exact retry repeats nothing."""
        from engine import portable, encounter as e
        prison = ref("frost.ice_prison")
        self.learn("sn", [prison], **self.LV2)
        self.make("foe")
        rev = k.state(self.db)["revision"]
        request = dict(id="prison-once", expected_revision=rev, actions=[dict(
            op="cast", actor="sn", target="foe", spell=prison, distance_m=20, vitality=False, public=True,
            requirements=cm.SPELLS["frost.ice_prison"]["program"]["requirements"])])
        first = k.transact(self.db, request, Faces([19]))["outcomes"][0]
        self.assertEqual(k.transact(self.db, request, Faces([]))["outcomes"][0], first)
        self.assertEqual(self.db.execute("SELECT count(*) FROM condition_instance WHERE target='foe'").fetchone()[0], 1)
        portable.export(self.db, self.root / "prison.zip")
        portable.restore(self.root / "prison.zip", self.root / "prison")
        restored = k.connect(self.root / "prison" / "state.sqlite")
        self.addCleanup(restored.close)
        e.audit_world(restored)
        row = restored.execute("SELECT * FROM condition_instance WHERE target='foe' AND cause='spell'").fetchone()
        self.assertEqual((row["id"], row["kind"]), (first["effect_id"], "restrained"))
        self.assertEqual(restored.execute("SELECT power FROM effect WHERE id=?", (row["id"],)).fetchone()[0], 12)
        rev = k.state(restored)["revision"]
        out = k.transact(restored, dict(id="escape", expected_revision=rev, actions=[dict(
            op="release_condition", actor="foe", target="foe", source="sn", condition="restrained", route="escape",
            reason="Cracks the ice", public=True, ability=dict(attribute="STR", skill="Athletics"))]), Faces([20, 1]))
        self.assertTrue(out["outcomes"][0]["released"])
        self.assertEqual(e.maintained(restored, "sn"), [])

    def test_restraint_expires_with_its_effect(self):
        prison = ref("frost.ice_prison")
        self.learn("sn", [prison], **self.LV2)
        self.make("foe")
        self.assertEqual(self.bind(prison, "foe", [19])["restraint"]["hp"], 12)
        self.op(dict(op="rest", actor="foe", seconds=61, safe=True))
        self.assertIsNone(self.restraint("foe"))
        self.master("sn", prison, 6)
        self.op(dict(op="rest", actor="sn", seconds=28800, safe=True))
        self.assertEqual(self.bind(prison, "foe", [19], distance=30)["restraint"]["hp"], 17)   # mastered +5

    def test_stone_snare_hp(self):
        snare = ref("stone.stone_snare")
        self.learn("sn", [snare])
        self.make("foe")
        self.assertEqual(self.bind(snare, "foe", [19])["restraint"]["hp"], 8)
        self.master("sn", snare, 6)
        self.op(dict(op="rest", actor="sn", seconds=28800, safe=True, release_concentration=True))
        self.assertEqual(self.bind(snare, "foe", [19], distance=25)["restraint"]["hp"], 12)    # mastered +4

    def test_root_grip_halves_movement_then_mastered_restrains(self):
        grip = ref("verdance.root_grip")
        self.learn("sn", [grip])
        self.make("foe")
        out = self.bind(grip, "foe", [19], distance=10)
        self.assertEqual(out["restraint"], {"condition": "hampered"})
        self.op(dict(op="start_battle", actors=["foe", "sn"], tie_order=["foe", "sn"], public=True), [20, 1])
        with self.assertRaises(ValueError):
            self.op(dict(op="move", actor="foe", meters=6, public=True))
        self.assertEqual(self.op(dict(op="move", actor="foe", meters=5, public=True))["moved_m"], 5)
        self.op(dict(op="end_turn", actor="foe", public=True))
        self.op(dict(op="end_battle", actor="sn", resolution="truce", reason="Synthetic end", public=True))
        self.op(dict(op="rest", actor="sn", seconds=28800, safe=True, release_concentration=True))
        self.master("sn", grip, 6)
        self.op(dict(op="rest", actor="sn", seconds=28800, safe=True))
        thin = self.bind(grip, "foe", [19], distance=20)                         # roots viable, not sufficient
        self.assertEqual(thin["restraint"]["condition"], "hampered")
        self.op(dict(op="rest", actor="sn", seconds=28800, safe=True, release_concentration=True))
        req = cm.SPELLS["verdance.root_grip"]["program"]["requirements"] + ["roots sufficient to restrain"]
        with self.assertRaisesRegex(ValueError, "unconfirmed"):
            self.op(dict(op="cast", actor="sn", target="foe", spell=grip, distance_m=20, vitality=False,
                         requirements=req + ["invented"], public=True), [19])
        dense = self.op(dict(op="cast", actor="sn", target="foe", spell=grip, distance_m=20, vitality=False,
                             requirements=req, public=True), [19])
        self.assertEqual(dense["restraint"]["condition"], "restrained")
        self.assertTrue(self.escape("foe", [15, 1], attribute="STR", skill="Athletics")["released"])


class SightHolds(M3):
    """O1 (R-M8-05): sight-impairing holds on the creature's own attacks and checks, spirit escapes,
    round-anchored durations and typed displacement."""
    learn = Protection.learn
    master = Protection.master
    adept = AreaDamage.adept

    def hold(self, spell, target, faces, distance=15, requirements=None, **kw):
        req = requirements or cm.SPELLS[spell["id"]]["program"]["requirements"]
        return self.op(dict(op="cast", actor="um", target=target, spell=spell, distance_m=distance, requirements=req,
                            vitality=True, public=True, **kw), faces)

    def swing_at(self, attacker, faces, **kw):
        pd = c.derived(self.db, c.load(self.db, "um"))["physical_defense"]
        face = min(20, pd + 5)
        return Protection.swing(self, attacker, "um", [face] + list(faces), **kw)["hit"]

    def sighted_check(self, who, sight, faces):
        action = dict(op="character_check", actor=who, attribute="INT", skill="Survival", modifier=0, dc=10,
                      stakes="Find the way", public=True, sight=sight)
        rev = k.state(self.db)["revision"]
        return k.transact(self.db, dict(id=f"s-{rev}", expected_revision=rev, actions=[action]), Faces(faces), dm=True)["outcomes"][0]

    def holds(self, who):
        return [r[0] for r in self.db.execute("SELECT kind FROM condition_instance WHERE target=? AND cause='spell'", (who,))]

    def test_blindfold_unseeing_for_one_round(self):
        from engine import encounter as e
        blind = ref("umbra.blindfold")
        self.adept("um", blind)
        self.make("foe")
        self.assertFalse(self.hold(blind, "foe", [1])["applied"])
        out = self.hold(blind, "foe", [19])
        self.assertEqual(out["restraint"], {"condition": "unseeing"})
        self.assertFalse(self.swing_at("foe", [1], sight_dependent=True))       # disadvantage: the 1 is kept
        self.assertTrue(self.swing_at("foe", [2]))                                # not sight-dependent: unaffected
        with self.assertRaisesRegex(ValueError, "cannot see"):
            self.sighted_check("foe", "other", [20])
        with self.assertRaisesRegex(ValueError, "does not allow"):              # Blindfold authors no escape
            self.op(dict(op="release_condition", actor="foe", target="foe", source="um", condition="unseeing", route="escape",
                         reason="Blinks hard", public=True, ability=dict(attribute="SPI", skill="Spiritual Attunement")), [20, 1])
        self.op(dict(op="rest", actor="foe", seconds=6, safe=True))              # out of battle: one round, 6 s
        self.assertEqual(self.holds("foe"), [])
        self.assertEqual(self.sighted_check("foe", "other", [12])["selected"], 12)
        # In battle the round ends at the start of the caster's next turn, whatever the turn order.
        self.op(dict(op="rest", actor="um", seconds=28800, safe=True))
        self.op(dict(op="start_battle", actors=["um", "foe"], tie_order=["um", "foe"], public=True), [20, 1])
        self.hold(blind, "foe", [19])
        self.op(dict(op="end_turn", actor="um", public=True))
        self.assertEqual(self.holds("foe"), ["unseeing"])                       # the target's own turn: still blind
        self.op(dict(op="end_turn", actor="foe", public=True))                   # round 2, the caster's turn begins
        self.assertEqual(self.holds("foe"), [])
        e.audit_world(self.db)

    def test_blindfold_mastered_two_rounds(self):
        blind = ref("umbra.blindfold")
        self.adept("um", blind)
        self.make("foe")
        self.master("um", blind, 6)
        self.op(dict(op="rest", actor="um", seconds=28800, safe=True))
        self.op(dict(op="start_battle", actors=["foe", "um"], tie_order=["foe", "um"], public=True), [20, 1])
        self.op(dict(op="end_turn", actor="foe", public=True))
        self.hold(blind, "foe", [19], distance=30)
        for turn in ("um", "foe", "um", "foe"):
            self.assertEqual(self.holds("foe"), ["unseeing"], turn)
            self.op(dict(op="end_turn", actor=turn, public=True))
        self.assertEqual(self.holds("foe"), [])                                  # cleared at the caster's 2nd next turn

    def test_misdirection_sight_attacks_navigation_and_spirit_escape(self):
        from engine import encounter as e
        mis = ref("umbra.misdirection")
        self.adept("um", mis)
        self.make("foe")
        self.assertEqual(self.hold(mis, "foe", [19], distance=30)["restraint"]["condition"], "misdirected")
        self.assertIn(self.db.execute("SELECT id FROM condition_instance WHERE target='foe'").fetchone()[0], e.maintained(self.db, "um"))
        self.assertFalse(self.swing_at("foe", [1], sight_dependent=True))
        self.assertTrue(self.swing_at("foe", [2]))
        self.assertEqual(self.sighted_check("foe", "navigation", [17, 3])["selected"], 3)   # disadvantage
        self.assertEqual(self.sighted_check("foe", "other", [17])["selected"], 17)          # outside its scope
        with self.assertRaisesRegex(ValueError, "does not allow"):
            self.op(dict(op="release_condition", actor="foe", target="foe", source="um", condition="misdirected",
                         route="escape", reason="Shakes it off", public=True, ability=dict(attribute="STR", skill="Athletics")))
        esc = dict(op="release_condition", actor="foe", target="foe", source="um", condition="misdirected",
                   route="escape", reason="Clears the mind", public=True, ability=dict(attribute="SPI", skill="Spiritual Attunement"))
        self.assertFalse(self.op(esc, [1, 20])["released"])
        self.assertTrue(self.op(esc, [20, 1])["released"])
        self.assertEqual((self.holds("foe"), e.maintained(self.db, "um")), ([], []))

    def test_nightmare_prison_fear_requirement_and_mastered_visual_prison(self):
        prison = ref("umbra.nightmare_prison")
        self.adept("um", prison)
        self.make("foe")
        base = cm.SPELLS["umbra.nightmare_prison"]["program"]["requirements"]
        plain = [x for x in base if x != "target is not immune to fear"]
        with self.assertRaisesRegex(ValueError, "unconfirmed"):                  # a fear-immune target is unaffected
            self.hold(prison, "foe", [19], requirements=plain)
        with self.assertRaisesRegex(ValueError, "not available"):
            self.hold(prison, "foe", [19], requirements=plain, alternative="visual_prison")
        self.assertEqual(self.hold(prison, "foe", [19])["restraint"]["condition"], "nightmare")
        self.assertFalse(self.swing_at("foe", [1]))                              # every attack at disadvantage
        with self.assertRaisesRegex(ValueError, "cannot see"):
            self.sighted_check("foe", "locate", [20])
        self.op(dict(op="rest", actor="um", seconds=28800, safe=True, release_concentration=True))
        self.assertEqual(self.holds("foe"), [])
        self.master("um", prison, 6)
        self.op(dict(op="rest", actor="um", seconds=28800, safe=True))
        out = self.hold(prison, "foe", [19], distance=30, requirements=plain, alternative="visual_prison")
        self.assertEqual(out["restraint"]["condition"], "unseeing")
        self.assertTrue(self.swing_at("foe", [2]))                                # no attack disadvantage beyond sight
        self.assertFalse(self.swing_at("foe", [1], sight_dependent=True))
        esc = dict(op="release_condition", actor="foe", target="foe", source="um", condition="unseeing",
                   route="escape", reason="Sees through it", public=True, ability=dict(attribute="SPI", skill="Spiritual Attunement"))
        self.assertTrue(self.op(esc, [20, 1])["released"])

    def test_force_push_and_gust_displacement(self):
        push, gust = ref("arcane.force_push"), ref("storm.gust")
        self.learn("pp", [push])
        self.adept("um", gust)
        self.make("foe")
        req = cm.SPELLS["arcane.force_push"]["program"]["requirements"]
        cast = lambda who, spell, faces, **kw: self.op(dict(op="cast", actor=who, target="foe", spell=spell, distance_m=10,
                                                          requirements=req, vitality=True, public=True, **kw), faces)
        with self.assertRaisesRegex(ValueError, "feasibility"):
            cast("pp", push, [19])
        with self.assertRaisesRegex(ValueError, "another creature"):
            self.op(dict(op="cast", actor="pp", target="pp", spell=push, distance_m=0, requirements=req, vitality=True,
                         public=True, displacement_feasible=True), [19])
        self.assertFalse(cast("pp", push, [1], displacement_feasible=True)["applied"])
        self.assertEqual(cast("pp", push, [19], displacement_feasible=True)["displaced_m"], 2)   # max(1, 2+SPI 0)
        self.assertEqual(cast("pp", push, [19], displacement_feasible=False)["displaced_m"], 0)
        with self.assertRaises(ValueError):
            cast("um", gust, [19], displacement_feasible=True, displacement_m=4)                 # beyond max(1, 3+SPI)
        with self.assertRaises(ValueError):
            cast("um", gust, [19], displacement_feasible=True)                                   # "up to": declare it
        out = cast("um", gust, [19], displacement_feasible=True, displacement_m=2)
        self.assertEqual((out["displaced_m"], out["displacement"], "damage" in out), (2, "push", False))


if __name__ == "__main__":
    unittest.main()
