"""Native M8D weapon binding consumption and the pinned staged catalogue."""
import hashlib
import json
import unittest
from unittest.mock import patch
from decimal import Decimal

from engine import author, bindings, catalogue_integration as ci, catalogue_map, characters, encounter
from engine import equipment as eq, kernel, portable, professions, quantities, spells
from test_m3 import HARM
import test_m4 as legacy

ROOT, records, ref = legacy.ROOT, legacy.records, legacy.ref

ARCHIVE = ROOT/"review/Caldris-Enchantments-v0.1.zip"


def version_one(key):
    return dict(id=key, version=1)


class Enchantments(unittest.TestCase):
    make = legacy.M4.make
    tx = legacy.M4.tx
    move = legacy.M4.move

    def setUp(self):
        legacy.M4.setUp(self)
        spells.import_dm(self.db, ROOT/"dm/Caldris-v0.2.zip")
        eq.import_equipment(self.db, ROOT/"review/Caldris-Equipment-Materials-v0.1.zip")
        ci.import_enchantments(self.db, ARCHIVE)

    def arm(self, *keys, weapon="weapon.dagger", actor="pc", quality="standard"):
        # Synthetic prebound gear tests the actual runtime consumer. Publication does
        # not supply an independent technique, authorize a workshop or grant a lot.
        sheet = characters.load(self.db, actor)
        weapon_ref = version_one(weapon)
        where = "both" if characters.record(self.db, weapon_ref, {"weapon"})["profile"]["hands"] == 2 else "right"
        line = dict(entry=weapon_ref, count=1, location=where, quality=quality,
                    enchants=[version_one("enchant."+key) for key in keys])
        sheet["gear"].append(line)
        sheet["carried_g"] = eq.mass(self.db, sheet)
        eq.validate(self.db, sheet)
        encounter.save(self.db, actor, sheet)
        return weapon_ref

    def attack(self, weapon, faces, **options):
        terms = dict(target="npc", reason="Synthetic binding control", weapon=weapon, attribute="STR",
                     skill="Bladed Weapons", modifier=0, advantage=False, disadvantage=False,
                     harm=dict(HARM, lethal=False))
        return self.tx("attack", faces=faces, **(terms | options))

    def test_all_authored_rows_and_independent_techniques(self):
        self.assertEqual(hashlib.sha256(ARCHIVE.read_bytes()).hexdigest(),
                         "4bcbafc024208f264c088ed9b286430131d8a39dd44624c28ead1c93ab0efcd7")
        archive = ci.archive_files(ARCHIVE, "MANIFEST.json", "sha256")
        rows = json.loads(archive["enchantments.json"], parse_float=Decimal)["entries"]
        self.assertEqual(len(rows), 100)
        self.assertEqual(len({r["binding_technique_id"] for r in rows}), 100)
        mapped, executable = set(), []
        for row in rows:
            with self.subTest(id=row["id"]):
                binding_ref = version_one(row["id"])
                original = characters.record(self.db, binding_ref, {"enchantment"})
                self.assertEqual(ci.source_text(row), original["catalogue_source"])
                self.assertEqual(original["item_capacity"], row["item_capacity_cost"])
                self.assertEqual(original["wearer_load"], row["personal_arcane_load"]["load"])
                technique = version_one(row["binding_technique_id"])
                staged = characters.record(self.db, technique, {"recipe"})
                self.assertEqual(staged["inputs"], ci.material_lines(row["binding"]["materials_provisional"]))
                self.assertEqual(staged["binding_source"], binding_ref)
                self.assertEqual(staged["work_seconds"], row["binding"]["base_work_hours"] * 3600)
                if row["id"] == "enchant.keen_edge":
                    # Integration (round-2 approved pairing): exactly one of the 100 techniques is executable, and
                    # only through the authorized synthetic fixed facility; the other 99 stay refused below.
                    plan = professions.recipe(self.db, technique)
                    self.assertEqual((plan["facility"], plan["fixed_required"], plan["reviewed_vessel"]),
                                     ("bench", True, {"id": "weapon.dagger", "version": 1}))
                    executable.append(row["id"])
                else:
                    with self.assertRaisesRegex(ValueError, "needs executable terms"):
                        professions.recipe(self.db, technique)
                if bindings.catalogue_effect(binding_ref, original):
                    mapped.add(row["id"])
                    self.assertIsNone(bindings.catalogue_effect(dict(binding_ref, version=2), original))
                    self.assertIsNone(bindings.catalogue_effect(binding_ref, dict(
                        original, catalogue_source=original["catalogue_source"]+" ")))
        self.assertEqual(executable, ["enchant.keen_edge"])
        # Integration: Mirror Guard and Clear Thought are native charged-reaction consumers (ITEM_REACTION_V2).
        self.assertEqual(mapped, set(bindings.CATALOGUE_BINDINGS) | {"enchant.mirror_guard", "enchant.clear_thought"})
        portable.validate(self.db)

    def test_components_do_not_roll_on_miss_or_double_on_critical(self):
        self.make("npc")
        weapon = self.arm()
        for key, element in (("ember_edge", "fire"), ("winter_edge", "cold"),
                             ("thunder_edge", "lightning"), ("force_edge", "force")):
            with self.subTest(key=key):
                actor = characters.load(self.db, "pc")
                eq.held(actor, weapon)["enchants"] = [version_one("enchant."+key)]
                eq.validate(self.db, actor)
                encounter.save(self.db, "pc", actor)
                self.assertEqual(characters.derived(self.db, actor)["arcane_load"], 0)
                out = self.attack(weapon, [1])
                self.assertFalse(out["hit"])
                self.assertEqual(len(out["rolls"]), 1)
                out = self.attack(weapon, [20, 1, 1, 3])
                self.assertEqual(out["damage"], 5)
                self.assertEqual(out["rolls"][1]["faces"], [1, 1])
                self.assertEqual(out["rolls"][2]["faces"], [3])
                self.assertEqual(out["rolls"][2]["reason"], "Binding damage: "+element)

    def test_typed_components_preserve_mundane_protection(self):
        weapon = self.arm("ember_edge")
        ci.import_population(self.db, ROOT/"review/Caldris-Final-Catalogue-Additions-v0.1.zip")
        revision = kernel.state(self.db)["revision"]
        kernel.transact(self.db, dict(id="spawn", expected_revision=revision,
                        actions=[dict(op="spawn_creature", actor="wraith", creature=version_one("creature.wraith"),
                                      place=ref("place"), name="Synthetic wraith")]), dm=True)
        result = self.attack(weapon, [20, 2, 2, 3], target="wraith", harm=dict(HARM, wound="structural", lethal=False))
        self.assertEqual(result["damage"], 5)  # Mundane 4 is halved, supernatural fire 3 is not.

    def test_consecrated_edge_is_one_flat_radiant_component_for_undead(self):
        self.make("ordinary")
        ci.import_population(self.db, ROOT/"review/Caldris-Final-Catalogue-Additions-v0.1.zip")
        self.spawn("undead", "wraith", "Synthetic target")
        weapon = self.arm("consecrated_edge")
        with self.assertRaisesRegex(ValueError, "no biological injury"):
            self.attack(weapon, [], target="undead", harm=dict(HARM, wound="acute", lethal=False))
        miss = self.attack(weapon, [1], target="undead", harm=dict(HARM, wound="structural", lethal=False))
        self.assertFalse(miss["hit"])
        self.assertEqual(len(miss["rolls"]), 1)
        undead = self.attack(weapon, [20, 2, 2], target="undead",
                             harm=dict(HARM, wound="structural", lethal=False))
        self.assertEqual(undead["damage"], 4)  # D08 halves the mundane base; radiant adds exactly two.
        self.assertEqual(len(undead["rolls"]), 2)
        ordinary = self.attack(weapon, [20, 2, 2], target="ordinary")
        self.assertEqual(ordinary["damage"], 4)
        self.assertEqual(len(ordinary["rolls"]), 2)

    def spawn(self, ident, key, name):
        revision = kernel.state(self.db)["revision"]
        return kernel.transact(self.db, dict(id=f"spawn-{ident}", expected_revision=revision,
                               actions=[dict(op="spawn_creature", actor=ident, creature=version_one("creature."+key),
                                             place=ref("place"), name=name)]), dm=True)

    def test_huntsman_edge_uses_pinned_target_and_actual_weapon_lot(self):
        self.make("sapient")
        ci.import_population(self.db, ROOT/"review/Caldris-Final-Catalogue-Additions-v0.1.zip")
        self.spawn("wolf", "wolf", "Synthetic target")
        self.spawn("giant", "giant_rat", "Synthetic target")
        self.spawn("magical", "shade_fox", "Synthetic target")
        weapon = self.arm("huntsman_s_point")
        for target, expected in (("wolf", 5), ("giant", 5), ("magical", 4), ("sapient", 4)):
            with self.subTest(target=target):
                got = self.attack(weapon, [20, 2, 2], target=target)
                self.assertEqual(got["damage"], expected)
                self.assertEqual(len(got["rolls"]), 2)
        actor = characters.load(self.db, "pc")
        line = eq.held(actor, weapon)
        line.update(lot="bound-dagger", disabled={"enchant.huntsman_s_point": "overload"})
        actor["gear"].append(dict(entry=weapon, lot="plain-dagger", location="left", count=1))
        actor["carried_g"] = eq.mass(self.db, actor)
        encounter.save(self.db, "pc", actor)
        muted = self.attack(weapon, [20, 1, 1], target="wolf", weapon_lot="bound-dagger")
        self.assertEqual(muted["damage"], 2)
        actor = characters.load(self.db, "pc")
        line = eq.lot(actor, "bound-dagger")
        line.pop("disabled")
        encounter.save(self.db, "pc", actor)
        plain = self.attack(weapon, [20, 1, 1], target="wolf", weapon_lot="plain-dagger")
        self.assertEqual(plain["damage"], 2)
        actor = characters.load(self.db, "pc")
        eq.lot(actor, "bound-dagger")["condition"] = 0
        encounter.save(self.db, "pc", actor)
        with self.assertRaisesRegex(ValueError, "unavailable weapon lot"):
            self.attack(weapon, [], target="wolf", weapon_lot="bound-dagger")
        with self.assertRaisesRegex(ValueError, "unknown inventory lot"):
            self.attack(weapon, [], target="wolf", weapon_lot="foreign-dagger")

    def test_weapon_target_classification_uses_reviewed_revision(self):
        entry = dict(id="creature.synthetic", version=2)
        target = dict(creature=dict(entry=entry))
        row = dict(id=entry["id"], revision=2, category="wildlife", living=True,
                   intelligence_label="animal_or_directive")
        # A later sealed revision is verified by the creature source owner.
        with patch("engine.creatures.source", return_value=row) as read:
            self.assertEqual(eq.weapon_target_family(self.db, target), "natural_beast")
            read.assert_called_once_with(self.db, entry)
        with patch("engine.creatures.source", return_value=dict(row, revision=1)):
            with self.assertRaisesRegex(ValueError, "source identity mismatch"):
                eq.weapon_target_family(self.db, target)
        with patch("engine.creatures.source", side_effect=ValueError("unreviewed creature source")):
            with self.assertRaisesRegex(ValueError, "unreviewed creature source"):
                eq.weapon_target_family(self.db, target)

    def test_shared_steady_heart_hook_uses_exact_worn_lot_and_cause(self):
        actor = characters.load(self.db, "pc")
        binding = version_one("enchant.steady_heart")
        line = dict(entry=version_one("item.work_tunic"), count=1, location="torso",
                    lot="first-tunic", enchants=[binding])
        actor["gear"].append(line)
        purpose = "resist_supernatural_fear"
        scope = bindings.item_scope(self.db, actor, "first-tunic", binding, purpose)
        self.assertEqual(scope, dict(purpose=purpose, skills=("any",), contexts=("resistance",),
                                     attributes=None, grant="bonus", amount=2, against="fear",
                                     excludes=(), group=None, cause="supernatural_fear",
                                     capability=("bonus", purpose, ("resistance",), "fear", "supernatural_fear")))
        actor["gear"].append(dict(line, lot="second-tunic"))
        actor["aptitude"] = "Unkindled"  # The pinned self-sustaining binding permits it.
        self.assertEqual(bindings.item_scope(self.db, actor, "second-tunic", binding, purpose), scope)
        for lot, requested, reason in (("foreign", purpose, "unknown inventory lot"),
                                       ("first-tunic", "ordinary_fear", "no such item scope")):
            with self.assertRaisesRegex(ValueError, reason):
                bindings.item_scope(self.db, actor, lot, binding, requested)
        for wrong in (dict(location="pouch"), dict(location="fingers"),
                      dict(entry=ref("equipment")), dict(condition=0),
                      dict(disabled={binding["id"]: "overload"})):
            with self.subTest(wrong=wrong):
                original = line.copy()
                line.update(wrong)
                with self.assertRaisesRegex(ValueError, "incompatible worn vessel|inactive or suppressed"):
                    bindings.item_scope(self.db, actor, "first-tunic", binding, purpose)
                line.clear()
                line.update(original)

        line["enchants"] = []
        with self.assertRaisesRegex(ValueError, "binding not on the claimed lot"):
            bindings.item_scope(self.db, actor, "first-tunic", binding, purpose)
        wrong_revision = dict(binding, version=2)
        line["enchants"] = [wrong_revision]
        with self.assertRaisesRegex(ValueError, "unreviewed item scope revision"):
            bindings.item_scope(self.db, actor, "first-tunic", wrong_revision, purpose)
        line["enchants"] = [binding]
        self.db.execute("BEGIN")
        try:
            row = kernel.lookup(self.db, binding["id"], 1)
            row["data"]["catalogue_source"] += " "
            self.db.execute("UPDATE content SET body=? WHERE id=? AND version=1",
                            (kernel.encode(row), binding["id"]))
            with self.assertRaisesRegex(ValueError, "unreviewed item scope source"):
                bindings.item_scope(self.db, actor, "first-tunic", binding, purpose)
        finally:
            self.db.rollback()

    def test_passive_armor_load_dr_and_resistance_keep_separate_scopes(self):
        self.make("npc")
        actor = characters.load(self.db, "pc")
        armor = dict(entry=version_one("armor.clothing"), count=1, location="torso", quality="fine",
                     enchants=[version_one("enchant.reinforced_harness"), version_one("enchant.glacial_plate")])
        actor["gear"].append(armor)
        actor["carried_g"] = eq.mass(self.db, actor)
        eq.validate(self.db, actor)
        encounter.save(self.db, "pc", actor)
        self.assertEqual(characters.derived(self.db, actor)["arcane_load"], 10)
        _, dr = eq.primary_armor(self.db, actor)
        base = characters.record(self.db, armor["entry"], {"armor"})["dr"] + 1  # fine workmanship
        self.assertEqual(dr, base + 1)
        result = self.tx("trauma", actor="npc", target="pc", reason="Synthetic cold test", category="traumatic",
                         components=[dict(type="cold", count=0, sides=4, flat=8, armor=True,
                                          traits=["resistant"])], harm=dict(HARM, lethal=False))
        self.assertEqual(result["damage"], (8-dr)//2)
        result = self.tx("trauma", actor="npc", target="pc", reason="Synthetic cold test", category="traumatic",
                         components=[dict(type="cold", count=0, sides=4, flat=8, armor=True, traits=[])],
                         harm=dict(HARM, lethal=False))
        self.assertEqual(result["damage"], (8-dr)//2)
        self.tx("move_item", lot="armor.clothing", count=1, location="right")
        self.assertEqual(characters.derived(self.db, characters.load(self.db, "pc"))["arcane_load"], 0)
        self.tx("move_item", lot="armor.clothing", count=1, location="carried")
        actor = characters.load(self.db, "pc")
        self.assertEqual(characters.derived(self.db, actor)["arcane_load"], 0)
        self.assertEqual(eq.primary_armor(self.db, actor), ({}, 0))
        result = self.tx("trauma", actor="npc", target="pc", reason="Synthetic cold test", category="traumatic",
                         components=[dict(type="cold", count=0, sides=4, flat=5, armor=False, traits=[])],
                         harm=dict(HARM, lethal=False))
        self.assertEqual(result["damage"], 5)

    def test_radiant_ward_absorbs_only_the_supernatural_weapon_component(self):
        ward = version_one("radiance.radiant_ward")
        origin = kernel.lookup(self.db, "fixture.origin")
        origin["version"] += 1
        origin["data"]["spells"] = [ward]
        author.author_import(self.db, [origin])
        doc = dict(legacy.draft(), gear=[], spells=[ward], perks=[], affinities=["Radiance"],
                   origin=dict(id=origin["id"], version=origin["version"]))
        for op, options in (("edit_draft", dict(changes=doc)),
                            ("confirm_draft", dict(confirm=True))):
            revision = kernel.state(self.db)["revision"]
            if op == "confirm_draft":
                options["draft_revision"] = revision
            kernel.transact(self.db, dict(id=f"ward-npc-{revision}", expected_revision=revision,
                            actions=[dict(op=op, actor="npc", **options)]))
        weapon = self.arm("ember_edge")
        reaction = dict(caster="npc", spell=ward, distance_m=0, vitality=False,
                        requirements=catalogue_map.SPELLS[ward["id"]]["program"]["requirements"])
        out = self.attack(weapon, [4, 20, 2, 3, 3], reaction="spell", reaction_spell=reaction)
        self.assertEqual(out["reaction"]["absorbed"], 3)
        self.assertEqual(out["damage"], 5)

    def test_keen_edge_and_penetration_obey_actual_vessel_and_capacity(self):
        self.make("npc")
        with self.assertRaisesRegex(ValueError, "edged weapon"):
            self.arm("keen_edge", weapon="weapon.club")
        with self.assertRaisesRegex(ValueError, "edged weapon"):
            self.arm("keen_edge", weapon="weapon.shortbow")
        with self.assertRaisesRegex(ValueError, "overcapacity"):
            self.arm("keen_edge", "piercing_point", quality="crude")
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.arm("keen_edge", "keen_edge")
        weapon = self.arm("keen_edge", "piercing_point")
        out = self.attack(weapon, [20, 2, 2], harm=dict(HARM, dr=3, lethal=False))
        self.assertEqual(out["damage"], 3)  # 2+2+1 base physical, less 3 DR + 1 penetration.
        self.assertEqual(len(out["rolls"]), 2)
        seed = self.root/"edge.zip"
        receipt = portable.export(self.db, seed)
        portable.verified_restore(seed, self.root/"edge", receipt)
        db = kernel.connect(self.root/"edge/state.sqlite")
        try:
            self.assertEqual(eq.weapon_terms(db, eq.held(characters.load(db, "pc"), weapon))[1:3], (1, 1))
        finally:
            db.close()

    def test_synthetic_technique_uses_native_binding_and_exact_bill(self):
        key = version_one("enchant.keen_edge")
        reserve = version_one("material.quartz")
        data = characters.record(self.db, version_one("binding.keen_edge"), {"recipe"})
        pattern = next(r for r in records() if r["id"]=="fixture.enchant")
        pattern.update(id="fixture.keen_test", dependencies=[key, reserve])
        pattern["data"].update(inputs=data["inputs"], work_seconds=data["work_seconds"], facility="bench")
        pattern["data"]["production"]["binding"] = key
        with self.assertRaisesRegex(ValueError, "pinned bill"):
            author.author_import(self.db, [dict(pattern, data=dict(pattern["data"], inputs=[quantities.put(dict(entry=reserve), 25_000)]))])
        author.author_import(self.db, [pattern])
        self.arm()
        sheet = characters.load(self.db, "pc")
        sheet["gear"].append(quantities.put(dict(entry=reserve), 100_000))
        sheet["carried_g"] = eq.mass(self.db, sheet)
        encounter.save(self.db, "pc", sheet)
        technique = ref("keen_test")
        args = dict(recipe=technique, project="edge", station="fixture.equipment", quality="standard",
                    batch=1, vessel="weapon.dagger")
        with self.assertRaisesRegex(ValueError, "unknown recipe"):
            self.tx("start_project", **args)
        self.tx("learn_recipe", recipe=technique, source="Synthetic bench verification")
        initial = characters.load(self.db, "pc")["resources"]["mp"]
        self.tx("start_project", **args)
        after = characters.load(self.db, "pc")
        self.assertEqual(after["resources"]["mp"], initial-2)
        self.assertEqual(quantities.amount(eq.lot(after, reserve["id"])), 50_000)
        self.tx("work_project", project="edge", seconds=7_200)
        result = self.tx("finish_project", project="edge", faces=[15])
        self.assertEqual(result["status"], "complete")
        after = characters.load(self.db, "pc")
        self.assertEqual(eq.lot(after, "weapon.dagger")["enchants"], [key])
        self.assertEqual(quantities.amount(eq.lot(after, reserve["id"])), 50_000)
        self.assertEqual(after["resources"]["mp"], initial-2)
        revision = kernel.state(self.db)["revision"]
        request, receipt = self.db.execute(
            "SELECT request,result FROM transaction_log WHERE revision=?", (revision,)).fetchone()
        self.assertEqual(kernel.transact(self.db, json.loads(request)), json.loads(receipt))
        self.assertEqual(kernel.state(self.db)["revision"], revision)
        self.assertEqual(characters.load(self.db, "pc"), after)
        portable.validate(self.db)
