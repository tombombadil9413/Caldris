"""Stream B regressions using immutable sources and synthetic actors, lots and workshops."""
from contextlib import closing
import copy
import unittest

from engine import ancestry, author, bindings, catalogue_integration as ci, catalogue_map as cm
from engine import characters as c, encounter, equipment as eq, kernel as k, portable, professions, quantities as q
from test_m3 import Faces, HARM
import test_m8_ancestry_runtime as ancestry_tests
import test_m8_production as prod_tests


def ref(key):
    return {"id": key, "version": 1}


class StreamB(unittest.TestCase):
    setUp_m4 = prod_tests.Manufacturing.setUp_m4
    tx = prod_tests.Manufacturing.tx
    make = prod_tests.Manufacturing.make
    give = prod_tests.Consumables.give
    held = prod_tests.Manufacturing.held

    def setUp(self):
        prod_tests.Manufacturing.setUp(self)
        ci.import_enchantments(self.db, prod_tests.ROOT / "review/Caldris-Enchantments-v0.1.zip")

    def request(self, action, ident, *, faces=(), dm=False):
        req = dict(id=ident, expected_revision=k.state(self.db)["revision"], actions=[action])
        return req, k.transact(self.db, req, Faces(faces), dm=dm)

    def document(self, who, update):
        actor = c.load(self.db, who)
        update(actor)
        actor["carried_g"] = eq.mass(self.db, actor)
        encounter.save(self.db, who, actor)

    def condition(self, who, lot):
        return eq.item_info(self.db, eq.lot(c.load(self.db, who), lot))["condition"]

    def wear(self, who, lot, event, points):
        action = dict(op="damage_item", owner=who, lot=lot, points=points, event=event)
        return self.request(action, "wear-" + str(k.state(self.db)["revision"]), dm=True)

    def test_forged_memory_exact_vessel_wear_capacity_and_source(self):
        self.give("pc", "item.smith_hammer", "hammer")
        enchant = ref("enchant.forged_memory")
        data = c.record(self.db, enchant, {"enchantment"})
        self.assertIsNone(bindings.catalogue_effect(dict(enchant, version=True), data))
        self.assertIsNone(bindings.catalogue_effect(enchant, dict(data, catalogue_source=data["catalogue_source"] + " ")))
        with self.assertRaisesRegex(ValueError, "capacity mismatch"):
            bindings.catalogue_effect(enchant, dict(data, wearer_load=0))
        with self.assertRaisesRegex(ValueError, "craft tool"):
            bindings.require_vessel(self.db, dict(entry=ref("fixture.equipment")), bindings.definition(self.db, enchant))
        self.document("pc", lambda actor: eq.lot(actor, "hammer").update(enchants=[enchant], location="right", quality="fine"))
        self.assertEqual(c.derived(self.db, c.load(self.db, "pc"))["arcane_load"], 6)
        start = self.condition("pc", "hammer")
        self.wear("pc", "hammer", "ordinary_heat", 3)
        self.assertEqual(self.condition("pc", "hammer"), start - 200)
        rev = k.state(self.db)["revision"]
        with self.assertRaisesRegex(ValueError, "DM incidental wear required"):
            self.tx("wear_item", lot="hammer", event="ordinary_heat", points=3)
        self.assertEqual(k.state(self.db)["revision"], rev)
        self.tx("wear_item", lot="hammer", event="impact", points=5)
        self.assertEqual(self.condition("pc", "hammer"), start - 700)
        self.document("pc", lambda actor: eq.lot(actor, "hammer").update(disabled={enchant["id"]: "overload"}))
        self.assertEqual(c.derived(self.db, c.load(self.db, "pc"))["arcane_load"], 6)
        self.wear("pc", "hammer", "exposure_heat", 5)
        self.assertEqual(self.condition("pc", "hammer"), start - 1200)

    def test_wax_follows_lot_across_restore_replay_and_transfer(self):
        self.give("pc", "item.leather_boots", "boots")
        self.give("pc", "consumable.leather_wax", "wax", quality="masterwork", count=2)
        action = dict(op="use_item", lot="wax", target_lot="boots", actor="pc", safe=True, public=True)
        req, first = self.request(action, "treat")
        until = first["outcomes"][0]["expires"]
        self.assertEqual(until - k.state(self.db)["seconds"], 86400)
        save = self.root / "wax.zip"
        receipt = portable.export(self.db, save)
        portable.verified_restore(save, self.root / "restored", receipt)
        with closing(k.connect(self.root / "restored/state.sqlite")) as again:
            self.assertEqual(k.transact(again, req, Faces([])), first)
            actor = c.load(again, "pc")
            self.assertEqual(eq.lot(actor, "wax")["count"], 1)
            self.assertEqual(eq.lot(actor, "boots")["leather_wax_until"], until)
        self.make("npc")
        self.tx("transfer_item", lot="boots", count=1, target="npc", new_lot="second-owner")
        start = self.condition("npc", "second-owner")
        for cause, loss in (("ordinary_heat", 100), ("ordinary_rain", 0), ("ordinary_rain", 100)):
            with self.subTest(cause=cause, loss=loss):
                self.wear("npc", "second-owner", cause, 1)
                start -= loss
                self.assertEqual(self.condition("npc", "second-owner"), start)

    def test_wax_refuses_invalid_target_interruption_and_expired_cover(self):
        self.give("pc", "item.leather_boots", "boots")
        self.give("pc", "consumable.leather_wax", "wax")
        now = k.state(self.db)["seconds"]
        with self.assertRaisesRegex(ValueError, "leather item"):
            self.tx("use_item", lot="wax", target_lot="fixture.weapon", safe=True)
        self.assertEqual(k.state(self.db)["seconds"], now)
        self.tx("schedule", actor=None, id="interrupt", due=now+99, notice="Decision", decision=True)
        before = k.state(self.db)
        with self.assertRaisesRegex(ValueError, "interrupted"):
            self.tx("use_item", lot="wax", target_lot="boots", safe=True)
        self.assertEqual(k.state(self.db), before)
        self.assertEqual(self.held("pc", "consumable.leather_wax"), q.SCALE)
        self.tx("advance", actor=None, public=None, seconds=99)
        self.tx("answer", actor=None, public=None, id="interrupt", choice="continue")
        self.tx("use_item", lot="wax", target_lot="boots", safe=True)
        self.tx("advance", actor=None, public=None, seconds=86400)
        start = self.condition("pc", "boots")
        self.wear("pc", "boots", "ordinary_rain", 3)
        self.assertEqual(self.condition("pc", "boots"), start - 300)

    def test_timed_treatment_preserves_assigned_work_and_pause_credit(self):
        self.give("pc", "item.leather_boots", "boots")
        self.give("pc", "consumable.leather_wax", "wax")
        self.tx("learn_recipe", recipe=ref("fixture.alchemy"), source="Synthetic fixture")
        self.tx("start_project", project="brew", recipe=ref("fixture.alchemy"), station="fixture.equipment",
                quality="standard", batch=1)
        self.tx("queue_project", project="brew", seconds=120)
        self.tx("advance", actor=None, public=None, seconds=20)
        with self.assertRaisesRegex(ValueError, "pause assigned production"):
            self.tx("use_item", lot="wax", target_lot="boots", safe=True)
        self.assertEqual(self.held("pc", "consumable.leather_wax"), q.SCALE)
        self.tx("pause_project", project="brew")
        self.tx("use_item", lot="wax", target_lot="boots", safe=True)
        actor = c.load(self.db, "pc")
        self.assertNotIn("assigned_work", actor)
        self.assertEqual(actor["projects"]["brew"]["worked"], 20)
        portable.validate(self.db)

    def test_repair_resin_atomic_and_single_check(self):
        rec = copy.deepcopy(k.lookup(self.db, "fixture.repair", 1))
        rec["id"] = "fixture.repair_steel"
        rec["data"]["production"].update(vessel_entry=ref("item.smith_hammer"), base_dc=15)
        author.author_import(self.db, [rec])
        self.give("pc", "item.smith_hammer", "hammer")
        self.give("pc", "consumable.repair_resin", "resin", count=2)
        self.tx("wear_item", lot="hammer", event="impact", points=15)
        self.tx("learn_recipe", recipe=ref(rec["id"]), source="Synthetic fixture")
        start = dict(project="repair", recipe=ref(rec["id"]), station="fixture.equipment",
                     vessel="hammer", quality="standard", resin="resin", batch=1)
        self.document("pc", lambda actor: eq.lot(actor, "fixture.material").update(count=1))
        with self.assertRaisesRegex(ValueError, "insufficient usable ingredients"):
            self.tx("start_project", **start)
        self.assertEqual(self.held("pc", "consumable.repair_resin"), 2*q.SCALE)
        self.assertEqual(self.held("pc", "fixture.material"), q.SCALE)
        self.document("pc", lambda actor: eq.lot(actor, "fixture.material").update(count=15))
        self.assertEqual(self.tx("start_project", **start)["required_seconds"], 45)
        self.assertEqual(self.held("pc", "fixture.material"), 13*q.SCALE)
        self.assertEqual(self.held("pc", "consumable.repair_resin"), q.SCALE)
        portable.validate(self.db)
        self.tx("work_project", project="repair", seconds=45)
        first = self.tx("finish_project", project="repair", faces=[10])
        self.assertEqual(first["status"], "choice")
        self.assertEqual(first["rolls"][0]["modifier"], 4)
        self.tx("resolve_project", project="repair", choice="rework")
        self.tx("work_project", project="repair", seconds=60)
        second = self.tx("finish_project", project="repair", faces=[18])
        self.assertEqual(second["status"], "complete")
        self.assertEqual(second["rolls"][0]["modifier"], 2)

    def test_pinned_projections_cannot_change_material_bills_or_supply_a_legacy_use(self):
        crafted = ref("recipe.weapon.dagger")
        data = c.record(self.db, crafted, {"recipe"})
        for tamper in (dict(inputs=[]), dict(work_seconds=data["work_seconds"]+1), dict(skill="Alchemy")):
            with self.subTest(tamper=tamper), self.assertRaisesRegex(ValueError, "unreviewed production terms"):
                cm.production_plan(crafted, data | tamper)
        staged = ref("consumable.scroll_gust")
        data = c.record(self.db, staged, {"consumable"})
        self.assertIsNone(professions.consumable(staged, data | {"use": {"pool": "hp"}}))

    def test_area_candidate_authority_radius_refusal_and_target_specific_damage(self):
        self.make("npc")
        self.make("third")
        self.give("pc", "consumable.fire_burst", "burst")
        harm = dict(HARM, lethal=False)
        declaration = dict(point="Stone slab", distance_m=10,
                           exposed=[dict(target="npc", basis="Near slab", separation_m=1, harm=harm),
                                    dict(target="third", basis="Near slab", separation_m=2, harm=harm)])
        action = dict(op="use_item", actor="pc", public=True, lot="burst", area=declaration)
        baseline = k.state(self.db)
        with self.assertRaisesRegex(ValueError, "DM.*adjudication required"):
            self.request(action, "staged")
        self.assertEqual(k.state(self.db), baseline)
        dose = ref("consumable.fire_burst")
        terms = cm.area_dose(dose, c.record(self.db, dose, {"consumable"}))
        actor = c.load(self.db, "pc")
        declaration["exposed"][1]["separation_m"] = 3
        with self.assertRaisesRegex(ValueError, "allowed range"):
            professions.area_dose(self.db, actor, "pc", declaration, terms, 115, encounter.Rolls(Faces([])))
        declaration["exposed"][1]["separation_m"] = 2
        before = {who: c.load(self.db, who)["resources"]["hp"] for who in ("npc", "third")}
        out = professions.area_dose(self.db, actor, "pc", declaration, terms, 115,
                                    encounter.Rolls(Faces([20, 3, 4, 8, 2, 3])))
        self.assertEqual(out["targets"], {"npc": {"resisted": True, "damage": 4}, "third": {"resisted": False, "damage": 5}})
        for who, event in out["targets"].items():
            self.assertEqual(c.load(self.db, who)["resources"]["hp"], before[who] - event["damage"])

    def test_scoped_candidates_require_native_provenance_and_the_actual_vessel(self):
        vessels = {
            "clothing": ("item.work_tunic", "torso"),
            "footwear": ("item.leather_boots", "feet"),
            "armor": ("armor.leather", "torso"),
            "focus": ("focus.arcane_lens_sphere", "right"),
        }
        for key, (_, vessel, purpose, context, skills) in bindings.SCOPED_CANDIDATES.items():
            with self.subTest(key=key):
                actor = c.load(self.db, "pc")
                item, slot = vessels[vessel]
                g = dict(entry=ref(item), count=1, lot="borrowed", location=slot, enchants=[ref(key)])
                actor["gear"].append(g)
                scope = bindings.scoped_candidate(self.db, actor, "borrowed", ref(key), purpose, cause=purpose)
                self.assertEqual((scope["amount"], scope["contexts"], scope["skills"]), (2, (context,), skills))
                with self.assertRaisesRegex(ValueError, "native cause"):
                    bindings.scoped_candidate(self.db, actor, "borrowed", ref(key), purpose, cause=None)
                if vessel == "focus":
                    actor["aptitude"] = "Unkindled"
                    with self.assertRaisesRegex(ValueError, "Kindled scope"):
                        bindings.scoped_candidate(self.db, actor, "borrowed", ref(key), purpose, cause=purpose)
                g["disabled"] = {key: "overload"}
                with self.assertRaisesRegex(ValueError, "not active"):
                    bindings.scoped_candidate(self.db, actor, "borrowed", ref(key), purpose, cause=purpose)
                self.assertIsNone(bindings.catalogue_effect(ref(key), c.record(self.db, ref(key), {"enchantment"})))


class StreamBAncestry(unittest.TestCase):
    setUp = ancestry_tests.Runtime.setUp
    tx = ancestry_tests.Runtime.tx
    doc = ancestry_tests.Runtime.doc
    create = ancestry_tests.Runtime.create

    def test_restore_uses_original_allowlist_and_opposition_requires_selected_scope(self):
        actor = self.create("mixed", self.doc("mixed_heritage", dict(
            heritages=["ancestry.orc", "ancestry.dwarf"], package="ancestry.dwarf", package_choices={})))
        claim = dict(source=ref("ancestry.mixed_heritage"), purpose="resist_forced_displacement_on_solid_ground")
        self.assertEqual(ancestry.opposition(self.db, actor, claim, "Athletics", "STR",
                                            cause="solid_ground_displacement"), (2, False, [claim]))
        self.assertEqual(ancestry.opposition(self.db, actor, "grounded_stance", "Athletics", "STR",
                                            cause="solid_ground_displacement"), (2, False, [claim]))
        with self.assertRaisesRegex(ValueError, "does not cover"):
            ancestry.opposition(self.db, actor, claim, "Athletics", "STR", cause="ordinary_impact_grip_loss")
        with self.assertRaisesRegex(ValueError, "not held"):
            ancestry.opposition(self.db, actor, claim | {"source": ref("ancestry.dwarf")}, "Athletics", "STR",
                               cause="solid_ground_displacement")
        actor["origin"] = ref("fixture.origin")
        with self.assertRaisesRegex(ValueError, "ineligible starting ancestry"):
            ancestry.restored(self.db, actor)

    def test_selectable_ancestries_keep_exact_native_check_scopes(self):
        cases = (
            ("beastkin", {"sense": "hearing", "locomotion": "climbing"}, "hearing_based_detection", "Investigation", "active"),
            ("beastkin", {"sense": "scent", "locomotion": "surefooted"}, "scent_based_tracking", "Survival", "active"),
            ("dwarf", {}, "identify_natural_stone_or_ore_by_examination", "Lore", "active"),
            ("fae_blooded", {}, "compare_observable_visual_illusion_contradiction", "Investigation", "active"),
            ("orc", {}, "resist_ordinary_foodborne_illness", "Endurance", "resistance"),
            ("mixed_heritage", dict(heritages=["ancestry.orc", "ancestry.dwarf"], package="ancestry.dwarf", package_choices={}),
             "identify_natural_stone_or_ore_by_examination", "Lore", "active"),
        )
        for n, (package, choices, purpose, skill, context) in enumerate(cases):
            with self.subTest(package=package, purpose=purpose):
                ident = f"tested-{n}"
                actor = self.create(ident, self.doc(package, choices))
                claim = dict(source=actor["ancestry"], purpose=purpose)
                args = dict(op="character_check", actor=ident, skill=skill, attribute="VIT", modifier=0, dc=12,
                            stakes="Synthetic scoped check", public=True)
                if context == "resistance":
                    args.update(context=context, circumstances="Ordinary foodborne illness")
                result = self.tx([args], dm=True, faces=[10])["outcomes"][0]
                scoped = self.tx([args | {"trait_scopes": [claim]}], dm=True, faces=[10])["outcomes"][0]
                self.assertEqual(scoped["total"] - result["total"], 2)
                before = k.state(self.db)
                with self.assertRaisesRegex(ValueError, "DM adjudication required"):
                    self.tx([args | {"trait_scopes": [claim]}])
                self.assertEqual(k.state(self.db), before)
                self.assertEqual(c.load(self.db, ident)["resources"], actor["resources"])
