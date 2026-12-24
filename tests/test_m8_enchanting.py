"""M8 section 6: every catalogue enchantment in use, and every binding technique worked, on disposable synthetic saves."""
import json
import unittest
from decimal import Decimal

import test_m81_perk_tranche as m81
import test_m8_workshops as shops
from test_m3 import HARM
from engine import bindings, catalogue_integration as ci, characters as c, enchanting as en, encounter as e, equipment as eq
from engine import kernel as k, portable, professions, quantities as q, scope, spells, world

ROOT = m81.ROOT
ARCHIVE = ROOT / "review/Caldris-Enchantments-v0.1.zip"
VESSEL = {"clothing": ("item.travel_cloak", "shoulders"), "footwear": ("item.leather_boots", "feet"), "armor": ("armor.leather", "torso"),
          "shield": ("shield.round", "left"), "focus": ("focus.arcane_lens_sphere", "right"), "melee": ("weapon.longsword", "right"),
          "tool": ("item.tongs", "left"), "reins": ("item.halter", "left"), "container": ("item.belt_pouch", "waist"),
          "object": ("item.compass", "left"), "fixture": ("item.wash_basin", "ground/fixture.place")}


def ref(key):
    return {"id": key, "version": 1}


class Base(m81.Tranche):
    def setUp(self):
        super().setUp()
        spells.import_dm(self.db, ROOT / "dm/Caldris-v0.2.zip")
        ci.import_enchantments(self.db, ARCHIVE)

    def item(self, key, lot="bound", charges=None, at=None, entry=None, quality="masterwork"):
        entry_, where = VESSEL[en.WORKS[key[8:]]["form"]]
        g = dict(entry=ref(entry or entry_), count=1, lot=lot, location=at or where, quality=quality, enchants=[ref(key)])
        spec = json.loads(c.record(self.db, ref(key), {"enchantment"})["catalogue_source"])["energy"]
        if spec["type"] != "self_sustaining":
            full = spec.get("max_charges", 0)
            g["energy"] = {key: dict(at=k.state(self.db)["seconds"], charges=full if charges is None else charges, elapsed=0, active=False)}
        return g

    def cast_of(self, *gear, foe=(), **kw):
        self.person("pc", stats={"STR": 3, "VIT": 3, "AGI": 2, "INT": 4, "SPI": 5}, gear=list(gear), **kw)
        self.person("foe", stats={"STR": 2, "VIT": 2}, gear=list(foe))
        for who in ("pc", "foe"):
            actor = self.worker(who)
            actor["resources"].update({n: v for n, v in c.derived(self.db, actor)["maxima"].items() if v is not None})
            e.save(self.db, who, actor)

    def use(self, key, faces=(), lot="bound", actor="pc", confirmed=None, **scene):
        return self.dm("use_binding", faces, actor=actor, lot=lot, binding=ref(key), reason="Synthetic use", public=True,
                       scene=dict(confirmed=list(en.WORKS[key[8:]].get("needs", ())) if confirmed is None else confirmed, **scene))

    def charges(self, key, lot="bound", who="pc"):
        return bindings.energy_at(self.db, eq.lot(self.worker(who), lot), ref(key))["charges"]

    def rows(self, where="1"):
        return [dict(r) for r in self.db.execute("select * from effect where " + where)]

    def round_trip(self):
        n = len(list(self.root.glob("t*.zip")))
        portable.export(self.db, self.root / f"t{n}.zip")
        portable.restore(self.root / f"t{n}.zip", self.root / f"t{n}")

    def refused(self, pattern, fn, *a, **kw):
        before = (self.db.execute("SELECT document FROM actor ORDER BY id").fetchall(), k.state(self.db), self.rows())
        with self.assertRaisesRegex(ValueError, pattern):
            fn(*a, **kw)
        self.assertEqual((self.db.execute("SELECT document FROM actor ORDER BY id").fetchall(), k.state(self.db), self.rows()), before)

    def check(self, faces=(10,), who="pc", skill="Athletics", attribute="STR", **kw):
        return self.dm("character_check", faces, actor=who, attribute=attribute, skill=skill, modifier=0, dc=10, stakes="Synthetic", public=True, **kw)["total"]


class Rows(Base):
    def test_every_number_comes_from_its_pinned_row(self):
        rows = json.loads(ci.archive_files(ARCHIVE, "MANIFEST.json", "sha256")["enchantments.json"], parse_float=Decimal)["entries"]
        known = set(bindings.CATALOGUE_BINDINGS) | set(bindings.REACTION_CANDIDATES)
        self.assertEqual({r["id"] for r in rows}, known | {"enchant." + key for key in en.WORKS})
        kinds = {"weapon": {"melee"}, "wearable": {"clothing", "footwear"}, "tool": {"tool", "reins"}}
        times = {"One minute": 60, "Ten minutes": 600, "Ten-minute": 600, "One-hour": 3600, "Four-hour": 14400}
        for row in rows:
            key = row["id"][8:]
            if key not in en.WORKS:
                continue
            with self.subTest(key=key):
                work = en.WORKS[key]
                self.assertIn(work["form"], kinds.get(row["vessel_category"], {row["vessel_category"]}))
                if work["kind"] == "scene":
                    text = row["effect"]
                    if work["time"] == "action": self.assertIn("Action", text)
                    for words, seconds in times.items():
                        if text.startswith(words): self.assertEqual(work["time"], seconds)
                    for number in ("range_m", "power", "dc", "accuracy", "size_m", "control"):
                        if work.get(number) and work[number] != 1000 and work.get("channel") not in ("state:invisible", "state:water_breathing"):
                            self.assertRegex(text + row["limitations"], r"\b%d\b" % work[number])
        source = c.record(self.db, ref("enchant.night_ink"), {"enchantment"})
        self.assertIsNotNone(bindings.catalogue_effect(ref("enchant.night_ink"), source))
        self.assertIsNone(bindings.catalogue_effect(ref("enchant.night_ink"), dict(source, catalogue_source=source["catalogue_source"] + " ")))
        self.assertIsNone(bindings.catalogue_effect(dict(ref("enchant.night_ink"), version=2), source))


class Checks(Base):
    def test_claimed_check_scopes(self):
        for key in ("enchant.duskweave", "enchant.unremarkable_finish", "enchant.firesafe_apron", "enchant.smith_s_hand", "enchant.winter_lining",
                    "enchant.rime_treads", "enchant.mason_s_measure", "enchant.surefoot_sole", "enchant.quiet_sole", "enchant.herbal_lens",
                    "enchant.graft_knife", "enchant.calm_rein", "enchant.briar_guard", "enchant.lens_of_appraisal", "enchant.force_grip"):
            with self.subTest(key=key):
                work = en.WORKS[key[8:]]
                self.cast_of(self.item(key))
                self.assertGreater(c.derived(self.db, self.worker())["arcane_load"], 0)
                claim = [dict(source=ref(key), purpose=work["purpose"], lot="bound")]
                skill = work["skills"][0] if work["skills"][0] != "any" else "Survival"
                kw = dict(skill=skill, attribute="AGI") | (dict(context="resistance", circumstances="Synthetic hazard") if work["context"] == "resistance" else {})
                plain = self.check(**kw)
                self.assertEqual(self.check(trait_scopes=claim, **kw) - plain, 2)
                self.refused("no such item scope", self.check, trait_scopes=[dict(claim[0], purpose="anything_else")], **kw)
                self.tx("move_item", lot="bound", count=1, location="ground/fixture.place")
                self.refused("not active", self.check, trait_scopes=claim, **kw)
        # Two copies of one benefit are one benefit; the lens helps only a Kindled user.
        self.cast_of(self.item("enchant.quiet_sole"), self.item("enchant.quiet_sole", "spare", at="carried"))
        two = [dict(source=ref("enchant.quiet_sole"), purpose="conceal_ordinary_footsteps", lot=x) for x in ("bound", "spare")]
        self.refused("not active", self.check, skill="Stealth", attribute="AGI", trait_scopes=two)
        self.cast_of(self.item("enchant.lens_of_appraisal"), aptitude="Unkindled", affinities=[], spells=[])
        self.refused("Kindled", self.check, skill="Investigation", attribute="INT", trait_scopes=[dict(source=ref("enchant.lens_of_appraisal"), lot="bound",
                     purpose="identify_enchantments_with_this_focus")])

    def test_adaptation_and_places_lend_their_bonus(self):
        self.cast_of(self.item("enchant.adaptation_cloak"))
        out = self.use("enchant.adaptation_cloak", against="cold")
        kw = dict(attribute="VIT", skill="Endurance", context="resistance", circumstances="Synthetic exposure")
        self.assertEqual(self.check(effects=[out["effect_id"]], **kw) - self.check(**kw), 3)
        self.use("enchant.adaptation_cloak", against="heat")                              # one mode at a time
        self.assertEqual([r["channel"] for r in self.rows("spell='enchant.adaptation_cloak'")], ["check:environmental_heat"])
        self.round_trip()
        self.tx("move_item", lot="bound", count=1, location="carried")                    # taken off: it stops
        self.assertEqual(self.rows("spell='enchant.adaptation_cloak'"), [])
        for key, kw, bonus in (("enchant.hallowed_threshold", kw, 3), ("enchant.pollinator_frame", dict(skill="Survival", attribute="INT"), 2),
                               ("enchant.cold_archive", dict(skill="Survival", attribute="AGI"), 2)):
            self.cast_of(self.item(key))
            out = self.use(key, at="the middle of the yard")
            self.assertEqual(self.check(who="foe", effects=[out["effect_id"]], **kw) - self.check(who="foe", **kw), bonus, key)   # it serves whoever is there
            self.refused("still at work|insufficient charges", self.use, key, at="again")
            self.round_trip()


class Passive(Base):
    def test_sight_shield_and_compartments(self):
        self.cast_of(self.item("enchant.darkglass"))
        dark = dict(attribute="SPI", skill="Investigation", sight="other")
        lit = lambda metres: dict(surroundings=dict(lighting=dict(light="ordinary_darkness", distance_m=metres, penalty=4)))
        self.assertEqual(self.check(**dark) - self.check(**dark, **lit(15)), 0)
        self.assertEqual(self.check(**dark) - self.check(**dark, **lit(16)), 4)
        shield = self.item("enchant.unyielding_shield")
        for gear, gain in (((), 0), ((shield,), 2)):
            self.cast_of(foe=gear)
            terms = e.contest_terms(self.db, "shove", "pc", self.worker(), dict(target="foe", outcome="displaced", opposition=dict(binary="threshold",
                    attacker=dict(attribute="STR", skill="Athletics", modifier=0), defender=dict(attribute="STR", skill="Athletics", modifier=0))))[0]
            if not gain: base = terms[1][1]
            self.assertEqual(terms[1][1] - base, gain)
        for key, entry, fits, over in (("enchant.spatial_pouch", "item.belt_pouch", 10, 11), ("enchant.spatial_coffer", "item.travel_trunk", 200, 201)):
            self.cast_of(self.item(key, entry=entry, at="carried"), q.put(dict(entry=ref("material.iron"), lot="ore", location="carried"), over * 1000 * q.SCALE // self.grams("material.iron")))
            before = self.worker()["carried_g"]
            n = fits * 1000 * q.SCALE // self.grams("material.iron")
            self.tx("move_item", lot="ore", count=n // q.SCALE, location="inside/bound", **({"new_lot": "kept"} if n else {}))
            self.assertAlmostEqual(before - self.worker()["carried_g"], fits * 1000, delta=self.grams("material.iron"))
            self.refused("container weight", self.tx, "move_item", lot="ore", count=q.amount(eq.lot(self.worker(), "ore")) // q.SCALE, location="inside/bound")
            self.refused("individual container|container", self.tx, "unbind_item", lot="bound", binding=ref(key))
            self.round_trip()

    def grams(self, key):
        return c.record(self.db, ref(key), c.GEAR)["mass_g"]

    def test_falls_are_halved_while_the_ring_has_charges(self):
        self.cast_of(foe=(self.item("enchant.fallcatch_ring"),))
        fall = dict(actor="pc", target="foe", reason="Synthetic fall", harm=HARM, category="traumatic", cause="fall",
                    components=[dict(type="bludgeoning", count=0, sides=6, flat=9, armor=False, traits=[])], public=True)
        hp = lambda: self.worker("foe")["resources"]["hp"]
        for left, dealt in ((1, 4), (0, 4), (0, 9)):
            actor = self.worker("foe"); actor["resources"]["hp"] = c.derived(self.db, actor)["maxima"]["hp"]; actor["injuries"], actor["wounds"] = [], []
            e.save(self.db, "foe", actor)
            before = hp()
            out = self.dm("trauma", [20] * 4, **fall)
            self.assertEqual((before - hp(), out.get("fall_halved", False), self.charges("enchant.fallcatch_ring", who="foe")), (dealt, dealt == 4, left))

    def test_thermal_shunt_halves_one_fire_component_once(self):
        self.cast_of(foe=(self.item("enchant.thermal_shunt"),))
        harm = dict(HARM, dr=0, shunt=dict(lot="bound", binding=ref("enchant.thermal_shunt")))
        event = lambda kind, traits=(): self.dm("trauma", [20] * 4, actor="pc", target="foe", reason="Synthetic heat", harm=harm, category="traumatic",
                                                 components=[dict(type=kind, count=0, sides=6, flat=8, armor=False, traits=list(traits))], public=True)["damage"]
        def reset():
            actor = self.worker("foe"); actor["resources"]["hp"] = c.derived(self.db, actor)["maxima"]["hp"]; actor["injuries"], actor["wounds"] = [], []
            e.save(self.db, "foe", actor)
        self.assertEqual((event("fire"), self.charges("enchant.thermal_shunt", who="foe")), (4, 2)); reset()
        self.assertEqual((event("cold"), self.charges("enchant.thermal_shunt", who="foe")), (8, 2)); reset()          # nothing to halve: no charge
        self.assertEqual((event("fire", ["resistant"]), self.charges("enchant.thermal_shunt", who="foe")), (4, 2))     # never halved twice

    def test_ghost_edge_helps_the_first_melee_attack_of_an_encounter(self):
        blade = self.item("enchant.ghost_edge", quality="standard")
        self.cast_of(blade)
        totals = lambda **kw: self.tx("attack", target="foe", reason="Synthetic strike", weapon=ref("weapon.longsword"), skill="Bladed Weapons", attribute="STR",
                                      modifier=0, advantage=False, disadvantage=False, harm=HARM, faces=[2] + [20] * 6, **kw)["rolls"][0]["total"]
        outside = totals()
        self.tx("start_battle", actor=None, actors=["pc", "foe"], faces=[18, 2])
        first = totals()
        self.tx("end_turn", actor="pc"); self.tx("end_turn", actor="foe")
        self.assertEqual((first - outside, totals() - outside), (1, 0))
        self.round_trip()


    def test_weapon_bindings_add_their_own_damage_to_a_hit(self):
        def dealt(key):
            blade = dict(entry=ref("weapon.dagger"), count=1, lot="bound", location="right", quality="masterwork", enchants=[ref(key)] if key else [])
            self.cast_of(blade)
            return self.tx("attack", target="foe", reason="Synthetic strike", weapon=ref("weapon.dagger"), skill="Bladed Weapons", attribute="STR", modifier=0,
                           advantage=False, disadvantage=False, harm=dict(HARM, dr=1), faces=[19, 2, 3] + [20] * 4)["damage"]
        plain = dealt(None)
        for key, more in (("enchant.ember_edge", 3), ("enchant.winter_edge", 3), ("enchant.thunder_edge", 3), ("enchant.force_edge", 3),
                          ("enchant.piercing_point", 1), ("enchant.consecrated_edge", 0)):       # the last one only harms supernatural undead
            with self.subTest(binding=key):
                self.assertEqual(dealt(key) - plain, more)


class Utility(Base):
    def test_uses_without_a_number_keep_their_conditions_and_time(self):
        for key in ("enchant.night_ink", "enchant.hidden_compartment", "enchant.everglow", "enchant.beacon_lens", "enchant.hearthstone",
                    "enchant.draught_fan", "enchant.sanitary_vessel", "enchant.cool_cup", "enchant.preserver_chest", "enchant.seed_keeper",
                    "enchant.true_mark", "enchant.plumb_charm", "enchant.speaking_horn", "enchant.smoke_draw", "enchant.sentinel_chime",
                    "enchant.ember_key", "enchant.cinder_compass", "enchant.clear_condenser", "enchant.thawing_clasp", "enchant.ore_needle",
                    "enchant.seismic_plate", "enchant.mineral_sieve", "enchant.dryweave", "enchant.wind_vane", "enchant.echo_chamber",
                    "enchant.trail_locket", "enchant.purity_basin", "enchant.kiln_heart", "enchant.solar_crucible", "enchant.deepwork_frame"):
            with self.subTest(key=key):
                work = en.WORKS[key[8:]]
                self.cast_of(self.item(key))
                scene = dict(distance_m=work["range_m"]) if "range_m" in work else {}
                before = k.state(self.db)["seconds"]
                if work["needs"]: self.refused("confirms exactly", self.use, key, confirmed=[], **scene)
                if scene: self.refused("", self.use, key, distance_m=work["range_m"] + 1)
                row = json.loads(c.record(self.db, ref(key), {"enchantment"})["catalogue_source"])
                out = self.use(key, **scene)
                self.assertEqual((out["effect"], out["limits"]), (row["effect"], row["limitations"]))
                self.assertEqual(k.state(self.db)["seconds"] - before, work["time"] if isinstance(work["time"], int) else 0)
                if row["energy"]["type"] == "charges":
                    self.assertEqual(self.charges(key), row["energy"]["max_charges"] - 1 + work["time"] // (3600 * row["energy"]["hours_per_charge"]))
                if work.get("toggle"):
                    self.tx("set_binding", lot="bound", binding=ref(key), enabled=False)
                    self.refused("inactive", self.use, key, **scene)
        self.assertRaisesRegex(ValueError, "DM adjudication", self.tx, "use_binding", lot="bound", binding=ref(key), scene={}, reason="x")


class Active(Base):
    def test_benefits_on_the_wearer(self):
        for key, channel, power in (("enchant.false_face_brooch", "state:disguise", 12), ("enchant.vanishing_mantle", "state:invisible", 1),
                                    ("enchant.gill_pendant", "state:water_breathing", 1), ("enchant.sky_harness", "state:flight", 10)):
            with self.subTest(key=key):
                self.cast_of(self.item(key))
                out = self.use(key)
                row = self.rows("id='%s'" % out["effect_id"])[0]
                self.assertEqual((row["channel"], row["power"], row["concentration"]), (channel, power, int(en.WORKS[key[8:]]["concentration"])))
                self.refused("still at work|insufficient", self.use, key)
                self.round_trip()
                self.tx("advance", actor=None, public=None, seconds=out["seconds"])
                self.assertEqual(self.rows(), [])
        self.cast_of(self.item("enchant.vanishing_mantle"))
        self.use("enchant.vanishing_mantle")
        # Concentration is tested against damage like any other, and a hostile act ends the invisibility.
        self.dm("trauma", [1] + [20] * 4, actor="foe", target="pc", reason="Synthetic blow", harm=HARM, category="traumatic", public=True,
                components=[dict(type="bludgeoning", count=0, sides=6, flat=2, armor=False, traits=[])])
        self.assertEqual(self.rows("channel='state:invisible'"), [])
        self.cast_of(self.item("enchant.sky_harness"))
        self.use("enchant.sky_harness")
        self.tx("start_battle", actor=None, actors=["pc", "foe"], faces=[18, 2])
        self.tx("move", meters=10, mode="flight")
        self.refused("", self.tx, "move", meters=1, mode="flight")

    def test_windstep_dread_and_mercy(self):
        self.cast_of(self.item("enchant.windstep_boots"), self.item("enchant.merciful_band", "band"), self.item("enchant.dread_seal", "seal"))
        self.assertEqual(self.use("enchant.windstep_boots", distance_m=5)["moved_m"], 5)
        self.refused("", self.use, "enchant.windstep_boots", distance_m=6)
        self.assertFalse(self.use("enchant.dread_seal", [1], lot="seal", target="foe", distance_m=10)["resisted"])
        self.assertEqual(len(self.rows("channel='condition:dread' and target='foe'")), 1)
        self.refused("again yet", self.use, "enchant.dread_seal", [1], lot="seal", target="foe", distance_m=10)
        self.round_trip()
        self.tx("advance", actor=None, public=None, seconds=600)
        self.assertTrue(self.use("enchant.dread_seal", [20], lot="seal", target="foe", distance_m=10)["resisted"])
        self.assertEqual(self.rows("channel='condition:dread'"), [])
        actor = self.worker("foe"); actor["resources"]["hp"] = 1; e.save(self.db, "foe", actor)
        self.dm("trauma", [1] * 4, actor="pc", target="foe", reason="Synthetic blow", harm=HARM | {"lethal": True}, category="traumatic", public=True,
                components=[dict(type="bludgeoning", count=0, sides=6, flat=2, armor=False, traits=[])])
        self.assertEqual(self.worker("foe")["life"], "dying")
        self.assertEqual(self.use("enchant.merciful_band", [3], lot="band", patient="foe")["healed"], 4)
        self.assertEqual(self.worker("foe")["life"], "alive")
        self.round_trip()

    def test_reliquary_and_physicians_rest(self):
        self.cast_of(self.item("enchant.restorative_reliquary"))
        actor = self.worker("foe"); actor["resources"]["hp"] = 1
        actor["injuries"] = [dict(id="leg", type="structural", location="left leg", severity="moderate", threat="none", structural="left shin")]; actor["wounds"] = ["structural"]
        e.save(self.db, "foe", actor)
        out = self.use("enchant.restorative_reliquary", [2, 2, 2], patient="foe", injury_id="leg")
        self.assertEqual((out["healed"], out["repaired"], self.worker("foe")["injuries"]), (6, "leg", []))
        self.cast_of(self.item("enchant.physician_s_rest"))
        actor = self.worker("foe"); actor["resources"]["hp"] = 1; e.save(self.db, "foe", actor)
        out = self.use("enchant.physician_s_rest", [2, 3], patient="foe")
        self.assertEqual(out["healed"], 5)
        self.round_trip()
        kw = dict(skill="Medicine", attribute="INT")
        self.assertEqual(self.check(linked=[out["linked"]], subject="foe", **kw) - self.check(**kw), 2)
        self.refused("not on this subject", self.check, linked=[out["linked"]], subject="foe", **kw)      # the next check only

    def test_furnace_scepter_and_disjunction_rod(self):
        self.cast_of(self.item("enchant.furnace_scepter"))
        self.make("third")
        mp = self.worker()["resources"]["mp"]
        exposed = [dict(target=t, basis="Inside the cone", distance_m=4, harm=dict(HARM, dr=0)) for t in ("foe", "third")]
        self.refused("", self.use, "enchant.furnace_scepter", exposed=[dict(exposed[0], distance_m=6)])
        out = self.use("enchant.furnace_scepter", [15, 1, 2, 3, 1] + [20] * 4, exposed=exposed)
        self.assertEqual(out["targets"], {"foe": {"hit": True, "damage": 6}, "third": {"hit": False}})
        self.assertEqual((out["rolls"][0]["total"], mp - self.worker()["resources"]["mp"]), (21, 7))
        self.cast_of(self.item("enchant.furnace_scepter"), aptitude="Unkindled", affinities=[], spells=[])
        self.refused("Kindled", self.use, "enchant.furnace_scepter", exposed=exposed[:1])
        self.fresh()
        self.cast_of(self.item("enchant.disjunction_rod"))
        self.db.execute("begin")
        key = en.lasting(self.db, "foe", "foe", self.spell(), "check:fear", 2, 600)
        self.db.execute("insert into effect_basis values(?,?,?,?,?,?,?)", self.basis(key))
        self.db.commit()
        look = dict(effect=key, distance_m=10, observed="attested")
        out = self.use("enchant.disjunction_rod", [10, 1], **look)
        self.assertTrue(out["dispelled"])
        self.assertEqual((out["opposition"]["challenger"], self.rows("id='%s'" % key)), (15, []))

    def spell(self):
        from engine.catalogue_map import SPELLS
        return ref(next(s for s, p in SPELLS.items() if "fear" in (p["program"].get("scopes") or {}) and c.record(self.db, ref(s), {"spell"})["tier"] in (1, 2)))

    def basis(self, key):
        row = self.rows("id='%s'" % key)[0]
        entry = c.record(self.db, ref(row["spell"]), {"spell"})
        cols = [r[1] for r in self.db.execute("pragma table_info(effect_basis)")]
        values = dict(effect=key, tier=entry["tier"], currents=k.encode(sorted(entry["currents"])), attribute=2, proficiency=0, affinity=0, modifier=0)
        return tuple(values[n] for n in cols)


class Places(Base):
    def test_effects_fixed_in_the_scene(self):
        for key in ("enchant.mist_cloak", "enchant.witness_lamp", "enchant.root_hook", "enchant.silent_screen", "enchant.unseen_pavilion",
                    "enchant.procession_of_echoes", "enchant.tempest_bell", "enchant.sailkeeper", "enchant.harbor_anchor",
                    "enchant.orchard_covenant", "enchant.living_span"):
            with self.subTest(key=key):
                self.fresh()
                work = en.WORKS[key[8:]]
                self.cast_of(self.item(key))
                out = self.use(key, at="the marked spot", **(dict(distance_m=5) if "range_m" in work else {}))
                self.assertEqual({n: out[n] for n in work["place"]}, work["place"])
                shown = [x["item"] for x in professions.item_states(self.db, "pc") if x["effect_on"] == "this place"]
                self.assertEqual(shown, [key])
                self.assertEqual(bool([x for x in professions.item_states(self.db, "foe") if x["effect_on"] == "this place"]), not work["place"].get("illusion"))
                self.round_trip()
                if work["form"] == "fixture":                                     # taken up: what it sustained ends
                    self.tx("move_item", lot="bound", count=1, location="carried")
                    self.assertEqual((self.rows(), self.db.execute("select count(*) from feature").fetchone()[0]), ([], 0))
                    self.refused("not in use", self.use, key, at="nowhere")
                else:
                    self.tx("advance", actor=None, public=None, seconds=work["seconds"])
                    self.assertEqual(self.db.execute("select count(*) from feature").fetchone()[0], 0)

    def test_stasis_reinforcement_and_tempering(self):
        self.cast_of(self.item("enchant.stasis_casket"))
        out = self.use("enchant.stasis_casket", occupant="foe")
        self.refused("cannot act", self.check, who="foe")
        self.round_trip()
        self.tx("advance", actor=None, public=None, seconds=out["seconds"])
        self.check(who="foe")
        self.cast_of(self.item("enchant.foundation_rune"))
        wall = self.dm("introduce_object", place="fixture.place", label="Old wall", object="surface", material="stone", hp=11, public=True)["feature"]
        hp = lambda: tuple(self.db.execute("select hp,hp_max from feature where id=?", (wall,)).fetchone())
        self.use("enchant.foundation_rune", feature=wall)
        self.assertEqual(hp(), (22, 22))
        self.refused("already reinforced", self.use, "enchant.foundation_rune", feature=wall)
        self.round_trip()
        self.db.execute("begin"); self.db.execute("update feature set hp=7 where id=?", (wall,)); self.db.commit()
        self.tx("move_item", lot="bound", count=1, location="carried")
        self.assertEqual(hp(), (4, 11))


class Gate(shops.RealModeShops):
    for _name in [n for n in dir(shops.RealModeShops) if n.startswith("test_")]:
        locals()[_name] = None
    del _name

    def test_threshold_gate_joins_two_charged_fixtures(self):
        key, pc = "enchant.threshold_gate", c.load(self.db, "pc")
        far = self.db.execute("SELECT id FROM canon WHERE kind='place' AND id!=? ORDER BY id", (pc["place"]["id"],)).fetchone()[0]
        for lot, at in (("bound", pc["place"]["id"]), ("twin", far)):
            pc["gear"].append(dict(entry=ref("item.wash_basin"), lot=lot, count=1, location="ground/" + at, quality="masterwork", enchants=[ref(key)],
                                   energy={key: dict(at=k.state(self.db)["seconds"], charges=1, elapsed=0, active=False)}))
        self.db.execute("begin"); e.save(self.db, "pc", pc); self.db.commit()
        self.dm(dict(op="advance", seconds=60))                                  # this world's own event comes first
        while self.db.execute("SELECT 1 FROM pending").fetchone():
            guard = scope.guard(self.db)
            row = self.db.execute("SELECT * FROM pending ORDER BY at,id").fetchone()
            ident = json.loads(row["body"]).get("id")
            terms = {"deadline": lambda: dict(ending=world.item(self.db, ident, "quest")["deadline"]["ending"]),
                     "milestone": lambda: dict(effect=dict(feature="access", value="open"))}.get(row["kind"], dict)()
            self.dm(dict(op="settle_pending", id=row["id"], basis="reviewed", guard=guard, **terms))
        go = lambda **kw: self.dm(dict(op="use_binding", actor="pc", lot="bound", binding=ref(key), reason="Synthetic use", public=True,
                                       scene=dict(confirmed=list(en.WORKS["threshold_gate"]["needs"]), partner="twin", distance_m=900, travellers=["pc"]) | kw))
        for wrong in (dict(distance_m=1001), dict(partner="bound"), dict(travellers=[]), dict(confirmed=[])):
            with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                go(**wrong)
        self.assertEqual(go()["outcomes"][0]["arrived"], ["pc"])
        pc = c.load(self.db, "pc")
        self.assertEqual((pc["place"]["id"], [bindings.energy_at(self.db, eq.lot(pc, lot), ref(key))["charges"] for lot in ("bound", "twin")]), (far, [0, 0]))
        portable.validate(self.db)


class Techniques(Base):
    def shop(self):
        self.dm("introduce_facility", id="atelier", type=ref("artifice_shop"), place=ref("fixture.place"), operator="pc", grade="basic", batch_limit=4,
                slots=1, operational=True)
        self.dm("grant_facility", id="permit", facility="atelier", principal="pc", grantor="pc", begins=k.state(self.db)["seconds"])
        return dict(kind="fixed", id="atelier", type=ref("artifice_shop"), grant="permit")

    PLAIN = {"mirror_guard": "shield.round", "clear_thought": "item.travel_cloak", "reinforced_harness": "armor.leather", "glacial_plate": "armor.leather",
             "reservoir_i": "focus.arcane_lens_sphere", "reservoir_ii": "focus.arcane_lens_sphere", "forged_memory": "item.tongs",
             "steady_heart": "item.work_tunic", "deflection_band": "item.work_gloves", "ward_of_the_last_breath": "item.travel_cloak"}

    def work(self, keys):
        station = self.shop()
        for key in keys:
            with self.subTest(key=key):
                data = professions.recipe(self.db, ref(key))
                plan, name = data["production"], key[8:]
                vessel = VESSEL[en.WORKS[name]["form"]][0] if name in en.WORKS else self.PLAIN.get(name, "weapon.longsword")
                self.person("pc", stats={"INT": 7, "SPI": 7, "VIT": 7}, recipes=[ref(key)], projects={},
                            skills={"Enchanting": {"allocated": 3, "earned_units": 0}},
                            gear=[dict(entry=ref(vessel), count=1, lot="vessel", location="carried", quality="masterwork")]
                            + [q.put(dict(entry=line["entry"], lot=f"stock{n}", location="carried"), q.amount(line)) for n, line in enumerate(data["inputs"])])
                actor = self.worker(); actor["resources"].update(c.derived(self.db, actor)["maxima"]); mp = actor["resources"]["mp"]
                e.save(self.db, "pc", actor)
                self.assertEqual(self.tx("start_project", project="work", recipe=ref(key), station=station, vessel="vessel", quality="masterwork", batch=1)["spent_mp"], plan["mp"])
                self.assertEqual([g for g in self.worker()["gear"] if eq.identity(g).startswith("stock")], [])          # the whole bill, no more
                self.assertEqual(mp - self.worker()["resources"]["mp"], plan["mp"])
                self.tx("work_project", project="work", seconds=data["work_seconds"])
                done = self.tx("finish_project", project="work", faces=[20])
                self.assertEqual(done["status"], "complete")
                g = eq.lot(self.worker(), "vessel")
                self.assertEqual(g["enchants"], [ref("enchant." + name)])
                state = g.get("energy", {}).get("enchant." + name)
                if state: self.assertEqual(state["charges"], 0)                                              # a new binding is empty
        self.assertEqual(len(set(keys)), 25)
        self.round_trip()

    def test_techniques_one(self):
        self.work((
            "binding.night_ink", "binding.duskweave", "binding.darkglass", "binding.unremarkable_finish",
            "binding.false_face_brooch", "binding.mirror_guard", "binding.ghost_edge", "binding.hidden_compartment",
            "binding.dread_seal", "binding.vanishing_mantle", "binding.unseen_pavilion", "binding.procession_of_echoes",
            "binding.everglow", "binding.sanitary_vessel", "binding.merciful_band", "binding.beacon_lens",
            "binding.clear_thought", "binding.purity_basin", "binding.witness_lamp", "binding.restorative_reliquary",
            "binding.hallowed_threshold", "binding.hearthstone", "binding.ember_key", "binding.firesafe_apron",
            "binding.smith_s_hand"))

    def test_techniques_two(self):
        self.work((
            "binding.cinder_compass", "binding.thermal_shunt", "binding.kiln_heart", "binding.smoke_draw",
            "binding.furnace_scepter", "binding.solar_crucible", "binding.cool_cup", "binding.winter_lining",
            "binding.clear_condenser", "binding.rime_treads", "binding.thawing_clasp", "binding.gill_pendant",
            "binding.preserver_chest", "binding.mist_cloak", "binding.harbor_anchor", "binding.stasis_casket",
            "binding.plumb_charm", "binding.mason_s_measure", "binding.surefoot_sole", "binding.ore_needle",
            "binding.seismic_plate", "binding.mineral_sieve", "binding.unyielding_shield", "binding.foundation_rune",
            "binding.deepwork_frame"))

    def test_techniques_three(self):
        self.work((
            "binding.draught_fan", "binding.dryweave", "binding.quiet_sole", "binding.wind_vane", "binding.speaking_horn",
            "binding.fallcatch_ring", "binding.windstep_boots", "binding.echo_chamber", "binding.sailkeeper",
            "binding.sky_harness", "binding.tempest_bell", "binding.seed_keeper", "binding.herbal_lens", "binding.graft_knife",
            "binding.calm_rein", "binding.trail_locket", "binding.briar_guard", "binding.root_hook", "binding.pollinator_frame",
            "binding.adaptation_cloak", "binding.orchard_covenant", "binding.living_span", "binding.true_mark",
            "binding.sentinel_chime", "binding.lens_of_appraisal"))

    def test_techniques_four(self):
        self.work((
            "binding.force_grip", "binding.spatial_pouch", "binding.disjunction_rod", "binding.spatial_coffer",
            "binding.threshold_gate", "binding.silent_screen", "binding.physician_s_rest", "binding.tempering_frame",
            "binding.cold_archive", "binding.consecrated_edge", "binding.huntsman_s_point", "binding.keen_edge",
            "binding.piercing_point", "binding.ember_edge", "binding.winter_edge", "binding.thunder_edge", "binding.force_edge",
            "binding.reinforced_harness", "binding.reservoir_i", "binding.reservoir_ii", "binding.forged_memory",
            "binding.glacial_plate", "binding.steady_heart", "binding.deflection_band", "binding.ward_of_the_last_breath"))


    def test_tempering_frame_aids_one_smithing_project(self):
        ci.import_production(self.db, ROOT / "review/Caldris-Final-Catalogue-Additions-v0.1.zip")
        self.dm("introduce_facility", id="smithy", type=ref("forge"), place=ref("fixture.place"), operator="pc", grade="basic", batch_limit=4, slots=1, operational=True)
        self.dm("grant_facility", id="pass", facility="smithy", principal="pc", grantor="pc", begins=k.state(self.db)["seconds"])
        totals = []
        for frame in (False, True):
            recipe = ref("recipe.weapon.dagger")
            data = professions.recipe(self.db, recipe)
            self.assertEqual(data["skill"], "Smithing")
            self.cast_of(self.item("enchant.tempering_frame"), *[q.put(dict(entry=line["entry"], lot=f"stock{n}", location="carried"), q.amount(line)) for n, line in enumerate(data["inputs"])],
                         recipes=[recipe], projects={})
            self.tx("start_project", project="blade", recipe=recipe, station=dict(kind="fixed", id="smithy", type=ref("forge"), grant="pass"), quality="standard", batch=1)
            if frame:
                self.use("enchant.tempering_frame", project="blade")
                self.refused("name one working project|insufficient", self.use, "enchant.tempering_frame", project="blade")
            self.tx("work_project", project="blade", seconds=data["work_seconds"])
            totals.append(self.tx("finish_project", project="blade", faces=[12]) and json.loads(self.db.execute("select result from dice order by rowid desc limit 1").fetchone()[0])[0]["result"]["total"])
        self.assertEqual(totals[1] - totals[0], 2)


if __name__ == "__main__":
    unittest.main()
