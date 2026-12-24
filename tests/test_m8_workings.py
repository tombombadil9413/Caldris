"""M8 section 7: every remaining catalogue spell cast at each mastery, on disposable synthetic saves."""
import json
import re

import test_m8_enchanting as m8
import test_m8_workshops as shops
from engine import catalogue_map as cm, characters as c, encounter as e, equipment as eq, features, kernel as k, portable, scope, world
from engine import workings as w

ref = m8.ref
HARM = m8.HARM
CATALOGUE = m8.ROOT / "dm/Caldris-v0.2.zip"
UNITS = (0, 20 * 3600, 60 * 3600)


class Works(m8.Base):
    """A caster who knows one spell at a chosen mastery, a companion and a place they share."""

    def ready(self, key, level=0, foe=None, stats=None, **kw):
        self.key, self.level = key, level
        for (old,) in self.db.execute("select id from effect where instr(id,':')=0").fetchall(): e.stop_effect(self.db, old)
        entry = c.record(self.db, ref(key), {"spell"})
        for name in ("pc", "foe"):           # pools never above the maximum of the next sheet
            if self.db.execute("select 1 from actor where id=?", (name,)).fetchone():
                actor = self.worker(name)
                actor["resources"].update({n: int(n == "hp") for n in actor["resources"]})
                actor.update(aptitude="Kindled", affinities=["Arcane"])
                e.save(self.db, name, actor)
        self.person("pc", stats={"INT": max(5, entry["int_gate"]), "SPI": 3, "VIT": 2} | (stats or {}), spells=[ref(key), *kw.pop("also", [])], mastery={key: UNITS[level]},
                    affinities=kw.pop("affinities", entry["currents"]), **kw)
        self.person("foe", **(foe or {}))
        self.fill()
        return entry

    def fill(self, *who):
        for name in who or ("pc", "foe"):
            actor = self.worker(name)
            actor["resources"].update({n: v for n, v in c.derived(self.db, actor)["maxima"].items() if v is not None})
            e.save(self.db, name, actor)

    def terms(self, key=None, level=None):
        prog = dict(cm.spell_program(ref(key or self.key), c.record(self.db, ref(key or self.key), {"spell"})))
        for stage in ("refined", "mastered")[:self.level if level is None else level]: prog.update(prog.get("stages", {}).get(stage, {}))
        return prog

    def work(self, scene, faces=(), actor="pc", **kw):
        prog = self.terms()
        spec = dict(spell=ref(self.key), distance_m=0, requirements=prog["requirements"], vitality=False, scene=scene, **kw)
        if "ritual" not in prog: return self.dm("cast", faces, actor=actor, public=True, **spec)
        out = self.dm("ritual", faces, actor=actor, step="begin", cast=spec, attested=prog["ritual"]["attested"], seconds=prog["ritual"]["seconds"], public=True)
        self.assertEqual(out.get("ritual"), "completed", out)
        return out["cast"]

    def step(self, action, faces=(), **kw):
        return self.dm("use_working", faces, action=action, reason="Synthetic moment", public=True, **kw)

    def end(self, out):
        if "effect_id" in out:
            self.assertTrue(self.rows("id='%s'" % out["effect_id"]))
            self.step("end", effect=out["effect_id"])
        self.assertEqual(self.rows(), [])
        self.assertEqual(self.db.execute("select count(*) from feature where origin='spell'").fetchone()[0], 0)

    def every(self, keys, scene, check=lambda out, t: None, **setup):
        """Cast each spell at Learned, Refined and Mastered; the numbers, the payment, the duration and the checkpoint hold."""
        for key in keys:
            for level in range(3):
                with self.subTest(key=key, level=level):
                    entry = self.ready(key, level, **setup)
                    t = w.resolve(w.WORKS[key], level, 3)
                    self.refused("frames|scene|ritual activity", self.dm, "cast", actor="pc", target="pc", spell=ref(key), distance_m=0, requirements=self.terms()["requirements"], vitality=False, public=True)
                    before = k.state(self.db)["seconds"]
                    out = self.work(scene(t) if callable(scene) else scene)
                    self.assertTrue(out["applied"])
                    self.assertEqual(out["payment"]["mp"], max(1, entry["mp"] - 1) if entry["mp"] else 0)
                    for name, v in w.shown(t).items():
                        if v is not None and v is not False and name != "dc": self.assertEqual(out[name], v)
                    if "effect_id" in out:
                        due = self.db.execute("select due from scheduled where id=?", (out["effect_id"],)).fetchone()[0]
                        spent = self.terms().get("ritual", {}).get("seconds", 0)
                        self.assertEqual(due - before - spent, self.terms()["effect"]["seconds"])
                        self.assertEqual(self.rows("id='%s'" % out["effect_id"])[0]["concentration"], int(entry["concentration"]))
                    check(out, t)
                    if level == 2: self.round_trip()
                    self.end(out)


class Table(Works):
    def test_the_table_is_the_authored_catalogue(self):
        rows = {r[0]: json.loads(r[1])["data"] for r in self.db.execute("select id,body from content where kind='spell'") if not r[0].startswith("fixture")}
        rows = {key: data for key, data in rows.items() if "authored" in data}
        self.assertEqual(len(rows), 320)
        self.assertEqual(set(w.PINS), set(w.WORKS))
        for key, data in rows.items():
            self.assertTrue(cm.spell_program(ref(key), data), key)
        words = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "ii": 2, "iii": 3, "ten": 10}
        for key, spec in w.WORKS.items():
            row = rows[key]["authored"]
            text = " ".join(str(row.get(n, "")) for n in ("effect", "refined", "mastered", "limitations", "range_m", "duration", "casting_time", "spi_scaling", "defense", "target")).lower()
            said = {float(n.replace(",", "")) for n in re.findall(r"\d+(?:,\d{3})*(?:\.\d+)?", text)} | {float(v) for n, v in words.items() if re.search(r"\b%s\b" % n, text)}
            said |= {1.0, 0.0}
            for level in range(3):
                for name, v in w.resolve(spec, level, 0).items():
                    if type(v) is not int or name in ("sections", "hit"): continue
                    near = {float(v) / s for s in (1, 10, 60, 100, 1000, 3600, 10000, 86400, 1e6)}
                    steps = {a * b for a in said for b in (1, 2)} | {a + b for a in said for b in said}
                    with self.subTest(key=key, level=level, term=name): self.assertTrue(near & steps, (name, v, text))

    def test_a_refusal_says_what_the_spell_needs(self):
        for key in w.WORKS:
            for level in range(3):
                said = w.ask(key, level)
                self.assertTrue(said.startswith("scene {") and "%" not in said and "None" not in said, (key, said))
        self.ready("flame.kindle", 2)
        cast = dict(actor="pc", target="pc", spell=ref("flame.kindle"), distance_m=0, vitality=False, public=True)
        self.refused("up to 2 more subjects", self.dm, "cast", requirements=self.terms()["requirements"], **cast)
        self.refused("needs exactly .*authored target and limitations satisfied", self.dm, "cast", requirements=[], **cast)

    def test_a_changed_row_is_refused(self):
        data = c.record(self.db, ref("arcane.alarm"), {"spell"})
        with self.assertRaisesRegex(ValueError, "mapping review"):
            w.program(ref("arcane.alarm"), dict(data, authored=dict(data["authored"], effect="Something else")))
        self.ready("arcane.alarm")
        scene = dict(at="The gate")
        full = self.terms()["requirements"]
        self.refused("adjudication", self.tx, "cast", spell=ref("arcane.alarm"), distance_m=0, requirements=full, vitality=False, scene=scene)
        self.refused("ritual activity", self.dm, "cast", actor="pc", spell=ref("arcane.alarm"), distance_m=0, requirements=full, vitality=False, public=True, scene=scene)


class Moments(Works):
    def test_instant_workings(self):
        self.every(["arcane.identify", "arcane.ley_survey", "flame.cauterizing_spark", "flame.glassworks", "flame.heat_sink", "flame.kindle", "flame.quench",
                    "flame.smelt", "frost.condense", "frost.deep_freeze", "frost.thaw", "hybrid.controlled_burn", "radiance.cleanse_object",
                    "stone.citadel_raising", "stone.earthen_ramp", "stone.mason_s_touch", "stone.metal_weave", "stone.mountain_passage", "stone.ore_appraisal",
                    "stone.repair_masonry", "storm.leap", "storm.sonic_probe", "storm.whisper", "storm.wind_compass", "verdance.herbal_insight",
                    "verdance.living_bridge", "verdance.orchard_bloom", "verdance.pollinate", "verdance.sprout"], dict(at="The synthetic subject"),
                   lambda out, t: self.assertEqual((out["affected"], self.rows()), (["The synthetic subject"], [])))
        self.ready("flame.kindle", 1)
        self.refused("more subjects", self.work, dict(at="A lamp", also=["A torch"]))
        self.ready("flame.kindle", 2)
        self.assertEqual(self.work(dict(at="A lamp", also=["A torch", "A brazier"]))["affected"], ["A lamp", "A torch", "A brazier"])
        self.ready("storm.leap", 1)
        self.refused("willing", self.work, dict(at="The gap", target="foe", willing=False))
        self.work(dict(at="The gap", target="foe", willing=True))

    def test_vector_gate_and_blink_as_reactions(self):
        self.every(["hybrid.vector_gate"], dict(at="The falling beam"))
        self.every(["arcane.blink"], lambda t: dict(at="The far ledge", metres=t["metres"]), lambda out, t: self.assertEqual(out["moved_m"], t["metres"]))
        self.ready("arcane.blink", 1)
        self.refused("only a master", self.work, dict(at="The ledge", metres=5, reaction=True))
        self.refused("integer|range|number", self.work, dict(at="The ledge", metres=16))
        self.ready("arcane.blink", 2)
        self.assertEqual(self.work(dict(at="The ledge", metres=15, reaction=True))["moved_m"], 15)


class Held(Works):
    def test_personal_and_object_workings(self):
        self.every(["arcane.force_disk", "arcane.mage_hand", "arcane.telekinesis", "flame.forgehand", "frost.chill", "frost.preserve", "frost.shape_water",
                    "frost.water_dominion", "hybrid.bound_furnace", "hybrid.floating_platform", "hybrid.magma_channel", "hybrid.sterile_hearth", "hybrid.suspended_masonry",
                    "hybrid.thermal_exchange", "hybrid.twilight_lantern", "radiance.guiding_light", "radiance.light", "radiance.sanitary_seal",
                    "radiance.spirit_lantern", "stone.metal_bend", "stone.shape_earth", "storm.dry", "storm.wind_sail", "verdance.graft"],
                   dict(at="The synthetic subject"), lambda out, t: self.assertEqual(out["subject"], "The synthetic subject"))

    def test_workings_on_the_caster_alone(self):
        self.every(["arcane.comprehend_script", "storm.voice_carry", "umbra.disguise_self", "umbra.revelation_of_shadows"], {},
                   lambda out, t: self.assertEqual(out["on"], ["pc"]))

    def test_workings_on_the_willing(self):
        both = lambda t: dict(targets=[dict(target=n, willing=True) for n in ("foe", "pc")[:t.get("count", 1)]])
        self.every(["frost.breathe_water", "hybrid.preservation_ward", "hybrid.the_unseen_procession", "storm.air_passage", "storm.breath_of_air",
                    "umbra.deep_veil", "umbra.dreamweave", "umbra.invisibility"], both, lambda out, t: self.assertEqual(len(self.rows()), len(out["on"])))
        self.ready("umbra.invisibility")
        self.refused("must be willing", self.work, dict(targets=[dict(target="foe", willing=False)]))
        self.refused("from one to 1", self.work, both(dict(count=2)))
        self.work(dict(targets=[dict(target="pc", willing=True)]))
        self.assertEqual(self.rows()[0]["channel"], "state:invisible")

    def test_flight_carries_its_caster_and_then_a_companion(self):
        for level, who, scene in ((0, "pc", {}), (1, "foe", dict(targets=[dict(target="foe", willing=True)])), (2, "foe", dict(targets=[dict(target="foe", willing=True)]))):
            self.ready("storm.flight", level)
            out = self.work(scene)
            self.assertEqual([(r["target"], r["channel"], r["power"]) for r in self.rows()], [(who, "state:flight", 13)])
            self.round_trip(); self.end(out)

    def test_scopes_reach_their_checks(self):
        for key, scene, claim, skill, attribute, kw in (
                ("verdance.graft", dict(at="The scions"), "graft", "Survival", "INT", {}),
                ("hybrid.sterile_hearth", dict(at="The tools"), "sterile_preparation", "Medicine", "INT", {}),
                ("hybrid.the_unseen_procession", dict(targets=[dict(target="pc", willing=True)]), "group_concealment", "Stealth", "AGI", {}),
                ("radiance.circle_of_sanctuary", dict(at="The circle"), "supernatural_ward", "Endurance", "SPI", dict(context="resistance", circumstances="A dread cry")),
                ("radiance.hallowed_refuge", dict(at="The refuge"), "supernatural_ward", "Endurance", "SPI", dict(context="resistance", circumstances="A dread cry")),
                ("hybrid.sanctuary_of_renewal", dict(at="The sanctuary"), "clinical_recovery", "Medicine", "INT", {}),
                ("verdance.harvest_covenant", dict(at="The fields"), "cultivation", "Survival", "INT", {})):
            with self.subTest(key=key):
                self.ready(key)
                plain = self.check(skill=skill, attribute=attribute, **kw)
                out = self.work(scene)
                power = self.rows()[0]["power"]
                self.assertEqual(self.rows()[0]["channel"], "check:" + claim)
                self.assertEqual(self.check(skill=skill, attribute=attribute, effects=[out["effect_id"]], **kw) - plain, power)




PLACE = "fixture.place"


class Ground(Works):
    def feature(self, out):
        return self.db.execute("select * from feature where id=?", (out["effect_id"],)).fetchone()

    def test_workings_fixed_at_a_place(self):
        self.every(["arcane.alarm", "arcane.anchor_point", "flame.ashen_boundary", "flame.ember_trail", "flame.firebreak", "flame.furnace_heart", "flame.smoke_vent",
                    "flame.thermal_lens", "flame.thermal_refuge", "flame.thermal_sanctuary", "frost.fog_veil", "frost.freeze_lock", "frost.glacial_harbor",
                    "frost.ice_bridge", "frost.ice_hook", "frost.mistform_screen", "frost.rime_slick", "frost.waterway", "frost.whiteout", "frost.winter_citadel"],
                   dict(at="The marked ground"), self.shown)

    def test_hybrid_workings_fixed_at_a_place(self):
        self.every(["hybrid.clear_air_ward", "hybrid.false_footsteps", "hybrid.forge_of_embers", "hybrid.ghost_mist", "hybrid.grand_masquerade", "hybrid.hidden_masonry",
                    "hybrid.living_foundations", "hybrid.living_instrument", "hybrid.mirage_ember", "hybrid.phantom_sentinel", "hybrid.restorative_garden",
                    "hybrid.sanctified_threshold", "hybrid.sanctuary_of_renewal", "hybrid.sealed_memory_theater", "hybrid.signal_of_dawn",
                    "hybrid.suspended_citadel", "hybrid.veil_of_mercy", "hybrid.wintering"], dict(at="The marked ground"), self.shown)

    def test_lights_earth_and_wind_fixed_at_a_place(self):
        self.every(["radiance.beacon", "radiance.circle_of_sanctuary", "radiance.consecrated_bastion", "radiance.glimmer_trace", "radiance.hallowed_refuge",
                    "radiance.light_of_witness", "stone.dust_screen", "stone.fortify_structure", "stone.mineral_filter", "stone.stone_brace", "stone.tunnel",
                    "storm.great_wind_road", "storm.silence", "storm.storm_shelter", "storm.vacuum_pocket", "storm.weather_turn", "storm.wind_wall"],
                   dict(at="The marked ground"), self.shown)

    def test_shadows_and_growth_fixed_at_a_place(self):
        self.every(["umbra.city_of_phantoms", "umbra.eclipse", "umbra.false_image", "umbra.false_trail", "umbra.hall_of_reflections", "umbra.moving_mirage",
                    "umbra.night_without_stars", "umbra.phantom_legion", "umbra.shade", "umbra.shade_mark", "umbra.shadow_screen", "umbra.unseen_sanctuary",
                    "verdance.briar_maze", "verdance.forest_awakening", "verdance.harvest_covenant", "verdance.living_ladder"], dict(at="The marked ground"), self.shown)

    def shown(self, out, t):
        f = self.feature(out)
        self.assertEqual((f["label"], f["origin"], f["source"], f["place"]), ("The marked ground", "spell", self.key, PLACE))
        terms = json.loads(f["terms"])
        self.assertEqual({n: terms[n] for n in ("level", "spi")}, dict(level=self.level, spi=3))

    def test_a_recast_replaces_and_a_master_marks_several_subjects(self):
        self.ready("arcane.anchor_point", 2)
        first = self.work(dict(at="Hearth", also=["Well", "Gate"]))
        self.assertEqual(len(self.rows()), 3)
        self.fill()
        self.work(dict(at="Hearth"))
        self.assertEqual([r["id"] for r in self.rows("id='%s'" % first["effect_id"])], [])
        self.round_trip()

    def test_an_opposed_threshold(self):
        self.ready("hybrid.sanctified_threshold")
        out = self.work(dict(at="The door"))
        self.assertTrue(self.step("oppose", [20, 1], actor="foe", effect=out["effect_id"])["entered"])
        self.refused("already attempted", self.step, "oppose", [20, 1], actor="foe", effect=out["effect_id"])
        self.assertFalse(self.step("oppose", [1, 20], actor="foe", effect=out["effect_id"], circumstance=1)["entered"])
        self.ready("frost.rime_slick")
        out = self.work(dict(at="The ramp"))
        self.refused("opposed", self.step, "oppose", [20, 1], actor="foe", effect=out["effect_id"])

    def test_an_illusion_is_seen_through_against_its_own_strength(self):
        self.ready("umbra.false_image")
        out = self.work(dict(at="The image"))
        self.fill()
        self.assertTrue(self.dm("see_through", [20, 1], actor="foe", feature=out["effect_id"], reason="A close look", public=True)["revealed"])
        self.round_trip()

    def test_the_garden_serves_a_rest_again_and_again(self):
        self.ready("hybrid.restorative_garden")
        out = self.work(dict(at="The garden"))
        for _ in range(2):
            actor = self.worker("foe"); actor["resources"]["hp"] = 1; e.save(self.db, "foe", actor)
            self.dm("rest", [6, 6, 6, 6, 6, 6], actor="foe", seconds=28800, safe=True)
            self.assertGreater(self.worker("foe")["resources"]["hp"], 1)
            self.assertEqual(len(self.rows()), 1)
        self.end(out)

    def test_slow_ground_and_braced_stone_reach_the_rules_that_read_them(self):
        for key in ("verdance.briar_maze", "frost.whiteout"):
            self.ready(key)
            out = self.work(dict(at="The passage"))
            self.assertEqual(features.tangled_metres(self.db, "foe", dict(feature=out["effect_id"], meters=4), 10), 4)
        for key, dr in (("stone.stone_brace", 2), ("stone.fortify_structure", 3), ("hybrid.living_foundations", 2)):
            wall = self.dm("introduce_object", place=PLACE, label="Wall for " + key, object="surface", material="granite", public=False, hp=20, dr=1)["feature"]
            self.ready(key)
            self.work(dict(at="The wall", features=[wall]))
            self.assertEqual(features.reinforcement(self.db, wall), dr)
            self.round_trip()

    def test_wind_shortens_the_road(self):
        from engine.atlas import windy
        self.assertEqual([windy(3000, n) for n in (0, 600, 2000, 9000)], [3000, 2700, 2000, 2000])


class Walls(Works):
    def test_barriers_stand_in_sections_and_fall_with_the_last(self):
        for key in ("arcane.force_barrier", "arcane.force_bastion", "arcane.force_cage", "frost.ice_bastion", "hybrid.glacial_bastion"):
            size = lambda t: dict(at="The breach", **({"length_m": t["length_m"]} if "length_m" in t else {}))
            self.every([key], size, lambda out, t: self.assertEqual((out["section_hp"], out["section_dr"], len(out["sections"])),
                                                                    (t["hp"], t["dr"], t.get("sections") or -(-t["length_m"] // 2))))
        self.ready("arcane.force_barrier")
        out = self.work(dict(at="The breach", length_m=3))
        self.assertEqual(len(out["sections"]), 2)
        for n, part in enumerate(out["sections"]):
            features.destroy(self.db, features.row(self.db, part))
            self.assertEqual(len(self.rows()), 1 - n)

    def test_a_raised_wall_stays(self):
        for level, sections, dr in ((0, 4, 3), (1, 6, 3), (2, 6, 4)):
            self.ready("stone.stone_wall", level)
            out = self.work(dict(at="Wall %d" % level, length_m=2 * sections, material="granite"))
            self.assertEqual((len(out["sections"]), out["section_dr"], self.rows()), (sections, dr, []))
            self.assertEqual({tuple(r) for r in self.db.execute("select hp,dr from feature where id in (%s)" % ",".join("'%s'" % x for x in out["sections"]))}, {(out["section_hp"], dr)})
            self.round_trip()

    def test_guardians_strike_once_a_round(self):
        for key, dice, attack in (("stone.stone_sentinel", 1, 3), ("verdance.ancient_ent", 2, 5)):
            self.every([key], dict(at="The guardian"), lambda out, t: self.assertEqual((out["hp"], out["dr"]), (t["hp"], t["dr"])))
            self.ready(key)
            out = self.work(dict(at="The guardian"))
            before = self.worker("foe")["resources"]["hp"]
            hit = self.step("strike", [19] + [2] * dice + m8.m81.TRAIL, effect=out["effect_id"], target="foe", harm=HARM)
            self.assertEqual(before - self.worker("foe")["resources"]["hp"], hit["damage"])
            self.assertEqual(hit["damage"], 2 * dice)
            self.fill()
            again = self.work(dict(at="Another guardian"))
            self.assertEqual([r["id"] for r in self.rows()], [again["effect_id"]])


class Fields(Works):
    def exposed(self, *who):
        return [dict(target=n, basis="Standing on the ground") for n in who]

    def test_affected_ground(self):
        for key, channel in (("flame.flare", "penalty:sight"), ("stone.gravel_grip", "burden"), ("umbra.terror_field", "condition:terror"),
                             ("verdance.entangling_grove", "condition:restraint"), ("verdance.pollen_screen", "penalty:sight")):
            for level in range(3):
                with self.subTest(key=key, level=level):
                    self.ready(key, level)
                    t = w.resolve(w.WORKS[key], level, 3)
                    miss = self.work(dict(at="The ground", exposed=self.exposed("foe")), [1])
                    self.assertFalse(miss["targets"]["foe"]["hit"])
                    if "effect_id" in miss: self.step("end", effect=miss["effect_id"])
                    self.fill()
                    out = self.work(dict(at="The ground", exposed=self.exposed("foe")), [19])
                    child = self.rows("target='foe'")
                    self.assertEqual([(r["channel"], r["power"]) for r in child], [(channel, t["hp"] if t["power"] == "hp" else t["power"])])
                    self.round_trip()
                    if key == "flame.flare": self.assertNotIn("effect_id", out); continue
                    self.refused("already affected", self.step, "enter", effect=out["effect_id"], exposed=self.exposed("foe"))
                    if key != "verdance.entangling_grove":
                        self.step("leave", effect=out["effect_id"], targets=["foe"])
                        self.assertEqual(self.rows("target='foe'"), [])
                        self.assertEqual(self.step("enter", effect=out["effect_id"], exposed=self.exposed("foe"))["targets"]["foe"], dict(hit=True, rolled=False))
                    self.end(out)

    def test_those_spared_and_the_dread(self):
        self.ready("umbra.terror_field")
        self.refused("more creatures spared|unexpected", self.work, dict(at="The ground", exposed=[], spared=["pc"]))
        self.ready("umbra.terror_field", 1)
        out = self.work(dict(at="The ground", exposed=self.exposed("foe"), spared=["pc"]), [19])
        self.refused("spared", self.step, "enter", effect=out["effect_id"], exposed=self.exposed("pc"))
        self.assertTrue(e.impaired(self.db, "foe", False))
        self.end(out)
        self.assertFalse(e.impaired(self.db, "foe", False))


class Specials(Works):
    def spawn(self, kind="hound"):
        m8.ci.import_population(self.db, m8.ROOT / "review/Caldris-Final-Catalogue-Additions-v0.1.zip")
        (version,) = self.db.execute("select version from head where id=?", ("creature." + kind,)).fetchone()
        self.dm("spawn_creature", actor=kind, creature=dict(id="creature." + kind, version=version), place=dict(id=PLACE, version=1), name=kind)

    def test_animals(self):
        self.spawn("bear")
        friend = dict(target="bear", willing=True)
        self.every(["umbra.borrowed_eyes", "verdance.animal_scout", "verdance.beast_rapport"], friend, lambda out, t: self.assertEqual(out["subject"], "bear"))
        for level in range(3):
            self.ready("verdance.calm_animal", level)
            self.refused("animal", self.work, dict(target="foe"), [19])
            self.assertFalse(self.work(dict(target="bear"), [1])["applied"])
            self.fill()
            out = self.work(dict(target="bear"), [19])
            self.assertEqual(self.rows()[0]["channel"], "work:calm_animal")
            self.round_trip(); self.end(out)

    def test_rebuke_reaches_only_the_undead(self):
        self.spawn("skeleton")
        for level, metres in ((0, 15), (1, 25), (2, 25)):
            self.ready("radiance.rebuke", level)
            self.refused("undead", self.work, dict(target="foe"), [19])
            out = self.work(dict(target="skeleton"), [19])
            self.assertEqual(self.rows()[0]["channel"], "work:rebuke:round")
            self.round_trip(); self.end(out)

    def test_beast_form(self):
        self.spawn("bear")
        for level in range(3):
            self.ready("verdance.beast_form", level)
            self.refused("ordinary animal", self.work, dict(form=ref("creature.ash_dragon")))
            out = self.work(dict(form=ref("creature.eagle")))
            self.assertEqual({r["channel"]: r["power"] for r in self.rows()}, {"form:creature.eagle": int(level == 2), "burden": 6, "state:flight": 18})
            self.round_trip()
            self.fill()
            self.refused("neither voice nor hands", self.work, dict(form=ref("creature.bear")))
            if level < 2: self.refused("does not return", self.step, "suspend", actor="pc", effect=out["effect_id"])
            else:
                self.step("suspend", actor="pc", effect=out["effect_id"])
                self.assertEqual([r["channel"] for r in self.rows()], ["form_paused:creature.eagle"])
                self.round_trip()
                self.step("resume", actor="pc", effect=out["effect_id"])
                self.assertEqual(len(self.rows()), 3)
                self.refused("does not return", self.step, "suspend", actor="pc", effect=out["effect_id"])
            self.end(out)

    def test_great_metamorphosis(self):
        for level, chosen in ((0, ["aquatic"]), (1, ["winged"]), (2, ["winged", "night_eyed"])):
            self.ready("verdance.great_metamorphosis", level)
            self.refused("choose from", self.work, dict(target="foe", willing=True, adaptations=["winged", "aquatic", "night_eyed"][:level // 2 + 2]))
            out = self.work(dict(target="foe", willing=True, adaptations=chosen))
            self.assertEqual({r["channel"] for r in self.rows()}, {"work:great_metamorphosis"} | {w.ADAPTATIONS[n][0] for n in chosen})
            self.round_trip(); self.end(out)

    def test_probe(self):
        for level in range(3):
            self.ready("arcane.arcane_probe", level, also=[ref("radiance.light")])
            self.key = "radiance.light"
            light = self.work(dict(at="A coin"))
            self.key = "arcane.arcane_probe"
            self.fill()
            out = self.work(dict(effect=light["effect_id"], concealed=False))
            self.assertEqual(out["revealed"], dict(tier=1, currents=["Radiance"], **({"upkeep": "set duration"} if level == 2 else {})))
            self.assertFalse(self.work_again(dict(effect=light["effect_id"], concealed=True), [1, 20])["revealed"])
            self.round_trip()

    def work_again(self, scene, faces=()):
        self.fill()
        held = e.maintained(self.db, "pc")
        return self.work(scene, faces, **({"dismiss": list(held)[0]} if held else {}))

    def test_satchel_and_vault_give_everything_back(self):
        for key in ("arcane.spatial_satchel", "hybrid.cold_vault"):
            for level in range(3):
                gear = [dict(entry=ref("item.belt_pouch"), lot="pouch", location="carried", count=1), dict(entry=ref("material.iron"), lot="ore", location="carried", count=2)]
                self.ready(key, level, gear=gear)
                heavy = self.worker()["carried_g"]
                out = self.work(dict(container="pouch", lots=["ore"]))
                self.assertLess(self.worker()["carried_g"], heavy)
                self.round_trip()
                self.refused("not at hand", self.step, "stow", actor="pc", effect=out["effect_id"], lots=["ore"])
                self.step("take", actor="pc", effect=out["effect_id"], lots=["ore"])
                self.step("stow", actor="pc", effect=out["effect_id"], lots=["ore"])
                self.end(out)
                self.step("take", actor="pc", effect=out["effect_id"], lots=["ore"])     # closed, and still not lost
                self.assertEqual(self.worker()["carried_g"], heavy)

    def test_spell_matrix_stores_and_releases_once(self):
        focus = dict(entry=ref("focus.prismatic_wand"), lot="wand", location="carried", count=1)
        for level in range(3):
            self.ready("arcane.spell_matrix", level, also=[ref("arcane.force_dart"), ref("radiance.comfort")], gear=[focus], affinities=["Arcane"])
            dart = c.record(self.db, ref("arcane.force_dart"), {"spell"})
            inner = cm.spell_program(ref("arcane.force_dart"), dart)["requirements"]
            before = self.worker()["resources"]["mp"]
            out = self.work(dict(focus="wand", spell=ref("arcane.force_dart"), requirements=inner))
            spent = before - self.worker()["resources"]["mp"]
            self.assertEqual(spent, out["payment"]["mp"])
            self.assertGreater(out["stored_mp"], 0)
            self.round_trip()
            mp = self.worker()["resources"]["mp"]
            shot = dict(target="foe", distance_m=5, requirements=inner, harm=HARM)
            self.refused("as it was set", self.step, "release", actor="pc", effect=out["effect_id"], cast=dict(shot, overcast="controlled"))
            done = self.step("release", [19, 2, 2, 2, 2] + m8.m81.TRAIL, actor="pc", effect=out["effect_id"], cast=shot)
            self.assertEqual((done["released"], self.worker()["resources"]["mp"], self.rows()), (ref("arcane.force_dart"), mp, []))

    def test_ward_relay(self):
        focus = dict(entry=ref("focus.prismatic_wand"), lot="wand", location="carried", count=1)
        for level in range(3):
            self.ready("hybrid.ward_relay", level, also=[ref("radiance.radiant_ward")], affinities=["Radiance"], foe=dict(gear=[focus]))
            ward = cm.SPELLS["radiance.radiant_ward"]["program"]["requirements"]
            out = self.work(dict(target="foe", willing=True, focus="wand", spell=ref("radiance.radiant_ward"), requirements=ward))
            self.assertEqual(self.rows()[0]["target"], "foe")
            self.round_trip(); self.end(out)
        # The bearer's own reaction releases it: the attack is Force magic, the ward absorbs 1d4+SPI, and nobody pays again.
        self.ready("hybrid.ward_relay", also=[ref("radiance.radiant_ward")], foe=dict(gear=[focus]))
        out = self.work(dict(target="foe", willing=True, focus="wand", spell=ref("radiance.radiant_ward"), requirements=ward))
        self.fill()
        self.person("mage", stats={"INT": 5}, spells=[ref("arcane.force_dart")], affinities=["Arcane"]); self.fill("mage")
        self.person("pc", stats=self.worker()["stats"], spells=self.worker()["spells"], affinities=self.worker()["affinities"], mastery={})
        inner = cm.spell_program(ref("arcane.force_dart"), c.record(self.db, ref("arcane.force_dart"), {"spell"}))
        shoot = lambda **kw: self.dm("cast", [1, 19] + [4] * inner["effect"]["count"] + m8.m81.TRAIL, actor="mage", target="foe", spell=ref("arcane.force_dart"), distance_m=5,
                                     requirements=inner["requirements"], vitality=False, public=True, harm=HARM, target_reaction=dict(caster="pc", spell=ref("radiance.radiant_ward"),
                                     distance_m=0, requirements=ward, vitality=False, **kw))
        mana = self.worker()["resources"]["mp"]
        self.refused("no such stored ward", shoot, relay="0" * 32)
        shot = shoot(relay=out["effect_id"])
        self.assertEqual((shot["reaction"]["absorbed"], self.worker()["resources"]["mp"], self.rows()), (4, mana, []))

    def test_body_workings(self):
        for level in range(3):
            for key in ("radiance.regenerate", "radiance.respite"):
                kind = "catastrophic" if key.endswith("regenerate") else "structural"
                self.ready(key, level)
                other = self.worker("foe")
                other["injuries"], other["wounds"] = [], []
                e.wound(other, kind)
                other["resources"]["hp"] = 1
                e.save(self.db, "foe", other)
                name = self.worker("foe")["injuries"][0]["id"]
                if kind == "structural":
                    out = self.work(dict(target="foe", willing=True, injury_id=name))
                    self.assertEqual(self.rows()[0]["channel"], "work:respite")
                    self.round_trip(); self.end(out)
                else:
                    self.work(dict(target="foe", willing=True, injuries=[name]), [1] * 8)
                    self.assertEqual(self.worker("foe")["resources"]["hp"], 12)
                    self.round_trip()
        for level, most in ((0, 1), (1, 2), (2, 2)):
            self.ready("radiance.purify", level)
            named = [dict(name="Marsh fever"), dict(name="Nightshade"), dict(name="Rot")]
            self.refused("more conditions", self.work, dict(target="foe", willing=True, conditions=named[:most + 1]))
            self.assertEqual(self.work(dict(target="foe", willing=True, conditions=named[:most]))["removed"], [n["name"] for n in named[:most]])
            self.ready("frost.cryostasis", level)
            out = self.work(dict(target="foe", willing=True))
            self.assertEqual(self.rows()[0]["channel"], "state:stasis")
            self.refused("stasis", self.dm, "character_check", actor="foe", attribute="STR", skill="Athletics", modifier=0, dc=10, stakes="Synthetic", public=True)
            self.round_trip(); self.end(out)

    def test_sharpen_adds_one_to_a_slash(self):
        blade = lambda lot, hand: dict(entry=ref("weapon.longsword"), lot=lot, location=hand, count=1, quality="standard")
        self.ready("stone.sharpen", 0, gear=[blade("sword", "right")])
        faces = [19, 3, 3, 3]
        plain = self.swing("pc", "longsword", faces)["damage"]
        self.fill()
        self.refused("more blades", self.work, dict(lots=["sword", "sword"]))
        out = self.work(dict(lots=["sword"]))
        self.assertEqual(self.rows()[0]["channel"], "edge:sword")
        self.assertEqual(self.swing("pc", "longsword", faces)["damage"], plain + 1)
        for level in (1, 2):
            self.ready("stone.sharpen", level, gear=[blade("sword", "right"), blade("spare", "carried")])
            self.work(dict(lots=["sword", "spare"][:level]))
            self.assertEqual(len(self.rows()), level)
            self.round_trip()

    def test_lifting_a_binding(self):
        for key, levels in (("radiance.unbinding", ((0, 0), (1, 0), (2, 2))), ("radiance.sever_malediction", ((0, 0), (1, 0), (2, 2)))):
            for level, bonus in levels:
                self.ready(key, level)
                scene = dict(at="The curse", target="foe", willing=True, binding=dict(name="Old curse", tier=3, opposition=10))
                self.refused("reach", self.work, dict(scene, binding=dict(name="Old curse", tier=5, opposition=10)), [10, 10])
                self.assertTrue(self.work(scene, [20, 1])["applied"])
                self.fill()
                self.assertFalse(self.work(scene, [1, 20])["applied"])


class Travel(shops.RealModeShops):
    """Teleport, Gateway and Air Passage in the shared world, where places are open, closed or unknown."""
    for _name in [n for n in dir(shops.RealModeShops) if n.startswith("test_")]:
        locals()[_name] = None
    del _name

    def settle(self):
        while self.db.execute("SELECT 1 FROM pending").fetchone():
            row = self.db.execute("SELECT * FROM pending ORDER BY at,id").fetchone()
            ident = json.loads(row["body"]).get("id")
            terms = {"deadline": lambda: dict(ending=world.item(self.db, ident, "quest")["deadline"]["ending"]),
                     "milestone": lambda: dict(effect=dict(feature="access", value="open"))}.get(row["kind"], dict)()
            self.dm(dict(op="settle_pending", id=row["id"], basis="reviewed", guard=scope.guard(self.db), **terms))

    def know(self, key, level):
        pc = c.load(self.db, "pc")
        entry = c.record(self.db, ref(key), {"spell"})
        pc.update(aptitude="Kindled", xp=250 * 30 * 29, affinities=entry["currents"], spells=[ref(key)], mastery={key: UNITS[level]}, perks=[])
        pc["stats"].update({n: 0 for n in pc["stats"]}, INT=max(5, entry["int_gate"]), SPI=3, VIT=2)
        pc["resources"]["mp"] = 0
        pc["resources"].update({n: v for n, v in c.derived(self.db, pc)["maxima"].items() if v is not None})
        self.db.execute("begin"); e.save(self.db, "pc", pc); self.db.commit()
        prog = dict(cm.spell_program(ref(key), entry))
        for stage in ("refined", "mastered")[:level]: prog.update(prog["stages"].get(stage, {}))
        return prog

    def work(self, key, level, scene):
        prog = self.know(key, level)
        spec = dict(spell=ref(key), distance_m=0, requirements=prog["requirements"], vitality=False, scene=scene)
        if "ritual" not in prog: return self.dm(dict(op="cast", actor="pc", public=True, **spec))["outcomes"][0]
        out = self.dm(dict(op="ritual", actor="pc", step="begin", cast=spec, attested=prog["ritual"]["attested"], seconds=prog["ritual"]["seconds"], public=True))["outcomes"][0]
        self.assertEqual(out.get("ritual"), "completed", out)
        return out["cast"]

    def locate(self, place):
        from engine import atlas
        self.db.execute("begin"); atlas.locate(self.db, "pc", place); self.db.commit()

    def test_air_passage_shortens_a_real_journey(self):
        from engine import atlas
        self.dm(dict(op="advance", seconds=60)); self.settle()
        here = c.load(self.db, "pc")["place"]["id"]
        roads = [r[0] for r in self.db.execute("SELECT route FROM edge WHERE origin=? ORDER BY route", (here,)) if atlas.accessible(self.db, r[0]) and "walk" in world.item(self.db, r[0], "route")["modes"]]
        self.know("storm.air_passage", 0)
        plain = atlas.plan(self.db, "pc", roads[0], "walk")
        for level in range(3):
            out = self.work("storm.air_passage", level, dict(targets=[dict(target="pc", willing=True)]))
            swift = atlas.plan(self.db, "pc", roads[0], "walk")
            self.assertEqual(swift["seconds"], atlas.windy(plain["seconds"], swift["wind_seconds"]))
            self.assertLess(swift["seconds"], plain["seconds"])
            if level < 2: self.dm(dict(op="use_working", action="end", effect=out["effect_id"], reason="Synthetic end", public=True))
        self.dm(dict(op="travel", actor="pc", route=roads[0], mode="walk", background=True))
        portable.validate(self.db)

    def test_teleport_and_gateway(self):
        home = c.load(self.db, "pc")["place"]["id"]
        far = self.db.execute("SELECT id FROM canon WHERE kind='place' AND id!=? ORDER BY id", (home,)).fetchone()[0]
        self.dm(dict(op="advance", seconds=60)); self.settle()
        scene = dict(destination=far, distance_km=10, verified="anchor")
        with self.assertRaisesRegex(ValueError, "no spatial anchor"): self.work("arcane.teleport", 0, scene)
        for place in (home, far):
            self.locate(place)
            self.work("arcane.anchor_point", 0, dict(at="Anchor"))
        for level, reach in ((0, 10), (1, 20), (2, 20)):
            self.locate(home)
            with self.assertRaises(ValueError): self.work("arcane.teleport", level, dict(scene, distance_km=reach + 1))
            self.assertEqual(self.work("arcane.teleport", level, dict(scene, distance_km=reach))["arrived"], ["pc"])
            self.assertEqual(c.load(self.db, "pc")["place"]["id"], far)
            portable.validate(self.db)
        for level, reach in ((0, 100), (1, 100), (2, 250)):
            self.locate(home)
            out = self.work("arcane.gateway", level, dict(at="The arch", to=far, distance_km=reach))
            cross = lambda: self.dm(dict(op="use_working", action="cross", effect=out["effect_id"], travellers=["pc"], reason="Synthetic crossing", public=True))["outcomes"][0]
            self.assertEqual([cross()["at"], cross()["at"]], [far, home])
            portable.validate(self.db)
            self.dm(dict(op="use_working", action="end", effect=out["effect_id"], reason="Synthetic end", public=True))


class Damage(Works):
    """The last damaging areas, and the eight basic bolts every caster starts from."""

    def area(self, faces, exposed=("foe",), shape=None, **kw):
        prog = self.terms()
        return self.dm("cast", faces, actor="pc", spell=ref(self.key), distance_m=0, requirements=prog["requirements"], vitality=False, public=True,
                       shape=shape or prog["area"]["shapes"][0], exposed=[dict(target=n, basis="Standing in it", harm=HARM) for n in exposed], **kw)

    def later(self, zone, faces, who="foe"):
        return self.dm("zone_exposure", faces, zone=zone, exposed=[dict(target=who, basis="Still there", harm=HARM)], public=True)["targets"][who]

    def big(self):
        return dict(stats={"VIT": 5})

    def test_zones_and_the_tremor(self):
        table = {"flame.wall_of_flame": (2, (12, 18, 18), (60, 60, 600)), "storm.thunder_barrier": (3, (12, 18, 18), (60, 60, 600)),
                 "hybrid.crown_of_tempests": (4, (10, 13, 13), (60, 60, 60)), "storm.cyclone": (2, (5, 7, 7), (60, 60, 60)), "flame.heat_metal": (1, (1, 1, 1), (60, 60, 60))}
        for key, (dice, sizes, seconds) in table.items():
            for level in range(3):
                with self.subTest(key=key, level=level):
                    entry = self.ready(key, level, foe=self.big())
                    out = self.area([19] + [3] * dice + m8.m81.TRAIL)
                    self.assertEqual((out["targets"]["foe"]["damage"], out["area"]["size_m"], out["zone_seconds"]), (3 * dice + 3, sizes[level], seconds[level]))
                    self.assertEqual(out["payment"]["mp"], entry["mp"] - 1)
                    if key == "storm.cyclone": self.assertEqual((out["targets"]["foe"]["prone"], out["targets"]["foe"]["pushed_m"]), (True, 3))
                    self.round_trip()
                    with self.assertRaisesRegex(ValueError, "managed battle"): self.later(out["zone"], [19])
        for level, dice, size in ((0, 2, 5), (1, 2, 7), (2, 3, 7)):
            self.ready("stone.earth_tremor", level, foe=self.big())
            out = self.area([19] + [3] * dice + m8.m81.TRAIL)
            self.assertEqual((out["targets"]["foe"]["damage"], out["targets"]["foe"]["prone"], out["area"]["size_m"]), (3 * dice + 3, True, size))
            self.assertTrue(self.db.execute("select 1 from condition_instance where target='foe' and kind='prone'").fetchone())
            self.round_trip()

    def test_later_rounds_of_a_zone(self):
        for key, first, again in (("flame.wall_of_flame", 9, 6), ("hybrid.crown_of_tempests", 15, 12), ("storm.cyclone", 9, 0), ("flame.heat_metal", 6, 3)):
            with self.subTest(key=key):
                self.ready(key, foe=self.big())
                dice = self.terms()["effect"]["count"]
                zone = self.area([19] + [3] * dice + m8.m81.TRAIL)
                self.assertEqual(zone["targets"]["foe"]["damage"], first)
                import unittest.mock as mock
                with mock.patch.object(e, "round_key", return_value=77):
                    roll = [] if key == "flame.heat_metal" else [19]
                    out = self.later(zone["zone"], roll + [3] * (0 if key == "storm.cyclone" else dice) + m8.m81.TRAIL)
                    self.assertEqual((out["hit"], out["damage"]), (True, again))

    def test_split_damage_meets_each_resistance(self):
        from engine import zones
        parts = zones.components(15, {"split": ["fire", "lightning"]}, HARM)
        self.assertEqual([(p["type"], p["raw"]) for p in parts], [("fire", 8), ("lightning", 7)])

    def test_the_eight_first_bolts(self):
        for key in ("arcane.force_dart", "flame.firebolt", "frost.ice_shard", "radiance.sun_dart", "stone.stone_dart", "storm.spark", "verdance.thorn_dart"):
            with self.subTest(key=key):
                for level in range(3):
                    self.ready(key, level, foe=self.big())
                    prog = self.terms()
                    fx = prog["effect"]
                    out = self.dm("cast", [19] + [3] * fx["count"] + m8.m81.TRAIL, actor="pc", target="foe", spell=ref(key), distance_m=prog["range_m"], requirements=prog["requirements"],
                                  vitality=False, public=True, harm=HARM)
                    self.assertEqual(out["damage"], 3 * fx["count"] + fx["flat"] + 3)
                    self.refused("range", self.dm, "cast", actor="pc", target="foe", spell=ref(key), distance_m=prog["range_m"] + 1, requirements=prog["requirements"],
                                 vitality=False, public=True, harm=HARM)
        self.ready("radiance.mend")
        actor = self.worker("foe"); actor["resources"]["hp"] = 1; e.save(self.db, "foe", actor)
        prog = self.terms()
        self.dm("cast", [3] * 4, actor="pc", target="foe", spell=ref("radiance.mend"), distance_m=0, requirements=prog["requirements"], vitality=False, public=True)
        self.assertGreater(self.worker("foe")["resources"]["hp"], 1)


class Craft(Works):
    def setUp(self):
        super().setUp()
        m8.ci.import_production(self.db, m8.ROOT / "review/Caldris-Final-Catalogue-Additions-v0.1.zip")

    def bench(self, kind):
        self.dm("introduce_facility", id=kind, type=ref(kind), place=ref(PLACE), operator="pc", grade="basic", batch_limit=4, slots=1, operational=True)
        self.dm("grant_facility", id="permit_" + kind, facility=kind, principal="pc", grantor="pc", begins=k.state(self.db)["seconds"])
        return dict(kind="fixed", id=kind, type=ref(kind), grant="permit_" + kind)

    def begin(self, key, recipe, bench):
        """A caster at a bench with one project under way and the listed ingredients gone into it."""
        data = c.record(self.db, ref(recipe), {"recipe"})
        gear = [m8.q.put(dict(entry=line["entry"], lot="in%d" % n, location="carried"), m8.q.amount(line)) for n, line in enumerate(data["inputs"])]
        self.ready(key, gear=gear)
        if ref(recipe) not in self.worker().get("recipes", []): self.tx("learn_recipe", source="Synthetic instruction", recipe=ref(recipe))
        actor = self.worker(); actor.pop("projects", None); e.save(self.db, "pc", actor)
        return self.tx("start_project", project="p", recipe=ref(recipe), station=bench, quality="standard", batch=1)

    def finish(self, face=15):
        left = self.worker()["projects"]["p"]
        self.tx("work_project", project="p", seconds=left["required"])
        return self.tx("finish_project", project="p", faces=[face])["rolls"][0]["modifier"]

    def test_heat_treatment_a_lens_and_the_ember_forge(self):
        forge = self.bench("forge")
        plain = None
        for level, aid in ((None, 0), (0, 2), (1, 2), (2, 3)):
            self.begin("flame.tempered_steel", "recipe.weapon.dagger", forge)
            if level is not None:
                actor = self.worker(); actor["mastery"] = {self.key: UNITS[level]}; e.save(self.db, "pc", actor); self.level = level
                self.assertEqual(self.work(dict(project="p"))["linked_bonus"], aid)
                self.refused("working project", self.work, dict(project="p"))
                self.round_trip()
            got = self.finish()
            plain = got if level is None else plain
            self.assertEqual(got - plain, aid)
        self.begin("stone.crystal_prism", "recipe.weapon.dagger", forge)
        self.assertEqual(self.work(dict(project="p"))["linked_bonus"], 2)
        self.assertEqual(self.finish() - plain, 2)
        self.begin("hybrid.forge_of_embers", "recipe.weapon.dagger", forge)
        self.work(dict(at="The forge"))
        self.assertEqual(self.finish() - plain, 3)

    def test_scrolls_are_written_once_and_read_once(self):
        bench = self.bench("alchemy_bench")
        for key, spell in (("consumable.scroll_light", "radiance.light"), ("consumable.scroll_gust", "storm.gust"), ("consumable.scroll_alarm", "arcane.alarm")):
            recipe = {"consumable.scroll_light": "alchemy.scroll_light", "consumable.scroll_gust": "alchemy.scroll_gust", "consumable.scroll_alarm": "alchemy.scroll_alarm"}[key]
            with self.subTest(key=key):
                begun = self.begin(spell, recipe, bench)
                self.assertEqual(begun["spent_mp"], 1)                       # 2 MP, less the maker's affinity
                self.finish(19)
                scroll = next(g for g in self.worker()["gear"] if g["entry"]["id"] == key)
                self.assertEqual({n: scroll["imprint"][n] for n in ("INT", "SPI", "affinity")}, dict(INT=5, SPI=3, affinity=1))
                self.round_trip()
                # The reader is Unkindled and knows no spell: the maker's potency is what the scroll releases.
                self.person("foe", aptitude="Unkindled", affinities=[], spells=[], gear=[dict(scroll, lot="scroll", location="carried")])
                self.fill("foe")
                prog = cm.spell_program(ref(spell), c.record(self.db, ref(spell), {"spell"}))
                read = dict(distance_m=0, requirements=prog["requirements"])
                if spell == "storm.gust":
                    use = lambda **kw: self.tx("use_item", actor="foe", lot="scroll", cast=dict(read, target="pc", displacement_feasible=True, displacement_m=6), **kw)
                    self.assertTrue(use(faces=[20])["cast"]["applied"])
                else:
                    extra = dict(attested=prog["ritual"]["attested"], safe=True) if "ritual" in prog else {}
                    use = lambda **kw: self.dm("use_item", actor="foe", lot="scroll", public=True, cast=dict(read, scene=dict(at="The door")), **extra)
                    self.refused("adjudication", self.tx, "use_item", actor="foe", lot="scroll", cast=dict(read, scene=dict(at="The door")), **extra)
                    out = use()["cast"]
                    self.assertEqual(out.get("light_m", 8), 8)
                    self.assertEqual(self.rows()[0]["caster"], "foe")
                self.assertFalse([g for g in self.worker("foe")["gear"] if g["entry"]["id"] == key])
                self.refused("unknown inventory lot", use)
                self.round_trip()

    def test_a_maker_must_know_the_spell(self):
        bench = self.bench("alchemy_bench")
        data = c.record(self.db, ref("alchemy.scroll_light"), {"recipe"})
        gear = [m8.q.put(dict(entry=line["entry"], lot="in%d" % n, location="carried"), m8.q.amount(line)) for n, line in enumerate(data["inputs"])]
        self.ready("arcane.identify", gear=gear)
        self.tx("learn_recipe", source="Synthetic instruction", recipe=ref("alchemy.scroll_light"))
        self.refused("known Kindled spell", self.tx, "start_project", project="p", recipe=ref("alchemy.scroll_light"), station=bench, quality="standard", batch=1)


class Tamper(Works):
    def test_a_forged_working_is_refused(self):
        self.ready("hybrid.restorative_garden")
        out = self.work(dict(at="The garden"))
        main = out["effect_id"]
        portable.validate(self.db)
        for sql, args in (("update effect set power=9 where id=?", (main,)), ("update effect set channel='state:flight' where id=?", (main,)),
                          ("update feature set terms=json_set(terms,'$.rest_count',9) where id=?", (main,)), ("update feature set source='umbra.shade' where id=?", (main,)),
                          ("update feature set hp=50,hp_max=50 where id=?", (main,))):
            with self.subTest(sql=sql):
                self.db.commit(); self.db.execute("begin"); self.db.execute(sql, args)
                with self.assertRaises(ValueError): portable.validate(self.db)
                self.db.rollback()
        self.ready("umbra.terror_field")
        out = self.work(dict(at="The ground", exposed=[dict(target="foe", basis="There")]), [19])
        self.db.commit(); self.db.execute("begin"); self.db.execute("update zone set terms=json_set(terms,'$.power',5) where effect=?", (out["effect_id"],))
        with self.assertRaises(ValueError): portable.validate(self.db)
        self.db.rollback()

    def test_the_player_sees_their_own_workings(self):
        self.ready("umbra.invisibility")
        out = self.work(dict(targets=[dict(target="pc", willing=True)]))
        seen = [x for x in w.active(self.db, "pc")]
        self.assertEqual([(x["effect"], x["effect_on"], x["kind"]) for x in seen], [(out["effect_id"], "you", "invisible")])
        self.assertEqual(w.active(self.db, "foe"), [])
