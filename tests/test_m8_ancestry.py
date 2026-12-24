"""Developer tests for the isolated, source-pinned M8C ancestry module."""
from contextlib import closing
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

from authoring.character_example import content, draft
from authoring import ancestry_program as ancestry
from engine import author, catalogue_integration, characters, kernel, portable

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT/"review/Caldris-Final-Catalogue-Additions-v0.1.zip"
BASE_CHOICES = {
    "ancestry.beastkin": {"sense": "scent", "locomotion": "surefooted"},
    "ancestry.draconic": {"thermal": "cold"},
    "ancestry.human": {"skill": "Lore"},
    "ancestry.mixed_heritage": {"heritages": ["ancestry.orc", "ancestry.elf"], "package": "ancestry.elf",
                              "package_choices": {}},
}
CASES = (
    ("beastkin", {"sense": "scent", "locomotion": "climbing"}, "Survival", "scent_based_tracking", 2),
    ("beastkin", {"sense": "hearing", "locomotion": "climbing"}, "Investigation", "hearing_based_detection", 2),
    ("beastkin", {"sense": "hearing", "locomotion": "climbing"}, "Athletics", "ordinary_climbing", 2),
    ("beastkin", {"sense": "hearing", "locomotion": "surefooted"}, "Acrobatics", "footing_on_uneven_natural_ground", 2),
    ("draconic", {"thermal": "warm"}, "Endurance", "resist_ordinary_heat_exposure", 2),
    ("draconic", {"thermal": "cold"}, "Endurance", "resist_ordinary_cold_exposure", 2),
    ("dwarf", {}, "Athletics", "resist_forced_displacement_on_solid_ground", 2),
    ("dwarf", {}, "Lore", "identify_natural_stone_or_ore_by_examination", 2),
    ("elf", {}, "Investigation", "investigate_faint_audible_details", 2),
    ("fae_blooded", {}, "Investigation", "compare_observable_visual_illusion_contradiction", 2),
    ("fae_blooded", {}, "Spiritual Attunement", "resist_external_supernatural_sleep", 2),
    ("halfling", {}, "Acrobatics", "balance_on_narrow_stable_surface", 2),
    ("human", {"skill": "Lore"}, "Lore", "consequential_unfamiliar_tools_or_local_methods", 1),
    ("orc", {}, "Athletics", "resist_grip_loss_from_ordinary_impact", 2),
    ("orc", {}, "Endurance", "resist_ordinary_foodborne_illness", 2),
    ("riverborn", {}, "Swimming", "swim_in_ordinary_current", 2),
)


class Ancestry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        work = TemporaryDirectory()
        cls.addClassCleanup(work.cleanup)
        cls.path = Path(work.name)/"ancestry.sqlite"
        kernel.init(cls.path, synthetic=True)
        check_archive = hashlib.sha256(ARCHIVE.read_bytes()).hexdigest()
        if check_archive != "d504bbcd47d019febaba19346d43f3d18aec042339d048d7c7c845821e4d4bf7":
            raise AssertionError("unexpected ancestry source archive")
        files = catalogue_integration.archive_files(ARCHIVE, "MANIFEST.json", "files")
        cls.authored = {row["id"]: row for row in json.loads(files["ancestries.json"])}
        with closing(kernel.connect(cls.path)) as db:
            author.author_import(db, content() + [catalogue_integration.population_record(row)
                                                  for row in cls.authored.values()])

    def setUp(self):
        self.db = kernel.connect(self.path)
        self.addCleanup(self.db.close)

    def selection(self, key, choices):
        ref = ancestry.ref("ancestry."+key)
        return ancestry.select(self.db, ref, choices, origin_ancestries=[ref])

    def test_exact_sources_and_choices_in_read_only_preview(self):
        allowed = json.loads((ROOT/"authoring/m6/ancestry-ids.json").read_text())
        pins = json.loads((ROOT/"catalogues/m6-pins.json").read_text())
        self.assertEqual(set(allowed), set(self.authored))
        self.assertEqual(ancestry.PINS, {k: pins[k] for k in allowed})
        self.db.execute("BEGIN")
        before = list(self.db.iterdump())
        for key in allowed:
            with self.subTest(key=key):
                self.assertEqual(ancestry.source(self.db, ancestry.ref(key)), self.authored[key])
                selection = self.selection(key.split(".")[1], BASE_CHOICES.get(key, {}))
                view = ancestry.player_view(self.db, selection)
                self.assertEqual(view["traits"], self.authored[selection.package]["traits"])
                self.assertEqual(view["typical_lifespan"], self.authored[selection.package]["typical_lifespan"])
                self.assertNotIn("m6_source", view)
                self.assertIn(view["traits"][0], ancestry.player_text(view))
        self.assertEqual(list(self.db.iterdump()), before)
        self.db.rollback()

    def test_scope_and_lineages(self):
        for key, choices, skill, scope, expected in CASES:
            with self.subTest(key=key, purpose=scope):
                sel = self.selection(key, choices)
                self.assertEqual(ancestry.check_contribution(sel, skill=skill, purpose=scope).amount, expected)
                self.assertIsNone(ancestry.check_contribution(sel, skill=skill, purpose="outside_authored_scope"))
        for key, choices, skill, scope in (
            ("beastkin", BASE_CHOICES["ancestry.beastkin"], "Investigation", "hearing_based_detection"),
            ("beastkin", BASE_CHOICES["ancestry.beastkin"], "Athletics", "ordinary_climbing"),
            ("draconic", BASE_CHOICES["ancestry.draconic"], "Endurance", "resist_ordinary_heat_exposure"),
            ("dwarf", {}, "Smithing", "identify_natural_stone_or_ore_by_examination"),
            ("elf", {}, "Lore", "investigate_faint_audible_details"),
            ("riverborn", {}, "Athletics", "swim_in_ordinary_current"),
            ("human", BASE_CHOICES["ancestry.human"], "Arcane", "consequential_unfamiliar_tools_or_local_methods"),
        ):
            with self.subTest(key=key, excluded=scope):
                selection = self.selection(key, choices)
                self.assertIsNone(ancestry.check_contribution(selection, skill=skill, purpose=scope))

    def test_m8c_scope_shape_and_context(self):
        restricted_skills = {
            "dwarf": ("Lore",), "elf": ("Investigation",),
            "human": ("Lore",), "riverborn": ("Swimming",),
        }
        resistance = {
            "resist_ordinary_heat_exposure", "resist_ordinary_cold_exposure",
            "resist_forced_displacement_on_solid_ground", "resist_external_supernatural_sleep",
            "resist_grip_loss_from_ordinary_impact", "resist_ordinary_foodborne_illness",
        }
        for key, choices, _, purpose, amount in CASES:
            with self.subTest(purpose=purpose):
                scope = ancestry.scopes(self.selection(key, choices))[purpose]
                context = "resistance" if purpose in resistance else "active"
                skills = restricted_skills.get(key, ("any",)) if context == "active" else ("any",)
                self.assertEqual(scope, dict(purpose=purpose, skills=skills, contexts=(context,),
                                             attributes=None, grant="bonus", amount=amount, against=None,
                                             excludes=(), group=None))
        choices = {"locomotion": "surefooted", "sense": "scent"}
        first = self.selection("beastkin", choices)
        second = self.selection("beastkin", dict(reversed(list(choices.items()))))
        self.assertEqual(first, second)
        self.assertEqual(set(ancestry.scopes(first)), {
            "scent_based_tracking", "footing_on_uneven_natural_ground",
        })

    def test_mixed_selects_one_complete_package(self):
        members = ["ancestry.beastkin", "ancestry.orc", "ancestry.human"]
        settings = {"heritages": members, "package": "ancestry.beastkin",
                    "package_choices": {"sense": "hearing", "locomotion": "climbing"}}
        selection = self.selection("mixed_heritage", settings)
        self.assertEqual(ancestry.player_view(self.db, selection)["heritages"], ["Beastkin", "Orc", "Human"])
        self.assertEqual(ancestry.scopes(selection), ancestry.scopes(
            self.selection("beastkin", settings["package_choices"])))
        check = ancestry.check_contribution
        self.assertEqual(check(selection, skill="Investigation", purpose="hearing_based_detection").amount, 2)
        self.assertIsNone(check(selection, skill="Endurance", purpose="resist_ordinary_foodborne_illness"))
        self.assertIsNone(check(selection, skill="Lore", purpose="consequential_unfamiliar_tools_or_local_methods"))
        for invalid in (
            settings | {"heritages": ["ancestry.beastkin"]},
            settings | {"heritages": ["ancestry.beastkin", "ancestry.beastkin"]},
            settings | {"heritages": ["ancestry.beastkin", "ancestry.mixed_heritage"]},
            settings | {"package": "ancestry.elf"},
            settings | {"package": ["ancestry.beastkin", "ancestry.orc"]},
            settings | {"package_choices": settings["package_choices"] | {"skill": "Lore"}},
        ):
            self.assertRaises(ValueError, self.selection, "mixed_heritage", invalid)

    def test_validation_fails_closed_and_preserves_legacy_creator(self):
        for key, choices in (("beastkin", {"sense": "hearing"}), ("draconic", {"thermal": "both"}),
                             ("human", {"skill": "Arcane"}), ("human", {"skill": "current:Radiance"}),
                             ("human", {"skill": "not-a-skill"}), ("elf", {"sense": "hearing"})):
            self.assertRaises(ValueError, self.selection, key, choices)
        ref = ancestry.ref("ancestry.elf")
        self.assertRaisesRegex(ValueError, "ineligible starting ancestry", ancestry.select,
                               self.db, ref, {}, origin_ancestries=[])
        for version in (2, True):
            self.assertRaises(ValueError, ancestry.source, self.db, dict(ref, version=version))
        self.db.execute("BEGIN")
        stored = kernel.lookup(self.db, ref["id"], 1)
        stored["data"]["m6_source"] += " "
        self.db.execute("UPDATE content SET body=? WHERE id=? AND version=1", (kernel.encode(stored), ref["id"]))
        self.assertRaisesRegex(ValueError, "unreviewed ancestry source", ancestry.source, self.db, ref)
        self.db.rollback()
        result, preview = characters.starting_actor(self.db, draft())
        self.assertEqual(result["stats"], draft()["stats"])
        self.assertEqual(result["affinities"], draft()["affinities"])
        self.assertEqual(result["ancestry"], draft()["ancestry"])
        self.assertEqual(result["resources"], preview["resources"])
        self.assertFalse(self.db.execute("SELECT 1 FROM actor").fetchone())


    @mock.patch.object(characters, "ANCESTRY_NATIVE_TRAITS", frozenset())   # the gate itself, with no consumer advertised
    def test_existing_staged_gate_and_portable_reader_remain_in_effect(self):
        doc = draft()
        origin = kernel.lookup(self.db, doc["origin"]["id"], doc["origin"]["version"])
        origin["version"] += 1
        origin["data"]["ancestries"].append(ancestry.ref("ancestry.elf"))
        with TemporaryDirectory() as folder:
            save = Path(folder)/"ancestry-save.zip"
            receipt = portable.export(self.db, save)
            slot = Path(folder)/"restored"
            portable.verified_restore(save, slot, receipt)
            with closing(kernel.connect(slot/"state.sqlite")) as restored:
                author.author_import(restored, [origin])
                staged = dict(doc, origin=dict(id=origin["id"], version=origin["version"]), ancestry=ancestry.ref("ancestry.elf"))
                self.assertRaisesRegex(ValueError, "ancestry trait not yet executable: twilight-sight", characters.starting_actor,
                                       restored, staged)
                selection = ancestry.select(restored, staged["ancestry"], {}, origin_ancestries=origin["data"]["ancestries"])
                self.assertEqual(ancestry.player_view(restored, selection)["name"], "Elf")
                self.assertFalse(restored.execute("SELECT 1 FROM actor").fetchone())


if __name__ == "__main__":
    unittest.main()
