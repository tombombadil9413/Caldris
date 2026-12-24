"""M8 section 3: the 43 consumables that depended on the scene, on their maker, on a patient or on a lasting state. Every
dose is used through the ordinary action route; the reviewed program owns the numbers and the DM the circumstances."""
from contextlib import closing
import tempfile
from pathlib import Path
import unittest

import test_m8_workshops as shops
import test_stream_a_antimagic as magic
from engine import catalogue_integration as ci, catalogue_map as cm, characters as c, encounter, equipment as eq
from engine import features, kernel as k, portable, professions, quantities as q, views
from test_m3 import Faces, HARM

ref = shops.ref
MINUTE, HOUR, DAY = 60, 3600, 86400
SECTION3 = {"consumable." + x for x in (
    "antivenom_basic arcane_step beast_speech cleanser cleansing_draught clear_ink dusk_eye farstep field_clot firebreak flash_bead "
    "force_cell frost_patch heat_stone ice_bridge insect_balm lung_tonic mirror_skin monolith_seal night_salve regrowth_elixir "
    "renewal_salve resin_patch river_breath root_tangle sanctuary_incense seed_surge shadow_body shadow_pass sky_current smoke_veil "
    "sound_bead still_dust storm_beacon track_chalk venom_veil verdant_adapt verdant_refuge ward_break water_clear windlift "
    "winter_seed worldshade").split()}


class Doses(shops.Workshops):
    for _name in [n for n in dir(shops.Workshops) if n.startswith("test_")]:   # they run in their own module
        locals()[_name] = None
    del _name

    def dm(self, op, faces=(), actor=None, **values):
        rev = k.state(self.db)["revision"]
        action = dict(op=op, public=True, **values) | ({"actor": actor} if actor else {})
        out = self.request(action, f"dm-{rev}", faces=faces, dm=True)[1]["outcomes"][0]
        out.pop("rolls", None)
        return out

    def dose(self, key, who="pc", quality="standard", **extra):
        n = getattr(self, "count", 0)
        self.count = n + 1
        self.give(who, key, f"dose{n}", quality)
        if extra:
            self.document(who, lambda a: eq.lot(a, f"dose{n}").update(extra))
        return f"dose{n}"

    def scene(self, key, faces=(), who="pc", quality="standard", safe=False, imprint=None, confirmed=None, **scene):
        lot = self.dose(key, who, quality, **({} if imprint is None else {"imprint": imprint}))
        needs = cm.CONSUMABLE_PROGRAMS[key]["scene"]["needs"] if confirmed is None else confirmed
        return self.dm("use_item", faces, who, lot=lot, scene=dict(scene, basis="Synthetic scene", confirmed=needs), **({"safe": True} if safe else {}))

    def refused(self, pattern, call, *args, **kw):
        before = self.db.execute("SELECT count(*) FROM effect").fetchone()[0], self.db.execute("SELECT count(*) FROM feature").fetchone()[0], \
            k.state(self.db)["seconds"]
        with self.assertRaisesRegex(ValueError, pattern):
            call(*args, **kw)
        self.assertEqual(before, (self.db.execute("SELECT count(*) FROM effect").fetchone()[0],
                                  self.db.execute("SELECT count(*) FROM feature").fetchone()[0], k.state(self.db)["seconds"]))

    def channels(self, who="pc"):
        now = k.state(self.db)["seconds"]
        return {r[0]: (r[1], r[2] - now) for r in self.db.execute(
            "SELECT channel,power,due FROM effect e JOIN scheduled s ON s.id=e.expiry WHERE target=?", (who,))}

    def advance(self, seconds):
        return self.tx("advance", actor=None, public=None, seconds=seconds)

    def hp(self, who, value=None):
        if value is not None:
            self.document(who, lambda a: a["resources"].update(hp=value))
        return c.load(self.db, who)["resources"]["hp"]

    def hurt(self, who, kind):
        self.document(who, lambda a: encounter.wound(a, kind, dict(HARM, wound=kind)))
        return c.load(self.db, who)["injuries"][-1]["id"]

    def strong(self, who="npc"):
        if who != "pc":
            self.make(who)
        self.document(who, lambda a: a["modifiers"].update({"fixture": {"VIT": 10}}))
        self.hp(who, c.derived(self.db, c.load(self.db, who))["maxima"]["hp"])

    def test_states_on_the_body_last_their_authored_time_and_the_player_sees_them(self):
        TERMS = {"consumable.beast_speech": ("beast_speech", 0, 10 * MINUTE), "consumable.insect_balm": ("insects_repelled", 0, 4 * HOUR),
                 "consumable.heat_stone": ("heat_source", 0, 2 * HOUR), "consumable.river_breath": ("water_breathing", 0, 10 * MINUTE),
                 "consumable.mirror_skin": ("visual_double", 0, MINUTE)}
        for n, (key, (state, power, seconds)) in enumerate(TERMS.items()):
            with self.subTest(key=key):
                self.make(f"u{n}")
                self.tx("use_item", actor=f"u{n}", lot=self.dose(key, f"u{n}", "masterwork"))
                self.assertEqual(self.channels(f"u{n}"), {"state:" + state: (power, seconds * 3 // 2)})
                [seen] = views.view(self.db, dict(view="inventory", viewer=f"u{n}"))["data"]["active_items"]
                self.assertEqual((seen["item"], seen["kind"], seen["effect_on"]), (key, state, "you"))
                self.refused("this item needs no scene", self.dm, "use_item", (), f"u{n}", lot=self.dose(key, f"u{n}"), scene={})
        double = self.db.execute("SELECT id FROM effect WHERE channel='state:visual_double'").fetchone()[0]
        with self.assertRaisesRegex(ValueError, "DM adjudication required"):
            self.tx("end_item_effect", actor=None, effect=double, reason="Touched")
        self.dm("end_item_effect", effect=double, reason="Touched")
        self.assertEqual(self.channels("u4"), {})
        self.assertNotIn("active_items", views.view(self.db, dict(view="inventory", viewer="u4"))["data"])
        portable.validate(self.db)

    def look(self, light, distance, who="pc"):
        return self.dm("character_check", (10,), who, attribute="INT", skill="Investigation", modifier=0, dc=5, stakes="Look", sight="other",
                       surroundings=dict(lighting=dict(light=light, distance_m=distance, penalty=4)))["total"]

    def test_sight_salves_remove_only_the_darkness_they_name(self):
        base = self.look("ordinary_dim", 5) + 4
        cases = ((dict(key="consumable.dusk_eye"), {("ordinary_dim", 200): 0, ("ordinary_darkness", 1): 4, ("total_darkness", 1): 4}),
                 (dict(key="consumable.night_salve"), {("ordinary_darkness", 15): 0, ("ordinary_darkness", 16): 4, ("magical_darkness", 1): 4}),
                 (dict(key="consumable.verdant_adapt", imprint="sight"), {("ordinary_darkness", 30): 0, ("ordinary_dim", 31): 4}))
        for terms, looks in cases:
            with self.subTest(**terms):
                key = terms.pop("key")
                before = k.state(self.db)["seconds"]
                self.tx("use_item", lot=self.dose(key, **terms), **({} if key == "consumable.verdant_adapt" else {"safe": True}))
                self.assertEqual(k.state(self.db)["seconds"] - before, 0 if key == "consumable.verdant_adapt" else MINUTE)
                for (light, distance), penalty in looks.items():
                    self.assertEqual(self.look(light, distance), base - penalty, (light, distance))
                self.advance(HOUR)
                self.assertEqual(self.channels(), {})
        self.tx("use_item", lot=self.dose("consumable.verdant_adapt", imprint="respiration"))
        self.assertEqual(set(self.channels()), {"state:water_breathing"})
        self.refused("no maker's record", self.tx, "use_item", lot=self.dose("consumable.verdant_adapt"))
        with self.assertRaisesRegex(ValueError, "choose one of"):
            self.dose("consumable.verdant_adapt", imprint="wings")
            eq.validate(self.db, c.load(self.db, "pc"))

    def test_lung_tonic_adds_five_minutes_to_a_held_breath(self):
        hold = lambda seconds: self.dm("hold_breath", (), "pc", baseline_seconds=60, seconds=seconds, basis="Still water")
        self.refused("voluntary limit of 60", hold, 61)
        self.tx("use_item", lot=self.dose("consumable.lung_tonic"))
        self.refused("voluntary limit of 360", hold, 361)
        self.assertEqual(hold(360)["held_seconds"], 360)

    def test_one_use_check_bonuses_are_spent_by_the_check_they_name(self):
        for key, lot, skill, context, bonus, seconds in (
                ("consumable.antivenom_basic", dict(imprint="river adder"), "Endurance", "resistance", 2, 2 * HOUR),
                ("consumable.cleanser", {}, "Medicine", "active", 1, MINUTE)):
            with self.subTest(key=key):
                self.tx("use_item", lot=self.dose(key, quality="masterwork", **lot))
                [(channel, terms)] = self.channels().items()
                self.assertEqual(terms, (bonus, seconds))                       # quality does not lengthen it
                [seen] = professions.item_states(self.db, "pc")
                self.assertEqual(seen.get("note"), "Prepared for river adder" if lot else None)
                check = lambda **kw: self.dm("character_check", (10,), "pc", attribute="VIT", skill=skill, modifier=0, dc=5, stakes="x",
                                             context=context, circumstances="Named case", **kw)["total"]
                self.assertEqual(check(effects=[seen["effect"]]) - check(), bonus)
                self.assertEqual(self.channels(), {})

    def test_invisibility_defeats_sight_and_the_lesser_draught_ends_on_a_hostile_act(self):
        self.strong("pc")
        self.strong()
        strike = lambda who, target, faces: self.dm("attack", faces, who, target=target, reason="Bout", weapon=None, skill="Unarmed", attribute="STR",
                                                    modifier=0, advantage=False, disadvantage=False, harm=dict(HARM, lethal=False), sight_dependent=True)
        for key, state, left in (("consumable.shadow_body", "state:invisible", set()),
                                 ("consumable.shadow_pass", "state:invisible_lasting", {"state:invisible_lasting"})):
            with self.subTest(key=key):
                self.tx("use_item", lot=self.dose(key))
                self.assertEqual(self.channels(), {state: (0, MINUTE)})
                self.assertFalse(strike("npc", "pc", [20, 1])["hit"])             # disadvantage: the lower die counts
                self.assertEqual(set(self.channels()), {state})
                strike("pc", "npc", [1])
                self.assertEqual(set(self.channels()), left)
                self.advance(MINUTE)

    def battle(self, *who):
        self.dm("start_battle", [20 - n for n in range(len(who))], actors=list(who))

    def test_flight_and_tangled_ground_use_the_battle_movement(self):
        self.make("npc")
        self.document("pc", lambda a: a["modifiers"].update({"fixture": {"AGI": 5}}))
        tangle = self.scene("consumable.root_tangle", distance_m=10, at="The hedge gap")
        self.assertEqual((tangle["radius_m"], tangle["half_movement"], tangle["seconds"]), (2, True, MINUTE))
        self.tx("use_item", lot=self.dose("consumable.windstride"))
        self.battle("pc", "npc")
        ground = dict(feature=tangle["feature"], meters=4)
        self.refused("allowed range", self.tx, "move", meters=9, ground=ground)
        self.refused("allowed range", self.tx, "move", meters=3, ground=ground)
        self.assertEqual(self.tx("move", meters=8, ground=ground), {"moved_m": 8, "spent_m": 12})   # 10 + 2 from windstride
        self.refused("without controlled flight", self.tx, "move", meters=1, mode="flight")
        self.tx("end_turn")
        self.tx("end_turn", actor="npc")
        self.tx("use_item", lot=self.dose("consumable.sky_current"))
        self.assertEqual(self.channels()["state:flight"], (10, 10 * MINUTE))
        self.refused("allowed range", self.tx, "move", meters=11, mode="flight")     # the walking bonus does not fly
        self.assertEqual(self.tx("move", meters=10, mode="flight"), {"moved_m": 10, "mode": "flight"})

    def test_windlift_softens_only_the_first_fall(self):
        self.strong("pc")
        self.make("npc")
        fall = lambda faces, **kw: self.dm("trauma", faces, "npc", target="pc", harm=dict(HARM, lethal=False), category="traumatic", reason="Drop", count=1,
                                           sides=10, flat=5, **kw)
        self.tx("use_item", lot=self.dose("consumable.windlift", quality="masterwork"))
        self.assertEqual(self.channels(), {"state:fall_guard": (2, 10 * MINUTE)})
        self.assertNotIn("fall_reduced", fall([4]))
        first = fall([4, 2, 3], cause="fall")
        self.assertEqual((first["damage"], first["fall_reduced"]), (4, 5))
        self.assertEqual(fall([4], cause="fall")["damage"], 9)
        self.tx("use_item", lot=self.dose("consumable.windlift"))
        self.assertEqual(fall([1, 6, 6], cause="fall")["damage"], 0)

    def test_placed_effects_hold_their_numbers_place_and_lifetime(self):
        PLACED = {
            "consumable.frost_patch": (MINUTE, dict(radius_m=2, dc=14), 10), "consumable.smoke_veil": (MINUTE, dict(radius_m=2), 10),
            "consumable.winter_seed": (10 * MINUTE, dict(radius_m=5, depth_cm=30), 15), "consumable.firebreak": (MINUTE, dict(length_m=3), None),
            "consumable.ice_bridge": (10 * MINUTE, dict(length_m=3, width_m=1, capacity_kg=100), None),
            "consumable.still_dust": (10 * MINUTE, dict(radius_m=1), None), "consumable.worldshade": (HOUR, dict(radius_m=15), None),
            "consumable.resin_patch": (2 * HOUR, {}, None), "consumable.verdant_refuge": (DAY, dict(shelters=4), None)}
        for key, (seconds, place, reach) in PLACED.items():
            with self.subTest(key=key):
                distance = {} if reach is None else {"distance_m": reach}
                if reach:
                    self.refused("allowed range", self.scene, key, at="Here", distance_m=reach + 1)
                if cm.CONSUMABLE_PROGRAMS[key]["scene"]["needs"]:
                    self.refused("the DM confirms exactly", self.scene, key, at="Here", confirmed=[], **distance)
                start = k.state(self.db)["seconds"]
                out = self.scene(key, quality="masterwork", at="By the well", safe=True, **distance)
                self.assertEqual(k.state(self.db)["seconds"] - start, 600 if key == "consumable.verdant_refuge" else 0)
                self.assertEqual(out, dict(effect_id=out["effect_id"], feature=out["feature"], seconds=seconds * 3 // 2, **place))
                [seen] = professions.item_states(self.db, "pc")
                self.assertEqual((seen["at"], seen["effect_on"]), ("By the well", "this place"))
                portable.validate(self.db)
                self.advance(seconds * 3 // 2)
                self.assertEqual(self.db.execute("SELECT count(*) FROM feature").fetchone()[0], 0)
        with self.assertRaisesRegex(ValueError, "DM adjudication required"):
            self.tx("use_item", lot=self.dose("consumable.smoke_veil"), scene={})
        self.refused("DM scene adjudication required", self.tx, "use_item", lot=self.dose("consumable.smoke_veil"))
        out = self.scene("consumable.worldshade", at="The altar")
        self.dm("remove_object", feature=out["feature"], reason="The source is smashed")
        self.assertEqual(self.channels(), {})
        self.make("away")
        self.document("away", lambda a: a.update(place=ref("fixture.place-b")))
        self.scene("consumable.still_dust", at="The lamp")
        self.assertEqual((len(professions.item_states(self.db, "pc")), professions.item_states(self.db, "away")), (1, []))
        self.assertEqual([x["label"] for x in k.context(self.db, {"scope": "fixture.place", "viewer": "pc"})["features"]], ["The lamp"])

    def test_the_ice_trips_whoever_fails_the_authored_check(self):
        self.make("npc")
        ice = self.scene("consumable.frost_patch", at="The ford", distance_m=3)["feature"]
        cross = lambda who, face: self.dm("cross_ground", [face], who, feature=ice, reason="At a run")
        self.assertEqual([cross("npc", 14)[x] for x in ("crossed", "prone")], [True, False])
        self.assertTrue(cross("npc", 13)["prone"])
        self.assertTrue(cross("pc", 2)["prone"])
        self.assertEqual([tuple(r) for r in self.db.execute("SELECT target,source,kind FROM condition_instance")], [("npc", "pc", "prone")])
        shade = self.scene("consumable.still_dust", at="Lamp")["feature"]
        self.refused("no slippery ground", self.dm, "cross_ground", (), "npc", feature=shade, reason="x")
        portable.validate(self.db)

    def test_a_force_barrier_breaks_and_a_stone_seal_reinforces(self):
        wall = self.scene("consumable.force_cell", at="The doorway", distance_m=10, quality="masterwork")
        self.assertEqual((wall["hp"], wall["width_m"], wall["seconds"]), (18, 1, MINUTE))    # quality scales the barrier, not its time
        wall = self.scene("consumable.force_cell", at="The stair", distance_m=0)
        self.assertEqual(wall["hp"], 12)
        self.document("pc", lambda a: a["modifiers"].update({"fixture": {"STR": 9}}))
        skill = encounter.WEAPON_SKILLS[k.lookup(self.db, "weapon.mace")["data"]["profile"]["skill"]]
        self.give("pc", "weapon.mace", "blade")
        self.tx("move_item", lot="blade", location="right", count=1)
        strike = lambda feature, face: self.dm("strike_feature", [face], "pc", feature=feature, hit={"automatic": "Still"}, reason="Hack",
                                               weapon=ref("weapon.mace"), skill=skill, attribute="STR")
        first = strike(wall["feature"], 1)
        self.assertEqual(first["destroyed"], False)
        while not strike(wall["feature"], 6)["destroyed"]:
            first["damage"] += 6
        self.assertLess(first["damage"], 12)
        self.assertIsNone(self.db.execute("SELECT 1 FROM effect WHERE id=?", (wall["effect_id"],)).fetchone())
        stone = self.dm("introduce_object", place="fixture.place", label="Bridge pier", object="surface", material="stone", hp=100, dr=1)["feature"]
        plain = strike(stone, 4)["damage"]
        self.refused("name the existing object", self.scene, "consumable.monolith_seal", at="Pier", safe=True)
        out = self.scene("consumable.monolith_seal", at="Pier", feature=stone, safe=True)
        self.assertEqual((out["structural_dr"], out["seconds"]), (5, DAY))
        self.assertEqual(strike(stone, 4)["damage"], plain - 5)
        portable.validate(self.db)
        self.dm("remove_object", feature=stone, reason="Collapsed")
        self.assertIsNone(self.db.execute("SELECT 1 FROM effect WHERE id=?", (out["effect_id"],)).fetchone())

    def test_incense_helps_everyone_near_it_and_nobody_who_has_left(self):
        self.make("npc")
        out = self.scene("consumable.sanctuary_incense", at="The brazier")
        self.assertEqual((out["radius_m"], out["seconds"]), (3, 10 * MINUTE))
        resist = lambda who, **kw: self.dm("character_check", (10,), who, attribute="SPI", skill="Spiritual Attunement", modifier=0, dc=5, stakes="Dread",
                                           context="resistance", circumstances="Fear within 3 m", **kw)["total"]
        for who in ("npc", "pc"):
            self.assertEqual(resist(who, effects=[out["effect_id"]]) - resist(who), 2)
        self.document("pc", lambda a: a.update(place=ref("fixture.place-b")))
        self.refused("the source is not here", resist, "pc", effects=[out["effect_id"]])
        portable.validate(self.db)

    def test_chalk_makes_ten_marks_one_at_a_time(self):
        self.give("pc", "consumable.track_chalk", "sticks", count=2)
        mark = lambda lot, at: self.dm("use_item", (), "pc", lot=lot, scene=dict(basis="Trail", confirmed=[], at=at))
        self.refused("separate one stick", mark, "sticks", "Oak")
        self.tx("move_item", lot="sticks", count=1, location="pouch", new_lot="stick")
        left = [mark("stick", f"Tree {n}")["marks_left"] for n in range(10)]
        self.assertEqual(left, list(range(9, -1, -1)))
        self.assertEqual(self.held("pc", "consumable.track_chalk"), q.SCALE)
        self.advance(30 * DAY)
        seen = professions.item_states(self.db, "pc")
        self.assertEqual({x["at"] for x in seen}, {f"Tree {n}" for n in range(10)})
        portable.validate(self.db)
        self.dm("remove_object", feature=seen[0]["feature"], reason="Washed off")
        self.assertEqual(len(professions.item_states(self.db, "pc")), 9)

    def test_signals_and_simple_treatments_report_their_authored_reach(self):
        USES = {"consumable.flash_bead": dict(visible_m=100, seconds=6), "consumable.storm_beacon": dict(audible_m=1000, seconds=6),
                "consumable.sound_bead": dict(audible_m=20, seconds=6, sound="two horn calls"), "consumable.clear_ink": {},
                "consumable.seed_surge": dict(radius_m=2, growth_days=1), "consumable.water_clear": dict(volume_ml=2000)}
        for key, terms in USES.items():
            with self.subTest(key=key):
                sound = {"imprint": "two horn calls"} if key == "consumable.sound_bead" else {}
                self.assertEqual(self.scene(key, at="Here", **sound), dict(terms, at="Here"))
                self.assertEqual(self.held("pc", key), 0)
        self.assertEqual(self.scene("consumable.water_clear", at="Cask", quality="masterwork")["volume_ml"], 3000)
        self.refused("no maker's record", self.scene, "consumable.sound_bead", at="Here")
        self.assertEqual(self.channels(), {})

    def test_arcane_step_stays_within_ten_metres_of_a_clear_point(self):
        self.assertEqual(self.scene("consumable.arcane_step", distance_m=10), {"teleported_m": 10})
        self.refused("allowed range", self.scene, "consumable.arcane_step", distance_m=11)
        self.refused("no anti-teleport ward", self.scene, "consumable.arcane_step", distance_m=5, confirmed=["the point is visible and unoccupied"])

    def test_field_clot_stabilizes_and_stops_external_bleeding_without_healing(self):
        self.make("npc")
        wound = self.hurt("npc", "hemorrhage")
        self.document("npc", lambda a: (a["resources"].update(hp=0), encounter.set_life(self.db, "npc", a, "dying")))
        clot = lambda faces, **kw: self.scene("consumable.field_clot", faces, patient="npc", dc=15, binary="threshold", **kw)
        base = c.derived(self.db, c.load(self.db, "pc"))["effective"]["INT"] + encounter.rank(c.load(self.db, "pc"), "Medicine")
        self.assertEqual(clot([14 - base], injury_id=wound), {"stabilized": True, "bleeding_controlled": True})   # +1 reaches 15
        npc = c.load(self.db, "npc")
        self.assertEqual((npc["life"], npc["resources"]["hp"], npc["injuries"]), ("stable", 0, []))
        self.refused("name the bleeding", clot, [])
        wound = self.hurt("npc", "hemorrhage")
        self.assertEqual(clot([13 - base], injury_id=wound), {"stabilized": False, "bleeding_controlled": False})
        self.assertEqual(self.held("pc", "consumable.field_clot"), q.SCALE)     # only the refused dose is left
        self.refused("does not suit", clot, [], injury_id=self.hurt("npc", "structural"))
        portable.validate(self.db)

    def test_renewal_salve_and_regrowth_elixir_treat_one_named_injury(self):
        self.strong()
        self.hp("npc", 5)
        bone, limb = self.hurt("npc", "structural"), self.hurt("npc", "catastrophic")
        self.refused("does not suit", self.scene, "consumable.renewal_salve", patient="npc", injury_id=limb, safe=True)
        self.refused("safe nonstrenuous", self.scene, "consumable.renewal_salve", patient="npc", injury_id=bone)
        start = k.state(self.db)["seconds"]
        out = self.scene("consumable.renewal_salve", [5], patient="npc", injury_id=bone, safe=True, quality="masterwork")
        self.assertEqual((out, k.state(self.db)["seconds"] - start), ({"repaired": bone, "healed": 7}, HOUR))
        self.scene("consumable.regrowth_elixir", [1] * 6, patient="npc", injury_id=limb)
        portable.validate(self.db)
        self.advance(DAY - 1)
        self.assertEqual((self.hp("npc"), len(c.load(self.db, "npc")["injuries"])), (12, 1))
        self.advance(1)
        self.assertEqual((self.hp("npc"), c.load(self.db, "npc")["injuries"]), (24, []))
        self.scene("consumable.regrowth_elixir", [1] * 6, patient="npc")
        self.document("npc", lambda a: (a["resources"].update(hp=0), encounter.set_life(self.db, "npc", a, "dead")))
        self.advance(DAY)
        self.assertEqual((self.hp("npc"), c.load(self.db, "npc")["life"]), (0, "dead"))

    def test_cleansing_draught_rolls_its_makers_skill_once(self):
        venom = dict(id="v1", source=ref("creature.x"), count=1, sides=6, harm=HARM, applied=0)
        drink = lambda face, **kw: self.scene("consumable.cleansing_draught", [face], imprint=5, toxin="Adder bite", dc=15, **kw)
        self.assertEqual(drink(9)["ended"], False)
        self.assertEqual(drink(10), {"ended": True, "toxin": "Adder bite"})
        self.refused("not in this body", drink, 10, venom="v2")
        actor = c.load(self.db, "pc")
        actor["delayed"] = [venom]
        professions.scene_use(self.db, actor, "pc", dict(entry=ref("consumable.cleansing_draught"), lot="x", count=1, imprint=5),
                              cm.CONSUMABLE_PROGRAMS["consumable.cleansing_draught"],
                              dict(basis="b", confirmed=["the toxin is identified and mundane"], toxin="Adder", dc=15, venom="v1"), False, 100,
                              encounter.Rolls(Faces([10])))
        self.assertNotIn("delayed", actor)

    def test_a_venom_veil_acts_on_the_first_damaging_hit_only(self):
        self.strong()
        self.give("pc", "weapon.dagger", "blade")
        self.tx("move_item", lot="blade", location="right", count=1)
        skill = encounter.WEAPON_SKILLS[k.lookup(self.db, "weapon.dagger")["data"]["profile"]["skill"]]
        hit = lambda faces, modifier=20: self.dm("attack", faces, "pc", target="npc", reason="Cut", weapon=ref("weapon.dagger"), skill=skill, attribute="STR", modifier=modifier,
                                    advantage=False, disadvantage=False, harm=dict(HARM, lethal=False))
        out = self.scene("consumable.venom_veil", weapon="blade")
        self.assertEqual(out, {"coated": "blade", "until": k.state(self.db)["seconds"] + 10 * MINUTE})
        portable.validate(self.db)
        self.assertNotIn("coating", hit([1], -50))                                 # a miss keeps the coat
        self.assertEqual(hit([15, 4, 2])["coating"], {"affected": True, "resisted": False})
        self.assertNotIn("coat", eq.lot(c.load(self.db, "pc"), "blade"))
        self.assertNotIn("coating", hit([15, 4]))
        look = lambda faces: self.dm("character_check", faces, "npc", attribute="INT", skill="Investigation", modifier=0, dc=5, stakes="Look", sight="other")["total"]
        self.assertEqual(look([19, 2]), look([2]))                               # one visual check at disadvantage, then none
        self.scene("consumable.venom_veil", weapon="blade")
        self.assertEqual(hit([15, 4, 19])["coating"], {"affected": False, "resisted": True})
        self.scene("consumable.venom_veil", weapon="blade")
        self.advance(10 * MINUTE + 1)
        self.assertEqual(hit([15, 4])["coating"], {"expired": True})

    def test_a_makers_choice_and_skill_travel_with_the_dose_through_a_restore(self):
        for recipe, choice, stored in (("alchemy.farstep", "fixture.place", "fixture.place"), ("alchemy.ward_break", None, None)):
            with self.subTest(recipe=recipe):
                who = recipe[8:]
                self.make(who)
                self.document(who, lambda a: a["modifiers"].update({"fixture": {"INT": 6, "SPI": 12}}))
                self.document(who, lambda a: a["resources"].update(mp=c.derived(self.db, a)["maxima"]["mp"]))
                shops.helpers.prod_tests.Manufacturing.stock(self, who, ref(recipe))
                self.tx("learn_recipe", actor=who, recipe=ref(recipe), source="Synthetic")
                facility = k.lookup(self.db, recipe)["data"]["facility"]
                start = dict(actor=who, project="p", recipe=ref(recipe), quality="standard", batch=1, station="fixture.workshop." + facility)
                bad = [{"imprint": "fixture.place-b"}, {"imprint": "nowhere"}, {}] if choice else [{"imprint": "x"}]
                for wrong in bad:
                    with self.assertRaises(ValueError):
                        self.tx("start_project", **start, **wrong)
                begun = self.tx("start_project", **start, **({"imprint": choice} if choice else {}))
                self.tx("work_project", actor=who, project="p", seconds=begun["required_seconds"])
                self.tx("finish_project", actor=who, project="p", faces=[20])
                made = eq.lot(c.load(self.db, who), "output/p/0")["imprint"]
                sheet = c.load(self.db, who)
                self.assertEqual(made, stored or c.derived(self.db, sheet)["effective"]["INT"] + encounter.rank(sheet, "Alchemy"))
        self.scene("consumable.force_cell", at="Gate", distance_m=1)
        with tempfile.TemporaryDirectory() as tmp:
            receipt = portable.export(self.db, Path(tmp) / "s.zip")
            portable.verified_restore(Path(tmp) / "s.zip", Path(tmp) / "s", receipt["sha256"])
            with closing(k.connect(Path(tmp) / "s/state.sqlite")) as again:
                self.assertEqual([tuple(r) for r in again.execute("SELECT * FROM feature")], [tuple(r) for r in self.db.execute("SELECT * FROM feature")])
        for tamper in ("UPDATE feature SET hp_max=500", "UPDATE feature SET terms='{\"width_m\":9}'", "UPDATE feature SET place='nowhere'",
                       "UPDATE effect SET power=99", "UPDATE feature SET owner=NULL", "DELETE FROM feature"):
            with self.subTest(tamper=tamper):
                self.db.execute("SAVEPOINT t")
                self.db.execute(tamper)
                with self.assertRaises(ValueError):
                    features.audit(self.db)
                self.db.execute("ROLLBACK TO t")
                self.db.execute("RELEASE t")


class WardBreak(magic.AntiMagic):
    for _name in [n for n in dir(magic.AntiMagic) if n.startswith("test_")]:
        locals()[_name] = None
    del _name

    def test_ward_break_contests_a_low_tier_spell_with_its_makers_skill(self):
        root = shops.helpers.prod_tests.ROOT
        eq.import_equipment(self.db, root / "review/Caldris-Equipment-Materials-v0.1.zip")
        ci.import_production(self.db, root / "review/Caldris-Final-Catalogue-Additions-v0.1.zip")
        effect = self.setup_dispel()
        basis = self.db.execute("SELECT * FROM effect_basis WHERE effect=?", (effect,)).fetchone()
        defense = sum(basis[x] for x in ("attribute", "proficiency", "affinity", "modifier"))
        actor = c.load(self.db, "arc")
        actor["gear"].append(dict(entry=ref("consumable.ward_break"), lot="wash", count=3, imprint=defense))
        actor["carried_g"] = eq.mass(self.db, actor)
        encounter.save(self.db, "arc", actor)
        needs = cm.CONSUMABLE_PROGRAMS["consumable.ward_break"]["scene"]["needs"]
        wash = lambda faces, target=effect: self.dm(dict(op="use_item", actor="arc", lot="wash", public=True,
                                                         scene=dict(basis="Seen", confirmed=needs, effect=target)), faces)["dispelled"]
        with self.assertRaisesRegex(ValueError, "tier I or II"):
            wash([], "nothing")
        self.assertFalse(wash([10, 10]))                                         # a tie keeps the spell
        self.assertTrue(wash([11, 10]))
        self.assertIsNone(self.db.execute("SELECT 1 FROM effect WHERE id=?", (effect,)).fetchone())
        self.assertEqual(eq.lot(c.load(self.db, "arc"), "wash")["count"], 1)


class Shops(shops.RealModeShops):
    for _name in [n for n in dir(shops.RealModeShops) if n.startswith("test_")]:
        locals()[_name] = None
    del _name

    def test_stocked_doses_state_their_maker_and_farstep_reaches_its_anchor(self):
        self.dm(self.sheet())
        anchor = self.db.execute("SELECT id FROM canon WHERE kind='place' AND id!=? ORDER BY id", (self.pc["place"]["id"],)).fetchone()[0]
        line = lambda key, **kw: dict(entry=ref(key), lot=key[11:], count=1, **kw)
        for bad in (line("consumable.farstep"), line("consumable.farstep", imprint="nowhere"), line("consumable.ward_break", imprint=99),
                    line("consumable.smoke_veil", imprint="x"), dict(entry=ref("weapon.dagger"), lot="d", count=1, imprint="x")):
            with self.subTest(line=bad), self.assertRaises(ValueError):
                self.dm(self.stock(bad))
        self.dm(self.stock(line("consumable.farstep", imprint=anchor), line("consumable.ward_break", imprint=4)))
        self.dm(dict(op="transfer_item", actor=self.who, target="pc", lot="farstep", new_lot="far", count=1, public=False))
        needs = cm.CONSUMABLE_PROGRAMS["consumable.farstep"]["scene"]["needs"]
        use = lambda distance: self.dm(dict(op="use_item", actor="pc", lot="far", public=True, scene=dict(basis="Prepared", confirmed=needs, distance_m=distance)))
        with self.assertRaises(ValueError):
            use(1001)
        use(1000)
        pc = c.load(self.db, "pc")
        self.assertEqual((pc["place"]["id"], pc["gear"]), (anchor, []))
        portable.validate(self.db)


if __name__ == "__main__":
    unittest.main()
