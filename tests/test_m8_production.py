"""Batches P1, P2 and P3: every pinned manufacturing recipe and alchemical formula runs end to end through the existing
production handlers, and every mapped consumable through use_item."""
import copy
import json
import unittest
from unittest import mock
from pathlib import Path
import test_m4
from engine import author, catalogue_integration as ci, catalogue_map as cm, characters as c, encounter, spells
from engine import equipment as eq, kernel as k, professions, quantities as q

ROOT = Path(__file__).resolve().parents[1]
FACILITIES = ("forge", "woodshop", "sewing_bench", "leather_shop", "jewel_bench", "artifice_shop", "bindery", "glassworks", "kiln",
              "alchemy_bench", "alchemy_lab")


SCROLLS = ("scroll_light", "scroll_gust", "scroll_alarm")   # written, paid for and read in test_m8_workings.py


class Manufacturing(unittest.TestCase):
    setUp_m4 = test_m4.M4.setUp
    tx = test_m4.M4.tx
    make = test_m4.M4.make

    def setUp(self):
        self.setUp_m4()
        spells.import_dm(self.db, ROOT / "dm/Caldris-v0.2.zip")         # scroll dependencies
        eq.import_equipment(self.db, ROOT / "review/Caldris-Equipment-Materials-v0.1.zip")
        ci.import_production(self.db, ROOT / "review/Caldris-Final-Catalogue-Additions-v0.1.zip")
        # Synthetic workshops: the catalogue names facilities but authors no workshop records (an authoring request).
        bench = k.lookup(self.db, "fixture.equipment")
        shops = []
        for name in FACILITIES:
            shop = copy.deepcopy(bench)
            shop["id"] = "fixture.workshop." + name
            shop["data"]["workshop"] = dict(facility=name, grade="basic", batch_limit=4)
            shops.append(shop)
        author.author_import(self.db, shops)

    def stock(self, who, recipe):
        actor = c.load(self.db, who)
        data = k.lookup(self.db, recipe["id"])["data"]
        shop = "fixture.workshop." + data["facility"]
        actor["gear"].append(dict(entry={"id": shop, "version": 1}, count=1))
        for n, line in enumerate(data["inputs"]):
            actor["gear"].append(q.put(dict(entry=line["entry"], lot=f"stock{n}"), q.amount(line) * 3))
        actor["skills"][data["skill"]] = {"allocated": 3, "earned_units": 0}  # a trained crafter
        actor["carried_g"] = eq.mass(self.db, actor)
        encounter.save(self.db, who, actor)
        return shop

    def held(self, who, key):
        return sum(q.amount(g) for g in c.load(self.db, who)["gear"] if g["entry"]["id"] == key)

    def test_every_pinned_recipe_produces_its_output(self):
        self.assertEqual(len(cm.CRAFT), 150)
        PINNED = (
            "recipe.armor.boiled_leather_cuirass", "recipe.armor.brigandine", "recipe.armor.chainmail", "recipe.armor.clothing",
            "recipe.armor.coat_of_plates", "recipe.armor.full_plate", "recipe.armor.gambeson", "recipe.armor.half_harness",
            "recipe.armor.hide_jerkin", "recipe.armor.lamellar_cuirass", "recipe.armor.layered_felt_armor",
            "recipe.armor.leather", "recipe.armor.mail_hauberk", "recipe.armor.mail_shirt", "recipe.armor.padded_coat",
            "recipe.armor.partial_plate", "recipe.armor.quilted_vest", "recipe.armor.reinforced_leather",
            "recipe.armor.scale_vest", "recipe.armor.segmented_harness", "recipe.armor.studded_leather_coat",
            "recipe.armor.tournament_harness", "recipe.focus.aquamarine_sphere", "recipe.focus.arcane_lens_sphere",
            "recipe.focus.ash_channeling_staff", "recipe.focus.basalt_rod", "recipe.focus.blackwood_shadow_staff",
            "recipe.focus.blank_practitioner_grimoire", "recipe.focus.botanical_folio", "recipe.focus.bronze_ritual_bell",
            "recipe.focus.clear_quartz_sphere", "recipe.focus.copper_ritual_bowl", "recipe.focus.copper_storm_wand",
            "recipe.focus.crystal_binding_lattice", "recipe.focus.emberglass_rod", "recipe.focus.ice_quartz_wand",
            "recipe.focus.iron_geomantic_scepter", "recipe.focus.ivory_control_scepter", "recipe.focus.livingwood_wand",
            "recipe.focus.obsidian_meditation_talisman", "recipe.focus.obsidian_scepter", "recipe.focus.prismatic_wand",
            "recipe.focus.quartz_mnemonic_talisman", "recipe.focus.research_folio", "recipe.focus.resonant_sphere",
            "recipe.focus.silver_prayer_talisman", "recipe.focus.silver_purification_scepter", "recipe.focus.smokestone_sphere",
            "recipe.focus.stone_binding_tablet", "recipe.focus.sunwood_healing_staff", "recipe.focus.willow_precision_wand",
            "recipe.focus.yew_ritual_staff", "recipe.item.arrow", "recipe.item.backpack", "recipe.item.barrel",
            "recipe.item.bedroll", "recipe.item.belt_pouch", "recipe.item.blank_ledger", "recipe.item.blank_notebook",
            "recipe.item.blanket", "recipe.item.bowstring", "recipe.item.canvas_sack", "recipe.item.clay_jug", "recipe.item.clean_dressing_bundle",
            "recipe.item.crossbow_bolt", "recipe.item.formal_robe", "recipe.item.fur_lined_coat", "recipe.item.glass_bottle",
            "recipe.item.glass_vial", "recipe.item.grappling_hook", "recipe.item.hand_crossbow_bolt",
            "recipe.item.hemp_rope_10_m", "recipe.item.hemp_rope_30_m", "recipe.item.hooded_mantle", "recipe.item.leather_belt",
            "recipe.item.leather_boots", "recipe.item.linen_bandage_roll", "recipe.item.linen_shirt", "recipe.item.lockbox",
            "recipe.item.mortar_and_pestle", "recipe.item.one_person_tent", "recipe.item.scroll_case", "recipe.item.silk_scarf",
            "recipe.item.sling_stone", "recipe.item.small_chest", "recipe.item.smith_hammer", "recipe.item.soft_shoes",
            "recipe.item.splint_set", "recipe.item.tarp", "recipe.item.tent_peg_set", "recipe.item.torch",
            "recipe.item.travel_cloak", "recipe.item.travel_trunk", "recipe.item.two_person_tent", "recipe.item.walking_pole",
            "recipe.item.waterskin_empty", "recipe.item.wicker_basket", "recipe.item.winter_mittens", "recipe.item.wool_cap",
            "recipe.item.wool_trousers", "recipe.item.work_gloves", "recipe.item.work_tunic", "recipe.shield.buckler",
            "recipe.shield.heater", "recipe.shield.hide_shield", "recipe.shield.kite_shield", "recipe.shield.pavise",
            "recipe.shield.round", "recipe.shield.tower", "recipe.shield.wicker_shield", "recipe.weapon.bardiche",
            "recipe.weapon.battleaxe", "recipe.weapon.boar_spear", "recipe.weapon.club", "recipe.weapon.composite_bow",
            "recipe.weapon.cudgel", "recipe.weapon.cutlass", "recipe.weapon.dagger", "recipe.weapon.estoc",
            "recipe.weapon.falchion", "recipe.weapon.glaive", "recipe.weapon.greataxe", "recipe.weapon.greatsword",
            "recipe.weapon.halberd", "recipe.weapon.hand_crossbow", "recipe.weapon.handaxe", "recipe.weapon.heavy_crossbow",
            "recipe.weapon.javelin", "recipe.weapon.knife", "recipe.weapon.knuckle_guards", "recipe.weapon.light_crossbow",
            "recipe.weapon.longbow", "recipe.weapon.longsword", "recipe.weapon.mace", "recipe.weapon.maul",
            "recipe.weapon.military_fork", "recipe.weapon.morningstar", "recipe.weapon.parrying_dagger",
            "recipe.weapon.pick_hammer", "recipe.weapon.pike", "recipe.weapon.quarterstaff", "recipe.weapon.rapier",
            "recipe.weapon.shortbow", "recipe.weapon.shortsword", "recipe.weapon.sickle", "recipe.weapon.sling",
            "recipe.weapon.spear", "recipe.weapon.throwing_knife", "recipe.weapon.trident", "recipe.weapon.warhammer",
        )
        self.assertEqual(set(PINNED), set(cm.CRAFT))
        self.assertIn("Pottery", c.SKILLS)                               # player-approved trade skill (Clay Jug)
        for n, key in enumerate(PINNED):
            with self.subTest(recipe=key):
                who = f"smith{n}"
                self.make(who)
                recipe = {"id": key, "version": 1}
                data = k.lookup(self.db, key)["data"]
                src = json.loads(data["catalogue_source"])
                shop = self.stock(who, recipe)
                output = data["outputs"][0]["entry"]["id"]
                before = {line["entry"]["id"]: self.held(who, line["entry"]["id"]) for line in data["inputs"]}
                self.tx("learn_recipe", actor=who, source="Synthetic instruction", recipe=recipe)
                self.tx("start_project", actor=who, project="p", recipe=recipe, station=shop, quality="standard", batch=1)
                self.tx("work_project", actor=who, project="p", seconds=src["base_work_minutes"] * 60)
                # A rank-3, attribute-0 crafter has +3: DC 25 succeeds only by the natural-20 degree shift.
                self.tx("finish_project", actor=who, project="p", faces=[20 if src["base_dc"] > 22 else 19])
                self.assertEqual(self.held(who, output), q.SCALE * data["outputs"][0]["count"])
                for line in data["inputs"]:
                    self.assertEqual(before[line["entry"]["id"]] - self.held(who, line["entry"]["id"]), q.amount(line))

    def test_changed_source_row_and_unmapped_recipe_fail_closed(self):
        # Every catalogue formula is pinned since M8 section 7, so one pin is withheld to show the refusal.
        with mock.patch.dict(cm.ALCHEMY), self.assertRaisesRegex(ValueError, "recipe needs executable terms"):
            del cm.ALCHEMY["alchemy.scroll_light"]
            self.tx("learn_recipe", source="Synthetic instruction", recipe={"id": "alchemy.scroll_light", "version": 1})
        data = k.lookup(self.db, "recipe.weapon.dagger")["data"]
        tampered = dict(data, catalogue_source=data["catalogue_source"].replace('"base_dc":15', '"base_dc":5'))
        with self.assertRaisesRegex(ValueError, "needs production mapping review"):
            cm.production_plan({"id": "recipe.weapon.dagger", "version": 1}, tampered)
        self.make("other")
        recipe = {"id": "recipe.weapon.dagger", "version": 1}
        self.stock("other", recipe)
        actor = c.load(self.db, "other")                                   # holds a kiln as well as the forge
        actor["gear"].append(dict(entry={"id": "fixture.workshop.kiln", "version": 1}, count=1))
        actor["carried_g"] = eq.mass(self.db, actor)
        encounter.save(self.db, "other", actor)
        self.tx("learn_recipe", actor="other", source="Synthetic instruction", recipe=recipe)
        with self.assertRaisesRegex(ValueError, "facility or batch capacity mismatch"):
            self.tx("start_project", actor="other", project="p", recipe=recipe, station="fixture.workshop.kiln", quality="standard", batch=1)
        plan = cm.production_plan({"id": "recipe.weapon.dagger", "version": 1}, data)
        self.assertEqual((plan["type"], plan["attribute"], plan["base_dc"], plan["severe"]), ("craft", "STR", 15, "lose_inputs"))


class Alchemy(Manufacturing):
    """P2: formulas at the approved tier DC and work time, standard quality, per-unit draft MP (R-M8-07 pending)."""
    test_every_pinned_recipe_produces_its_output = None
    test_changed_source_row_and_unmapped_recipe_fail_closed = None

    def brewer(self, key, aptitude="Kindled"):
        # SPI 1 gives the 16 MP a tier V formula needs; same two attribute points as the M4 draft.
        doc = {**test_m4.draft(), "stats": {"STR": 0, "AGI": 0, "VIT": 0, "INT": 1, "SPI": 1, "CHA": 0}, "gear": [],
               "skill_ranks": {"Alchemy": 1}, "aptitude": aptitude}
        if aptitude == "Unkindled":
            doc.update(affinities=[], spells=[])
        self.tx("edit_draft", actor=key, changes=doc, public=None)
        self.tx("confirm_draft", actor=key, draft_revision=k.state(self.db)["revision"], confirm=True, public=None)

    CHOICES = {"alchemy.antivenom_basic": "river adder", "alchemy.sound_bead": "two horn calls", "alchemy.verdant_adapt": "sight"}

    def brew(self, who, key, batch=1, shop=None):
        recipe = {"id": key, "version": 1}
        shop = shop or self.stock(who, recipe)
        self.tx("learn_recipe", actor=who, source="Synthetic instruction", recipe=recipe)
        return recipe, shop, self.tx("start_project", actor=who, project="p", recipe=recipe, station=shop, quality="standard", batch=batch,
                                      **self.fixed(who, key))

    def fixed(self, who, key):
        choice = c.load(self.db, who)["place"]["id"] if key == "alchemy.farstep" else self.CHOICES.get(key)
        return {"imprint": choice} if choice else {}

    def test_every_pinned_formula_brews_its_consumable(self):
        FORMULAS = (
            "alchemy.antivenom_basic", "alchemy.arcane_lens", "alchemy.arcane_step", "alchemy.beast_speech", "alchemy.cleanser",
            "alchemy.cleansing_draught", "alchemy.clear_ink", "alchemy.cold_resist", "alchemy.cooling_salve", "alchemy.dusk_eye",
            "alchemy.endurance_elixir", "alchemy.farstep", "alchemy.field_clot", "alchemy.fire_burst", "alchemy.fire_ward",
            "alchemy.firebreak", "alchemy.flash_bead", "alchemy.force_cell", "alchemy.freeze_burst", "alchemy.frost_patch",
            "alchemy.frost_ward", "alchemy.healing_elixir", "alchemy.healing_major", "alchemy.heat_resist", "alchemy.heat_stone",
            "alchemy.herbal_poultice", "alchemy.ice_bridge", "alchemy.insect_balm", "alchemy.leather_wax", "alchemy.lock_trace",
            "alchemy.lung_tonic", "alchemy.mirror_skin", "alchemy.monolith_seal", "alchemy.night_salve", "alchemy.quiet_mind",
            "alchemy.regrowth_elixir", "alchemy.renewal_salve", "alchemy.repair_resin", "alchemy.resin_patch",
            "alchemy.restoration_elixir", "alchemy.restorative", "alchemy.river_breath", "alchemy.root_tangle",
            "alchemy.sanctuary_incense", "alchemy.seed_surge", "alchemy.settling_tea", "alchemy.shadow_body",
            "alchemy.shadow_pass", "alchemy.sky_current", "alchemy.smoke_veil", "alchemy.soft_step", "alchemy.sound_bead",
            "alchemy.stamina_tonic", "alchemy.starfire_ampoule", "alchemy.steadfast", "alchemy.steady_hand", "alchemy.still_dust",
            "alchemy.stone_grip", "alchemy.stone_guard", "alchemy.stone_skin", "alchemy.storm_beacon", "alchemy.storm_dash",
            "alchemy.track_chalk", "alchemy.trail_eyes", "alchemy.venom_veil", "alchemy.verdant_adapt", "alchemy.verdant_refuge",
            "alchemy.ward_break", "alchemy.warming_balm", "alchemy.water_clear", "alchemy.willow_draught", "alchemy.windlift",
            "alchemy.windstride", "alchemy.winter_seed", "alchemy.worldshade",
        )
        self.assertEqual(set(FORMULAS) | {"alchemy." + x for x in SCROLLS}, set(cm.ALCHEMY))
        self.assertEqual(len(FORMULAS), 75)
        for n, key in enumerate(FORMULAS):
            with self.subTest(formula=key):
                who = f"brewer{n}"
                self.brewer(who)
                data = k.lookup(self.db, key)["data"]
                src = json.loads(k.lookup(self.db, data["formula_source"]["id"])["data"]["catalogue_source"])
                p = src["production"]
                shop = self.stock(who, {"id": key, "version": 1})
                before = {line["entry"]["id"]: self.held(who, line["entry"]["id"]) for line in data["inputs"]}
                mp = c.load(self.db, who)["resources"]["mp"]
                _, _, started = self.brew(who, key, shop=shop)
                self.assertEqual((started["required_seconds"], started["spent_mp"]), (p["work_minutes"] * 60, p["production_mana_cost_draft"]))
                self.assertEqual(c.load(self.db, who)["resources"]["mp"], mp - p["production_mana_cost_draft"])
                self.tx("work_project", actor=who, project="p", seconds=p["work_minutes"] * 60)
                # INT 1 + rank 3 = +4: DC 26 succeeds only through the natural-20 degree shift.
                done = self.tx("finish_project", actor=who, project="p", faces=[20 if p["base_dc"] > 23 else 19])
                # R-M8-07(b): an exceptional or extraordinary result improves one grade above the standard target.
                improved = done["last_degree"] in ("exceptional success", "extraordinary success")
                self.assertEqual((done["status"], done["quality"]), ("complete", "fine" if improved else "standard"))
                self.assertEqual(self.held(who, src["id"]), q.SCALE)
                for line in data["inputs"]:
                    self.assertEqual(before[line["entry"]["id"]] - self.held(who, line["entry"]["id"]), q.amount(line))

    def test_batch_time_mana_and_qualified_source(self):
        # alchemy.restorative: three units take 15 min x (1 + 0.6 + 0.6) rounded up to whole minutes, three full ingredient
        # sets and three times the per-unit draft MP; an extraordinary result improves exactly one grade.
        self.brewer("b")
        key = "alchemy.restorative"
        data = k.lookup(self.db, key)["data"]
        p = json.loads(k.lookup(self.db, data["formula_source"]["id"])["data"]["catalogue_source"])["production"]
        _, _, started = self.brew("b", key, batch=3)
        self.assertEqual(started["required_seconds"], -(-p["work_minutes"] * 60 * 22 // 600) * 60)
        self.assertEqual(started["spent_mp"], 3 * p["production_mana_cost_draft"])
        self.tx("work_project", actor="b", project="p", seconds=started["required_seconds"])
        done = self.tx("finish_project", actor="b", project="p", faces=[20])
        self.assertEqual((done["last_degree"], done["quality"]), ("extraordinary success", "fine"))
        # R-M8-07(b): a masterwork target raises the recipe DC by the shared QUALITY_DC step (+9).
        self.brewer("m")
        clot = {"id": "alchemy.field_clot", "version": 1}
        self.tx("learn_recipe", actor="m", source="Synthetic instruction", recipe=clot)
        self.stock("m", clot)
        mw = self.tx("start_project", actor="m", project="mw", recipe=clot,
                     station="fixture.workshop.alchemy_bench", quality="masterwork", batch=1)
        self.tx("work_project", actor="m", project="mw", seconds=mw["required_seconds"])
        near = self.tx("finish_project", actor="m", project="mw", faces=[10])
        self.assertEqual(near["rolls"][0]["dc"], professions.recipe(self.db, clot)["production"]["base_dc"] + 9)
        # Unkindled: a mana-free formula is open to them; a magic-dependent one has no qualified source and is refused.
        self.brewer("u", "Unkindled")
        _, _, free = self.brew("u", "alchemy.field_clot")
        self.assertEqual(free["spent_mp"], 0)
        self.brewer("u3", "Unkindled")
        with self.assertRaisesRegex(ValueError, "insufficient personal mana"):
            self.brew("u3", key)
        # R-M8-07(c): a Kindled donor charges an approved reservoir and hands it over; the Unkindled brewer may then
        # fund the magical bill from it, with an explicit limit. A shortfall is never taken from vitality.
        f = k.lookup(self.db, "fixture.focus")
        f["version"] = 2
        f["data"].update(reservoir_mp=10, charge_seconds_per_mp=60)
        author.author_import(self.db, [f])
        donor = c.load(self.db, "b")
        donor["gear"].append(dict(entry={"id": "fixture.focus", "version": 2}, lot="amber", count=1))
        donor["carried_g"] = eq.mass(self.db, donor)
        encounter.save(self.db, "b", donor)
        self.tx("rest", actor="b", public=None, seconds=28800, safe=True)
        self.tx("charge_reservoir", actor="b", focus={"id": "fixture.focus", "version": 2}, lot="amber", amount=3, seconds=180)
        self.tx("transfer_item", actor="b", lot="amber", new_lot="gift", count=1, target="u3")
        recipe = {"id": key, "version": 1}
        with self.assertRaisesRegex(ValueError, "insufficient personal mana"):     # limit 1 leaves 1 MP unfunded
            self.tx("start_project", actor="u3", project="p", recipe=recipe, station="fixture.workshop.alchemy_bench",
                    quality="standard", batch=1, reservoirs=[{"focus": "gift", "limit": 1}])
        paid = self.tx("start_project", actor="u3", project="p", recipe=recipe, station="fixture.workshop.alchemy_bench",
                       quality="standard", batch=1, reservoirs=[{"focus": "gift", "limit": 2}])
        self.assertEqual((paid["spent_mp"], c.load(self.db, "u3")["charges"]), (2, {"gift": 1}))

    def test_unpinned_and_changed_formulas_fail_closed(self):
        self.make("s")
        # Every catalogue formula is pinned since M8 section 7, so one pin is withheld to show the refusal.
        for key in ("alchemy.scroll_light",):
            with mock.patch.dict(cm.ALCHEMY), self.assertRaisesRegex(ValueError, "recipe needs executable terms"):
                del cm.ALCHEMY[key]
                self.tx("learn_recipe", actor="s", source="Synthetic instruction", recipe={"id": key, "version": 1})
        data = k.lookup(self.db, "alchemy.field_clot")["data"]
        formula = k.lookup(self.db, "consumable.field_clot")["data"]
        changed = dict(formula, catalogue_source=formula["catalogue_source"].replace('"base_dc":5', '"base_dc":4'))
        with self.assertRaisesRegex(ValueError, "needs production mapping review"):
            cm.production_plan({"id": "alchemy.field_clot", "version": 1}, data, changed)
        with self.assertRaisesRegex(ValueError, "unreviewed production terms"):
            cm.production_plan({"id": "alchemy.field_clot", "version": 1}, dict(data, work_seconds=1), formula)


class Consumables(Manufacturing):
    """P3: reviewed use programs. Restoration through the M4 use primitive; typed effects on the user otherwise."""
    test_every_pinned_recipe_produces_its_output = None
    test_changed_source_row_and_unmapped_recipe_fail_closed = None
    RESTORE = {"consumable.restorative": ([4], 6), "consumable.healing_major": ([3, 4], 10),
               "consumable.healing_elixir": ([2, 2, 2], 10), "consumable.restoration_elixir": ([1] * 5, 10),
               "consumable.stamina_tonic": ([2, 3], 5)}

    def give(self, who, key, lot="dose", quality="standard", count=1):
        actor = c.load(self.db, who)
        actor["gear"].append(q.put(dict(entry={"id": key, "version": 1}, lot=lot, quality=quality), count * q.SCALE))
        actor["carried_g"] = eq.mass(self.db, actor)
        encounter.save(self.db, who, actor)

    def set_pool(self, who, pool, value):
        actor = c.load(self.db, who)
        actor["resources"][pool] = value
        encounter.save(self.db, who, actor)

    def effects(self, who, key):
        return [dict(r) for r in self.db.execute("select e.channel,e.power,s.due from effect e join scheduled s on s.id=e.expiry "
                                                 "where e.target=? and e.spell=? order by e.channel", (who, key))]

    def use(self, who, key, lot="dose", faces=(), **kw):
        if cm.CONSUMABLE_PROGRAMS[key].get("application"):
            kw["safe"] = True
        return self.tx("use_item", actor=who, lot=lot, faces=faces, **kw)

    def test_every_mapped_consumable_applies_its_program(self):
        MAPPED = (
            "consumable.arcane_lens", "consumable.cold_resist", "consumable.cooling_salve", "consumable.fire_ward",
            "consumable.frost_ward", "consumable.healing_elixir", "consumable.healing_major", "consumable.heat_resist",
            "consumable.herbal_poultice", "consumable.leather_wax", "consumable.lock_trace", "consumable.quiet_mind", "consumable.restoration_elixir",
            "consumable.restorative", "consumable.settling_tea", "consumable.soft_step", "consumable.stamina_tonic",
            "consumable.steadfast", "consumable.steady_hand", "consumable.stone_grip", "consumable.stone_guard",
            "consumable.stone_skin", "consumable.storm_dash", "consumable.trail_eyes", "consumable.warming_balm",
            "consumable.willow_draught", "consumable.windstride",
        )
        from test_m8_consumables import SECTION3
        self.assertEqual(set(MAPPED) | SECTION3 | {"consumable." + x for x in SCROLLS}, set(cm.CONSUMABLE_PROGRAMS))
        for n, key in enumerate(MAPPED):
            with self.subTest(consumable=key):
                who = f"user{n}"
                self.make(who)
                self.give(who, key)
                prog = cm.CONSUMABLE_PROGRAMS[key]
                if "wear_treatment" in prog:
                    self.give(who, "item.leather_boots", "boots", count=1)
                    before = k.state(self.db)["seconds"]
                    out = self.use(who, key, target_lot="boots")
                    now = k.state(self.db)["seconds"]
                    self.assertEqual(now - before, 600)
                    self.assertEqual(out, {"treated": "boots", "expires": now + 86400})
                    self.assertEqual(eq.lot(c.load(self.db, who), "boots")["leather_wax_until"], out["expires"])
                elif "use" in prog:
                    pool = prog["use"]["pool"]
                    faces, rolled = self.RESTORE[key]
                    self.set_pool(who, pool, 2)
                    out = self.use(who, key, faces=faces)
                    self.assertEqual((out["pool"], out["restored"]), (pool, rolled))
                    self.assertEqual(c.load(self.db, who)["resources"][pool], 2 + rolled)
                else:
                    start = k.state(self.db)["seconds"]
                    out = self.use(who, key)
                    now = k.state(self.db)["seconds"]
                    self.assertEqual(now - start, prog["application"])
                    want = sorted((e["op"] + ":" + e["channel"], e["flat"], now + e["seconds"]) for e in prog["effects"])
                    self.assertEqual([(r["channel"], r["power"], r["due"]) for r in self.effects(who, key)], want)
                    self.assertEqual(sorted(out["effects"]), [w[0] for w in want])
                self.assertEqual(out.get("not_modelled", []), sorted(prog["blocked"]))
                self.assertEqual(self.held(who, key), 0)                       # the dose is consumed

    def test_quality_scales_only_the_declared_field(self):
        self.give("pc", "consumable.windstride", "fine_dose", "masterwork")      # duration-scaled: 60 s x 1.5
        self.give("pc", "consumable.trail_eyes", "fine_eyes", "masterwork")      # not scaled: stays 2 h
        self.give("pc", "consumable.restorative", "crude", "crude")              # healing x 0.5, rounded down
        now = k.state(self.db)["seconds"]
        self.use("pc", "consumable.windstride", lot="fine_dose")
        self.assertEqual(self.effects("pc", "consumable.windstride")[0]["due"], k.state(self.db)["seconds"] + 90)
        self.assertEqual(self.effects("pc", "consumable.windstride")[0]["power"], 2)        # value unchanged
        self.use("pc", "consumable.trail_eyes", lot="fine_eyes")
        self.assertEqual(self.effects("pc", "consumable.trail_eyes")[0]["due"], k.state(self.db)["seconds"] + 7200)
        self.set_pool("pc", "hp", 2)
        self.assertEqual(self.use("pc", "consumable.restorative", lot="crude", faces=[5])["restored"], 3)   # (5+2) x 0.5
        self.assertGreaterEqual(k.state(self.db)["seconds"], now)

    def test_check_bonus_is_scoped_and_expended(self):
        import test_m8_spells as sp
        self.give("pc", "consumable.trail_eyes")
        effect = self.use("pc", "consumable.trail_eyes")["effects"]["check:fresh_tracks"]["effect_id"]
        check = sp.CheckModifiers.check.__get__(self)
        with self.assertRaisesRegex(ValueError, "effect does not cover this skill"):
            check("pc", "Stealth", [effect], [10])
        self.assertEqual(check("pc", "Survival", [], [10], attribute="VIT")["total"], 10)
        self.assertEqual(check("pc", "Survival", [effect], [10], attribute="VIT")["total"], 12)
        self.assertEqual(self.effects("pc", "consumable.trail_eyes"), [])        # one check, then expended
        with self.assertRaisesRegex(ValueError, "does not apply"):
            check("pc", "Survival", [effect], [10], attribute="VIT")

    def test_resistance_ward_stride_and_no_stacking(self):
        self.give("pc", "consumable.heat_resist", "heat")
        self.use("pc", "consumable.heat_resist", lot="heat")
        actor = c.load(self.db, "pc")
        from test_m3 import HARM
        self.assertEqual(encounter.damage(self.db, "pc", actor, 10, "fire", dict(HARM), None), 5)   # D08 resistant: half
        self.assertEqual(encounter.damage(self.db, "pc", actor, 10, "cold", dict(HARM), None), 10)  # other types untouched
        self.give("pc", "consumable.stone_guard", "guard")
        self.give("pc", "consumable.stone_skin", "skin")
        self.use("pc", "consumable.stone_guard", lot="guard")
        self.assertEqual(encounter.protection(self.db, "pc", "ward:physical"), 2)
        self.use("pc", "consumable.stone_skin", lot="skin")                       # QA-007: weaker dose, stronger kept
        self.assertEqual(encounter.protection(self.db, "pc", "ward:physical"), 2)
        self.give("pc", "consumable.storm_dash", "dash")
        self.use("pc", "consumable.storm_dash", lot="dash")
        self.assertEqual(encounter.protection(self.db, "pc", "stride:ordinary"), 5)
        encounter.audit_world(self.db)
        from engine import portable
        portable.validate(self.db)

    def test_application_time_lockout_and_fail_closed(self):
        self.give("pc", "consumable.stone_skin", "skin")
        with self.assertRaisesRegex(ValueError, "safe nonstrenuous activity required"):
            self.tx("use_item", lot="skin")
        self.give("pc", "consumable.stamina_tonic", "tonic", count=2)
        self.set_pool("pc", "sp", 0)
        self.assertEqual(self.use("pc", "consumable.stamina_tonic", lot="tonic", faces=[1, 1])["restored"], 2)
        self.assertEqual(self.use("pc", "consumable.stamina_tonic", lot="tonic")["restored"], 0)   # within 10 min: no effect
        self.assertEqual(self.held("pc", "consumable.stamina_tonic"), 0)                         # but still consumed
        for key, why in (("consumable.fire_burst", "missing executable consumable"), ("consumable.scroll_light", "maker's record")):
            self.give("pc", key, key)
            with self.assertRaisesRegex(ValueError, why):
                self.tx("use_item", lot=key)
        data = k.lookup(self.db, "consumable.trail_eyes")["data"]
        with self.assertRaisesRegex(ValueError, "needs consumable mapping review"):
            cm.consumable_program({"id": "consumable.trail_eyes", "version": 1},
                                  dict(data, catalogue_source=data["catalogue_source"].replace("+2", "+3")))


if __name__ == "__main__":
    unittest.main()
