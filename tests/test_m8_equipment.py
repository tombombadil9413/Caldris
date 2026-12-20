"""Batch E1: every catalogue equipment profile through the engine paths that execute it (master spec VIII)."""
import json
import unittest
from pathlib import Path
import test_m8_spells as sp
from test_m3 import HARM, HYBRID
from test_m8_spells import ref, TRAIL
from engine import catalogue_map as cm, characters as c, encounter, equipment as eq, kernel as k, quantities as q

ROOT = Path(__file__).resolve().parents[1]
SKILL = {"bladed": "Bladed Weapons", "blunt": "Blunt Weapons", "polearms": "Polearms", "archery": "Archery", "unarmed": "Unarmed"}


class Equipment(sp.M3):
    def setUp(self):
        super().setUp()
        eq.import_equipment(self.db, ROOT / "review/Caldris-Equipment-Materials-v0.1.zip")

    def data(self, key):
        return k.lookup(self.db, key)["data"]

    def hold(self, who, key, location, quality=None, lot=None, count=1):
        actor = c.load(self.db, who)
        line = q.put(dict(entry={"id": key, "version": k.lookup(self.db, key)["version"]}, location=location,
                          lot=lot or key.replace(".", "_")), count * q.SCALE)
        if quality:
            line["quality"] = quality
        actor["gear"].append(line)
        actor["carried_g"] = eq.mass(self.db, actor)
        encounter.save(self.db, who, actor)
        return line["entry"]

    def strike(self, who, target, weapon, faces, **kw):
        d = self.data(weapon["id"])
        p = d["profile"]
        skill = SKILL[p["skill"]]
        attr = "AGI" if skill == "Archery" else "STR"
        if p.get("effective_range_m") and skill == "Archery":
            kw.setdefault("distance_m", p["effective_range_m"])
        kw.setdefault("attribute", attr)
        return self.op(dict(op="attack", actor=who, target=target, reason="Synthetic contest", weapon=weapon, skill=skill,
                            modifier=0, advantage=False, disadvantage=False, harm=HARM, public=True, **kw), list(faces) + TRAIL)

    def test_every_weapon_hits_with_its_authored_dice_and_proficiency(self):
        WEAPONS = (
            "weapon.dagger", "weapon.shortsword", "weapon.rapier", "weapon.longsword", "weapon.battleaxe", "weapon.mace",
            "weapon.warhammer", "weapon.club", "weapon.spear", "weapon.greatsword", "weapon.greataxe", "weapon.maul",
            "weapon.halberd", "weapon.pike", "weapon.glaive", "weapon.quarterstaff", "weapon.sling", "weapon.shortbow",
            "weapon.longbow", "weapon.light_crossbow", "weapon.heavy_crossbow", "weapon.throwing_knife", "weapon.javelin",
            "weapon.cudgel", "weapon.knife", "weapon.falchion", "weapon.cutlass", "weapon.estoc", "weapon.parrying_dagger",
            "weapon.sickle", "weapon.handaxe", "weapon.pick_hammer", "weapon.morningstar", "weapon.trident",
            "weapon.boar_spear", "weapon.bardiche", "weapon.military_fork", "weapon.composite_bow", "weapon.hand_crossbow",
            "weapon.knuckle_guards",
        )
        self.assertEqual(len(WEAPONS), 40)
        for n, key in enumerate(WEAPONS):
            with self.subTest(weapon=key):
                d = self.data(key)
                self.assertEqual(cm.equipment_facets("weapon", d)[1].keys() >= set(), True)
                who, target = f"w{n}", f"t{n}"
                self.make(who)
                self.make(target)
                weapon = self.hold(who, key, "both" if d["profile"]["hands"] == 2 else "right")
                if d["profile"].get("ammunition_id"):
                    self.hold(who, d["profile"]["ammunition_id"], "pouch", count=3)
                heavy = "heavy" in d["properties"]                              # STR 0 < +2: disadvantage
                faces = ([15, 15] if heavy else [15]) + [1] * d["damage"]["count"]
                out = self.strike(who, target, weapon, faces, **({"distance_m": d["profile"]["effective_range_m"], "thrown": True, "attribute": "AGI" if "finesse" in d["properties"] else "STR"}
                                  if "thrown" in d["properties"] and SKILL[d["profile"]["skill"]] != "Archery" and n % 2 else {}))
                self.assertEqual((out["hit"], out["damage"]), (True, d["damage"]["count"]))   # all ones, no damage bonus at STR 0
                if d["profile"].get("ammunition_id"):
                    self.assertEqual(q.amount(eq.lot(c.load(self.db, who), d["profile"]["ammunition_id"].replace(".", "_"))), 2 * q.SCALE)

    def test_weapon_properties(self):
        for who in ("a", "t", "plated"):
            self.make(who)
        self.hold("plated", "armor.chainmail", "torso")                    # DR 4
        hammer = self.hold("a", "weapon.warhammer", "right")               # penetration 2
        self.assertEqual(self.strike("a", "plated", hammer, [15, 8])["damage"], 6)
        self.make("b")
        mace = self.hold("b", "weapon.mace", "right")                      # penetration 1
        self.assertEqual(self.strike("b", "plated", mace, [15, 6])["damage"], 3)
        self.make("h")
        maul = self.hold("h", "weapon.maul", "both")                       # heavy: the lower of two d20s
        self.assertFalse(self.strike("h", "t", maul, [18, 3])["hit"])
        self.make("f")
        rapier = self.hold("f", "weapon.rapier", "right")                  # finesse permits AGI
        self.assertTrue(self.strike("f", "t", rapier, [15, 1], attribute="AGI")["hit"])
        self.make("v")
        sword = self.hold("v", "weapon.longsword", "right")
        with self.assertRaisesRegex(ValueError, "invalid attack attribute"):
            self.strike("v", "t", sword, [15, 1], attribute="AGI")
        self.make("v2")
        both = self.hold("v2", "weapon.longsword", "both")                 # versatile: d8 -> d10 with both hands
        self.assertEqual(self.strike("v2", "t", both, [15, 10])["damage"], 10)
        with self.assertRaises(AssertionError):                            # one-handed it is still a d8
            self.strike("v", "t", sword, [15, 10])
        self.make("g")
        with self.assertRaisesRegex(ValueError, "two hands required"):
            self.hold("g", "weapon.greatsword", "right")
        self.make("bow")
        longbow = self.hold("bow", "weapon.longbow", "both")
        with self.assertRaisesRegex(ValueError, "no accessible ammunition"):
            self.strike("bow", "t", longbow, [15, 15, 1])
        self.hold("bow", "item.arrow", "pouch")
        with self.assertRaisesRegex(ValueError, "beyond maximum range"):
            self.strike("bow", "t", longbow, [15, 15, 1], distance_m=201)
        self.make("p")
        self.hold("p", "weapon.quarterstaff", "both")                     # defensive: parry costs 1 SP
        sp0 = c.load(self.db, "p")["resources"]["sp"]
        self.strike("a", "p", hammer, [15, 1], reaction="parry", defending_item={"id": "weapon.quarterstaff", "version": 1})
        self.assertEqual(c.load(self.db, "p")["resources"]["sp"], sp0 - 1)

    def test_reload_spends_the_movement_opportunity(self):
        for who in ("x", "t"):
            self.make(who)
        bow = self.hold("x", "weapon.light_crossbow", "both", lot="xbow")
        self.hold("x", "item.crossbow_bolt", "pouch", count=5)
        self.assertTrue(self.strike("x", "t", bow, [15, 1])["hit"])        # outside battle: reloading is incidental
        self.assertTrue(self.strike("x", "t", bow, [15, 1])["hit"])
        order = self.op(dict(op="start_battle", actors=["x", "t"], tie_order=["x", "t"], public=True), [20, 1])["order"]
        self.assertEqual(order[0], "x")
        self.assertTrue(self.strike("x", "t", bow, [15, 1])["hit"])
        self.assertTrue(eq.lot(c.load(self.db, "x"), "xbow")["unloaded"])
        self.op(dict(op="move", actor="x", meters=1, public=True))
        with self.assertRaisesRegex(ValueError, "unused movement"):
            self.op(dict(op="reload", actor="x", weapon_lot="xbow", public=True))
        self.op(dict(op="end_turn", actor="x", public=True))
        self.op(dict(op="end_turn", actor="t", public=True))
        with self.assertRaisesRegex(ValueError, "reload before firing"):
            self.strike("x", "t", bow, [15, 1])
        self.op(dict(op="reload", actor="x", weapon_lot="xbow", public=True))
        with self.assertRaisesRegex(ValueError, "movement|meters|integer"):
            self.op(dict(op="move", actor="x", meters=1, public=True))     # the movement opportunity is spent
        self.assertTrue(self.strike("x", "t", bow, [15, 1])["hit"])
        self.hold("x", "weapon.dagger", "pouch", lot="dg")
        with self.assertRaisesRegex(ValueError, "hold the weapon"):
            self.op(dict(op="reload", actor="x", weapon_lot="dg", public=True))
        with self.assertRaisesRegex(ValueError, "unused movement"):        # fired again: unloaded, movement already spent
            self.op(dict(op="reload", actor="x", weapon_lot="xbow", public=True))
        self.op(dict(op="end_battle", actor="x", resolution="truce", reason="Synthetic end", public=True))
        self.op(dict(op="reload", actor="x", weapon_lot="xbow", public=True))   # outside battle: no movement cost
        with self.assertRaisesRegex(ValueError, "nothing to reload"):
            self.op(dict(op="reload", actor="x", weapon_lot="xbow", public=True))

    def test_concealable_weapon_gives_advantage_to_conceal_it(self):
        self.make("s")
        self.hold("s", "weapon.dagger", "pouch", lot="dg")
        self.hold("s", "weapon.longsword", "pouch", lot="ls")
        out = self.op(dict(op="character_check", actor="s", attribute="AGI", skill="Sleight of Hand", modifier=0, dc=10,
                           stakes="Synthetic stakes", public=True, concealing="dg"), [4, 17])
        self.assertTrue(out["success"] if "success" in out else out["total"] >= 10)
        with self.assertRaisesRegex(ValueError, "concealable"):
            self.op(dict(op="character_check", actor="s", attribute="AGI", skill="Sleight of Hand", modifier=0, dc=10,
                         stakes="Synthetic stakes", public=True, concealing="ls"), [4])

    def test_every_armor_applies_its_dr_and_strength_rule(self):
        ARMOR = (
            "armor.clothing", "armor.gambeson", "armor.leather", "armor.reinforced_leather", "armor.chainmail",
            "armor.brigandine", "armor.partial_plate", "armor.full_plate", "armor.quilted_vest", "armor.padded_coat",
            "armor.hide_jerkin", "armor.layered_felt_armor", "armor.boiled_leather_cuirass", "armor.studded_leather_coat",
            "armor.scale_vest", "armor.lamellar_cuirass", "armor.mail_shirt", "armor.mail_hauberk", "armor.coat_of_plates",
            "armor.segmented_harness", "armor.half_harness", "armor.tournament_harness",
        )
        self.assertEqual(len(ARMOR), 22)
        self.make("a")
        sword = self.hold("a", "weapon.longsword", "right")
        for n, key in enumerate(ARMOR):
            with self.subTest(armor=key):
                d = self.data(key)
                who = f"r{n}"
                self.make(who)
                self.hold(who, key, "torso")
                self.assertEqual(self.strike("a", who, sword, [15, 8])["damage"], max(0, 8 - d["dr"]))
                actor = c.load(self.db, who)
                move = 10 - (2 if d["dr"] >= 5 else 0)                     # heavy: -2 m without Armor Handling
                if d.get("min_str") is not None and d["min_str"] > 0:     # STR 0 below the minimum: half movement
                    move //= 2
                self.assertEqual(eq.movement(self.db, actor, 10), move)
                stealth = eq.impaired_check(self.db, actor, {"skill": "Stealth"})
                self.assertEqual(stealth, (-2 if 3 <= d["dr"] <= 4 else 0, d["dr"] >= 5 or (d.get("min_str") or 0) > 0))

    def test_every_shield_adds_defense_when_it_can_intercept(self):
        SHIELDS = (
            "shield.buckler", "shield.round", "shield.heater", "shield.tower", "shield.wicker_shield", "shield.hide_shield",
            "shield.kite_shield", "shield.pavise",
        )
        self.make("a")
        sword = self.hold("a", "weapon.longsword", "right")
        for n, key in enumerate(SHIELDS):
            with self.subTest(shield=key):
                d = self.data(key)
                who = f"s{n}"
                self.make(who)
                self.hold(who, key, "left")
                dc = 10 + d["defense"]
                self.assertFalse(self.strike("a", who, sword, [dc - 1], interceptable=True)["hit"])
                self.assertTrue(self.strike("a", who, sword, [dc - 1, 1], interceptable=False)["hit"])   # rear: no shield
                self.assertTrue(self.strike("a", who, sword, [dc, 1], interceptable=True)["hit"])
                move = 10 - d["profile"]["movement_penalty_m"]
                if d["min_str"] > 0:                                        # VIII.3 insufficient STR, as for armor
                    move //= 2
                self.assertEqual(eq.movement(self.db, c.load(self.db, who), 10), move)
                self.assertEqual(eq.impaired_check(self.db, c.load(self.db, who), {"skill": "Athletics"})[1], d["min_str"] > 0)
        self.make("blocker")
        self.hold("blocker", "shield.round", "left")
        self.assertTrue(self.strike("a", "blocker", sword, [13, 1], interceptable=True)["hit"])        # DC 12
        self.assertFalse(self.strike("a", "blocker", sword, [13], interceptable=True, reaction="shield_block",
                                     defending_item={"id": "shield.round", "version": 1})["hit"])   # block doubles: DC 14

    def test_every_focus_aids_only_its_function_current_and_active_use(self):
        FOCUSES = (
            "focus.ash_channeling_staff", "focus.yew_ritual_staff", "focus.blackwood_shadow_staff",
            "focus.sunwood_healing_staff", "focus.emberglass_rod", "focus.ice_quartz_wand", "focus.basalt_rod",
            "focus.copper_storm_wand", "focus.livingwood_wand", "focus.prismatic_wand", "focus.willow_precision_wand",
            "focus.ivory_control_scepter", "focus.obsidian_scepter", "focus.silver_purification_scepter",
            "focus.iron_geomantic_scepter", "focus.clear_quartz_sphere", "focus.smokestone_sphere", "focus.aquamarine_sphere",
            "focus.resonant_sphere", "focus.arcane_lens_sphere", "focus.blank_practitioner_grimoire", "focus.research_folio",
            "focus.botanical_folio", "focus.silver_prayer_talisman", "focus.obsidian_meditation_talisman",
            "focus.quartz_mnemonic_talisman", "focus.copper_ritual_bowl", "focus.bronze_ritual_bell",
            "focus.stone_binding_tablet", "focus.crystal_binding_lattice",
        )
        self.assertEqual(len(FOCUSES), 30)
        for n, key in enumerate(FOCUSES):
            with self.subTest(focus=key):
                p = self.data(key)["profile"]
                covers, blocked = cm.equipment_facets("focus", self.data(key))
                who = f"f{n}"
                self.make(who)
                self.hold(who, key, "neck" if p["hands"] == 0 else "right", quality="masterwork", lot="focus")
                fn, cur = p["quality_check_function"], p["compatible_currents"]
                currents = ["Arcane"] if cur == ["any"] else cur
                actor = c.load(self.db, who)
                self.assertEqual(eq.focus_bonus(self.db, actor, fn, currents), 3)             # masterwork +3
                self.assertEqual(eq.focus_bonus(self.db, actor, "other_function", currents), 0)
                if cur != ["any"]:
                    self.assertEqual(eq.focus_bonus(self.db, actor, fn, ["Storm" if cur != ["Storm"] else "Flame"]), 0)
                actor["gear"][-1]["location"] = "backpack"                    # not in active use
                self.assertEqual(eq.focus_bonus(self.db, actor, fn, currents), 0)
                self.assertEqual(("focus:" + fn in covers), fn in cm.FOCUS_FUNCTIONS)

    def roll_modifier(self, out, why):
        rec = next(r for r in out["rolls"] if r.get("terms", {}).get("stakes") == why or r.get("why") == why)
        return rec["terms"]["modifier"] if "terms" in rec else rec

    def test_focus_reaches_each_wired_check(self):
        # Concentration character check: an any-current staff in hand.
        self.make("cc")
        base = self.op(dict(op="character_check", actor="cc", attribute="SPI", skill="Concentration", modifier=0, dc=10,
                            stakes="Synthetic stakes", public=True), [10])["total"]
        self.hold("cc", "focus.ash_channeling_staff", "right", quality="masterwork")
        self.assertEqual(self.op(dict(op="character_check", actor="cc", attribute="SPI", skill="Concentration", modifier=0, dc=10,
                                      stakes="Synthetic stakes", public=True), [10])["total"], base + 3)
        # Spell modification control: an any-current scepter aids a declared modification of the fixture hybrid.
        def modified(who):
            out = self.op(dict(op="cast", actor=who, target=who, spell=HYBRID, distance_m=0, requirements=[], vitality=False,
                               public=True, modification="fixture variant", binary="threshold", harm=HARM), [10, 1, 1, 1])
            return next(r for r in out["rolls"] if r.get("reason") == "Spell modification or Overcast control")["modifier"]
        for who in ("plain", "mod"):
            self.make(who)
        self.hold("mod", "focus.ivory_control_scepter", "right", quality="masterwork")
        self.assertEqual(modified("mod"), modified("plain") + 3)
        # Research stage (theory): a research folio of any current.
        def theory(who):
            self.op(dict(op="research", actor=who, project="p", stage="concept", spell=ref("radiance.light"), seconds=0,
                         reason="Synthetic research", public=True))
            out = self.op(dict(op="research", actor=who, project="p", stage="theory", seconds=0, dc=10, binary="threshold",
                               reason="Synthetic research", public=True), [10])
            return out["rolls"][0]["modifier"]
        for who in ("r0", "r1"):
            self.make(who)
        self.hold("r1", "focus.research_folio", "right", quality="masterwork")
        self.assertEqual(theory("r1"), theory("r0") + 3)
        # Learning: a blank practitioner grimoire of any current, at the completion roll.
        def study(who):
            out = self.op(dict(op="study_spell", actor=who, spell=ref("radiance.light"), method="independent", seconds=10**6,
                               source="Synthetic study", public=True), [10])
            return next(r for r in out["rolls"] if r.get("reason") == "Learn spell")["modifier"]
        for who in ("l0", "l1"):
            self.make(who)
        self.hold("l1", "focus.blank_practitioner_grimoire", "right", quality="masterwork")
        self.assertEqual(study("l1"), study("l0") + 3)

    def test_concentration_focus_uses_the_maintained_spells_currents(self):
        # Fixed in E1: maintenance after damage passed no currents, so a current-specific focus never applied.
        mask = ref("umbra.mask_presence")
        self.make("a")
        sword = self.hold("a", "weapon.longsword", "right")
        mods = []
        for who, worn in (("m0", False), ("m1", True)):
            sp.CheckModifiers.learn(self, who, [mask])
            if worn:
                self.hold(who, "focus.obsidian_meditation_talisman", "neck", quality="masterwork")   # handless: worn
            sp.CheckModifiers.put(self, who, mask)
            out = self.strike("a", who, sword, [15, 8, 10])
            mods.append(next(r for r in out["rolls"] if r.get("reason") == "Maintain concentration")["modifier"])
        self.assertEqual(mods[1], mods[0] + 3)

    def test_every_item_and_material_is_an_exact_inventory_unit(self):
        ITEMS = (
            "item.bread", "item.hardtack_ration", "item.dried_meat_ration", "item.cheese_portion", "item.dried_fruit_pouch",
            "item.fresh_fruit", "item.vegetable_bundle", "item.grain_sack", "item.flour_sack", "item.salted_fish",
            "item.ale_serving", "item.waterskin_full", "item.tea_portion", "item.honey_jar", "item.cooking_spice_pouch",
            "item.linen_shirt", "item.wool_trousers", "item.work_tunic", "item.travel_cloak", "item.hooded_mantle",
            "item.leather_boots", "item.soft_shoes", "item.work_gloves", "item.winter_mittens", "item.wool_cap",
            "item.broad_hat", "item.leather_belt", "item.silk_scarf", "item.formal_robe", "item.fur_lined_coat",
            "item.belt_pouch", "item.backpack", "item.canvas_sack", "item.small_chest", "item.travel_trunk",
            "item.wicker_basket", "item.waterskin_empty", "item.clay_jug", "item.glass_vial", "item.glass_bottle",
            "item.scroll_case", "item.map_tube", "item.coin_purse", "item.lockbox", "item.barrel", "item.bedroll",
            "item.blanket", "item.one_person_tent", "item.two_person_tent", "item.tarp", "item.hemp_rope_10_m",
            "item.hemp_rope_30_m", "item.grappling_hook", "item.tent_peg_set", "item.tinderbox", "item.torch",
            "item.oil_lantern", "item.lamp_oil_flask", "item.walking_pole", "item.folding_camp_stool", "item.quill",
            "item.ink_vial", "item.paper_sheet", "item.parchment_sheet", "item.blank_notebook", "item.blank_ledger",
            "item.wax_seal_kit", "item.chalk_stick", "item.slate_tablet", "item.measuring_cord", "item.compass",
            "item.sighting_rule", "item.sand_timer", "item.pocket_abacus", "item.drawing_kit", "item.smith_hammer",
            "item.tongs", "item.hand_anvil", "item.file_set", "item.hand_saw", "item.chisel_set", "item.wood_plane",
            "item.awl", "item.sewing_kit", "item.leather_punch", "item.jeweler_pliers", "item.mortar_and_pestle",
            "item.hand_drill", "item.carving_knife", "item.whetstone", "item.linen_bandage_roll",
            "item.clean_dressing_bundle", "item.suture_kit", "item.splint_set", "item.medical_forceps", "item.medical_knife",
            "item.physician_bag", "item.wash_basin", "item.graduated_cup", "item.balance_scale", "item.retort", "item.funnel",
            "item.sieve", "item.mixing_bowl", "item.reagent_rack", "item.pickaxe", "item.shovel", "item.spade",
            "item.mattock", "item.hatchet", "item.sickle_tool", "item.fishing_line_kit", "item.fishing_net",
            "item.field_snare_cord", "item.harvest_basket", "item.miner_lamp", "item.hand_bellows", "item.crowbar",
            "item.mallet", "item.brush_set", "item.cooking_pot", "item.frying_pan", "item.wooden_spoon", "item.table_knife",
            "item.clay_plate", "item.wooden_cup", "item.water_bucket", "item.soap_bar", "item.candle", "item.broom",
            "item.scrub_brush", "item.wooden_chair", "item.work_table", "item.mattress", "item.door_lock", "item.arrow",
            "item.crossbow_bolt", "item.hand_crossbow_bolt", "item.sling_stone", "item.quiver", "item.bolt_case",
            "item.bowstring", "item.scabbard", "item.weapon_oil", "item.armor_repair_kit", "item.shield_strap", "item.saddle",
            "item.saddlebags", "item.halter", "item.horseshoe_set",
        )
        MATERIALS = (
            "material.iron", "material.steel", "material.copper", "material.tin", "material.bronze", "material.silver",
            "material.gold", "material.mithril", "material.adamantine", "material.lead", "material.oak", "material.ash",
            "material.yew", "material.willow", "material.pine", "material.cedar", "material.blackwood", "material.sunwood",
            "material.livingwood", "material.ironwood", "material.linen", "material.wool", "material.cotton", "material.silk",
            "material.hemp", "material.leather", "material.rawhide", "material.fur", "material.sinew", "material.horsehair",
            "material.granite", "material.slate", "material.basalt", "material.limestone", "material.clay", "material.sand",
            "material.obsidian", "material.flint", "material.quartz", "material.salt", "material.arcane_crystal",
            "material.emberglass", "material.ice_quartz", "material.smokestone", "material.resonant_crystal",
            "material.aquamarine", "material.amethyst", "material.moonstone", "material.garnet", "material.diamond",
            "material.yarrow", "material.willow_bark", "material.mint", "material.sage", "material.comfrey",
            "material.valerian", "material.glowmoss", "material.frost_fern", "material.emberroot", "material.veilcap",
            "material.bone", "material.horn", "material.ivory", "material.feathers", "material.beeswax", "material.tallow",
            "material.fish_oil", "material.spider_silk", "material.shell", "material.venom_sample", "material.paper",
            "material.parchment", "material.glass", "material.charcoal", "material.resin", "material.pitch",
            "material.plant_oil", "material.alcohol", "material.ink", "material.lime",
        )
        self.assertEqual((len(ITEMS), len(MATERIALS)), (150, 80))
        self.make("porter")
        for key in ITEMS + MATERIALS:
            with self.subTest(item=key):
                d = self.data(key)
                kind = k.lookup(self.db, key)["kind"]
                covers, blocked = cm.equipment_facets(kind, d)
                actor = c.load(self.db, "porter")
                actor["gear"] = [q.put(dict(entry={"id": key, "version": k.lookup(self.db, key)["version"]}, lot="unit"), 2 * q.SCALE)]
                actor["carried_g"] = eq.mass(self.db, actor)
                encounter.save(self.db, "porter", actor)                    # validated as an inventory lot
                self.assertEqual(c.load(self.db, "porter")["carried_g"], 2 * d["mass_g"])
                self.assertEqual("contextual use" in blocked, kind == "equipment")


if __name__ == "__main__":
    unittest.main()
