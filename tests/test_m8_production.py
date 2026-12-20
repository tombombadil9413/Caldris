"""Batch P1: every pinned manufacturing recipe runs end to end through the existing production handlers."""
import copy
import json
import unittest
from pathlib import Path
import test_m4
from engine import author, catalogue_integration as ci, catalogue_map as cm, characters as c, encounter, spells
from engine import equipment as eq, kernel as k, quantities as q

ROOT = Path(__file__).resolve().parents[1]
FACILITIES = ("forge", "woodshop", "sewing_bench", "leather_shop", "jewel_bench", "artifice_shop", "bindery", "glassworks", "kiln")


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
        shop = "fixture.workshop." + json.loads(data["catalogue_source"])["facility"]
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
        self.assertEqual(len(cm.CRAFT), 149)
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
            "recipe.item.blanket", "recipe.item.bowstring", "recipe.item.canvas_sack", "recipe.item.clean_dressing_bundle",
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
        self.assertNotIn("recipe.item.clay_jug", cm.CRAFT)              # Pottery is not a registered skill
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
        with self.assertRaisesRegex(ValueError, "recipe needs executable terms"):
            self.tx("learn_recipe", source="Synthetic instruction", recipe={"id": "recipe.item.clay_jug", "version": 1})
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


if __name__ == "__main__":
    unittest.main()
