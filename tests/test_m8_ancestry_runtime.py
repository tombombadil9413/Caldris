"""M8C ancestry runtime integration: native creator, R-M8-11, persistence, resolver, projection, M8.1 layout, and
the M8.0 reader including the issue #17 upgrade of early creature records."""
from contextlib import closing
import hashlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import sqlite3
import unittest
from unittest import mock
from zipfile import ZipFile, ZIP_DEFLATED

from authoring.character_example import content, draft
from authoring import ancestry_program as adapter
from engine import ancestry, author, catalogue_integration, characters, kernel, portable, views
from test_m3 import Faces

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "review/Caldris-Final-Catalogue-Additions-v0.1.zip"
FROZEN = ROOT / "tests/fixtures/m80-qa-host-seed.zip"     # m9-qa-preparation 80fdd4e, issue #17 reproducer
FROZEN_SHA = "56073561da56bf72e9e6fd424699cb992122f35caca80e6be847f67ef1e455d9"
ALL = [ancestry.ref(k) for k in ancestry.PINS]


class Runtime(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.dir = Path(work.name)
        kernel.init(self.dir / "s.sqlite", synthetic=True)
        self.db = kernel.connect(self.dir / "s.sqlite")
        self.addCleanup(self.db.close)
        files = catalogue_integration.archive_files(ARCHIVE, "MANIFEST.json", "files")
        rows = [catalogue_integration.population_record(r) for r in json.loads(files["ancestries.json"])]
        author.author_import(self.db, content() + rows)
        origin = kernel.lookup(self.db, "fixture.origin", 1)
        origin["version"] = 2
        origin["data"]["ancestries"] = origin["data"]["ancestries"] + ALL[:-1]   # all but riverborn
        author.author_import(self.db, [origin])
        self.origin = {"id": "fixture.origin", "version": 2}

    def tx(self, actions, dm=False, faces=()):
        rev = kernel.state(self.db)["revision"]
        return kernel.transact(self.db, dict(id=f"t{rev}", expected_revision=rev, actions=actions), Faces(faces), dm=dm)

    def doc(self, key, choices=None, **extra):
        d = dict(draft(), origin=self.origin, ancestry=ancestry.ref("ancestry." + key), **extra)
        if choices is not None:
            d["ancestry_choices"] = choices
        return d

    def create(self, ident, doc):
        rev = self.tx([dict(op="edit_draft", actor=ident, changes=doc)])["revision"]
        view = characters.draft_view(self.db, ident)
        if not view["confirmable"]:
            return view
        self.tx([dict(op="confirm_draft", actor=ident, draft_revision=rev, confirm=True)])
        return characters.load(self.db, ident)

    def test_reviewed_adapter_and_runtime_share_pins_options_and_purposes(self):
        self.assertEqual(ancestry.PINS, adapter.PINS)
        # The player's ruling of 2026-12-24 adds only the attribute choices.
        self.assertEqual({k: v for k, v in ancestry.OPTIONS.items() if set(v) != {"attribute"}}, adapter.OPTIONS)
        self.assertEqual({k: [(c.trait, c.purpose, c.amount, c.skill, c.choice, c.context) for c in v]
                          for k, v in ancestry.CHECKS.items()},
                         {k: [(c.trait, c.purpose, c.amount, c.skill, c.choice, c.context) for c in v]
                          for k, v in adapter.CHECKS.items()})
        self.assertEqual(set(ancestry.BLOCKED), {"ancestry.draconic", "ancestry.elf", "ancestry.halfling",
                                                  "ancestry.human", "ancestry.riverborn"})

    def test_native_creation_persists_an_executable_package_and_projects_it(self):
        actor = self.create("dwarf", self.doc("dwarf", {}))
        self.assertEqual(actor["ancestry_selection"], dict(package="ancestry.dwarf", heritages=[], choices={}))
        beast = self.create("beast", self.doc("beastkin", {"sense": "hearing", "locomotion": "climbing"}))
        self.assertEqual(beast["ancestry_selection"]["choices"], {"locomotion": "climbing", "sense": "hearing"})
        # Ancestry spends no budget: the same draft on the legacy ancestry matches, but for a dwarf's VIT and toughness.
        legacy = self.create("legacy", dict(draft(), origin=self.origin))
        self.assertNotIn("ancestry_selection", legacy)
        for key in ("stats", "copper", "skills", "perks", "affinities", "spells", "xp"):
            self.assertEqual(actor[key], legacy[key], key)
        self.assertEqual({k: actor["resources"][k] - legacy["resources"][k] for k in ("hp", "sp", "mp")}, dict(hp=5, sp=3, mp=0))
        sheet = views.view(self.db, dict(view="sheet", viewer="beast", args={}))
        self.assertEqual(sheet["data"]["ancestry"]["name"], "Beastkin")
        self.assertEqual(sheet["data"]["ancestry"]["choices"], {"locomotion": "climbing", "sense": "hearing"})
        self.assertIn("Sense — hearing", sheet["text"])
        self.assertNotIn("m6_source", json.dumps(sheet))
        self.assertNotIn("ancestry", views.view(self.db, dict(view="sheet", viewer="legacy", args={}))["data"])
        portable.validate(self.db)

    @mock.patch.object(characters, "ANCESTRY_NATIVE_TRAITS", frozenset())   # the gate itself, with no consumer advertised
    def test_blocked_traits_are_refused_by_name_and_listed_for_the_creator(self):
        for key, trait in (("elf", "twilight-sight"), ("draconic", "scaled-extremities"), ("halfling", "small-passage"),
                           ("human", "acclimation")):
            with self.subTest(key=key):
                view = self.create("x-" + key, self.doc(key, ancestry_choices={"skill": "Lore"} if key == "human" else {}))
                self.assertIn("ancestry trait not yet executable: " + trait, view["invalid"])
        self.tx([dict(op="edit_draft", actor="probe", changes=dict(origin=self.origin))])
        options = {o["entry"]["id"]: o for o in characters.creator_choices(self.db, "probe")["ancestry_options"]}
        self.assertEqual(options["fixture.ancestry"]["kind"], "legacy synthetic")
        self.assertFalse(options["ancestry.elf"]["selectable"])
        self.assertIn("twilight-sight", options["ancestry.elf"]["not_executable"])
        self.assertTrue(options["ancestry.orc"]["selectable"])
        self.assertEqual(options["ancestry.beastkin"]["choices"], {"sense": ["scent", "hearing"],
                                                                   "locomotion": ["climbing", "surefooted"]})
        self.assertEqual(options["ancestry.mixed_heritage"]["selectable_packages"],
                         ["ancestry.beastkin", "ancestry.dwarf", "ancestry.fae_blooded", "ancestry.orc"])
        self.assertNotIn("ancestry.riverborn", options)   # the origin allowlist governs what is offered

    @mock.patch.object(characters, "ANCESTRY_NATIVE_TRAITS", frozenset())   # the gate itself, with no consumer advertised
    def test_r_m8_11_mixed_heritage_takes_one_full_package_from_the_selected_heritages(self):
        good = dict(heritages=["ancestry.orc", "ancestry.elf"], package="ancestry.orc", package_choices={})
        actor = self.create("mixed", self.doc("mixed_heritage", good))
        self.assertEqual(actor["ancestry_selection"], dict(package="ancestry.orc",
                                                           heritages=["ancestry.orc", "ancestry.elf"], choices={}))
        for n, (bad, reason) in enumerate((
                (good | {"package": "ancestry.dwarf"}, "from the chosen heritages"),
                (good | {"heritages": ["ancestry.orc"]}, "two or more distinct"),
                (good | {"heritages": ["ancestry.orc", "ancestry.orc"]}, "two or more distinct"),
                (good | {"heritages": ["ancestry.orc", "ancestry.mixed_heritage"]}, "established"),
                (good | {"package": "ancestry.elf", "package_choices": {"attribute": "AGI"}}, "not yet executable: twilight-sight"),
                (good | {"package_choices": {"sense": "scent"}}, "missing or unexpected"),
                ({"heritages": ["ancestry.orc", "ancestry.elf"], "package": "ancestry.orc"}, "missing or unexpected"))):
            with self.subTest(reason=reason):
                self.assertIn(reason, self.create(f"bad{n}", self.doc("mixed_heritage", bad))["invalid"])
        lineage = dict(heritages=["ancestry.beastkin", "ancestry.dwarf"], package="ancestry.beastkin",
                       package_choices={"sense": "scent", "locomotion": "surefooted"})
        self.assertEqual(self.create("mixed2", self.doc("mixed_heritage", lineage))["ancestry_selection"]["choices"],
                         {"locomotion": "surefooted", "sense": "scent"})

    def test_origin_allowlist_and_legacy_ancestry_take_no_choices(self):
        self.assertIn("ineligible starting ancestry", self.create("river", self.doc("riverborn", {}))["invalid"])
        legacy = dict(draft(), origin=self.origin, ancestry_choices={})
        self.assertIn("legacy ancestry takes no choices", self.create("leg", legacy)["invalid"])
        self.assertIn("ancestry choices required", self.create("nochoice", self.doc("dwarf"))["invalid"])

    def check(self, who, skill, claims, faces=(10,), context=None, dm=True):
        action = dict(op="character_check", actor=who, attribute="INT", skill=skill, modifier=0, dc=12,
                      stakes="Synthetic", public=True, trait_scopes=claims)
        if context: action["context"] = context
        return self.tx([action], dm=dm, faces=faces)["outcomes"][0]

    def test_resolver_counts_only_the_confirmed_package_and_its_scope(self):
        self.create("dwarf", self.doc("dwarf", {}))
        self.create("mixed", self.doc("mixed_heritage", dict(heritages=["ancestry.orc", "ancestry.dwarf"],
                                                             package="ancestry.orc", package_choices={})))
        mineral = "identify_natural_stone_or_ore_by_examination"
        plain = self.check("dwarf", "Lore", [])
        scoped = self.check("dwarf", "Lore", [dict(source=ancestry.ref("ancestry.dwarf"), purpose=mineral)])
        self.assertEqual(scoped["total"] - plain["total"], 2)
        refusals = (
            ("dwarf", "Smithing", dict(source=ancestry.ref("ancestry.dwarf"), purpose=mineral), "does not cover this skill"),
            ("dwarf", "Lore", dict(source=ancestry.ref("ancestry.dwarf"), purpose="swim_in_ordinary_current"), "no such trait scope"),
            ("dwarf", "Lore", dict(source=ancestry.ref("ancestry.elf"), purpose="investigate_faint_audible_details"), "trait not held"),
            # Mixed heritage: the unselected heritage's scopes never apply (no cross-package stacking).
            ("mixed", "Lore", dict(source=ancestry.ref("ancestry.mixed_heritage"), purpose=mineral), "no such trait scope"),
            ("mixed", "Lore", dict(source=ancestry.ref("ancestry.dwarf"), purpose=mineral), "trait not held"),
            # A resistance scope is not an active check.
            ("mixed", "Athletics", dict(source=ancestry.ref("ancestry.mixed_heritage"),
                                        purpose="resist_grip_loss_from_ordinary_impact"), "kind of check"),
        )
        for who, skill, claim, reason in refusals:
            with self.subTest(reason=reason, who=who):
                rev = kernel.state(self.db)["revision"]
                with self.assertRaisesRegex(ValueError, reason):
                    self.check(who, skill, [claim])
                self.assertEqual(kernel.state(self.db)["revision"], rev)
        with self.assertRaisesRegex(ValueError, "DM adjudication required"):   # a player cannot claim a scope
            self.check("dwarf", "Lore", [dict(source=ancestry.ref("ancestry.dwarf"), purpose=mineral)], dm=False)
        dup = dict(source=ancestry.ref("ancestry.dwarf"), purpose=mineral)
        with self.assertRaisesRegex(ValueError, "duplicate trait scope claim"):
            self.check("dwarf", "Lore", [dup, dup])

    @mock.patch.object(characters, "ANCESTRY_NATIVE_TRAITS", frozenset())   # the gate itself, with no consumer advertised
    def test_tampered_or_misplaced_selections_fail_validation(self):
        self.create("beast", self.doc("beastkin", {"sense": "hearing", "locomotion": "climbing"}))
        self.create("legacy", dict(draft(), origin=self.origin))
        for who, change, reason in (
                ("beast", lambda a: a["ancestry_selection"]["choices"].update(sense="sight"), "invalid ancestry lineage"),
                ("beast", lambda a: a["ancestry_selection"].update(package="ancestry.dwarf"), "selection mismatch"),
                ("beast", lambda a: a["ancestry_selection"].update(heritages=["ancestry.orc"]), "selection mismatch"),
                ("beast", lambda a: a.pop("ancestry_selection"), "ancestry_selection"),
                ("beast", lambda a: a.update(ancestry=ancestry.ref("ancestry.elf")), "not yet executable"),
                ("legacy", lambda a: a.update(ancestry_selection=dict(package="ancestry.orc", heritages=[], choices={})),
                 "unexpected ancestry selection")):
            with self.subTest(reason=reason):
                self.db.execute("SAVEPOINT tamper")
                try:
                    actor = characters.load(self.db, who)
                    change(actor)
                    self.db.execute("UPDATE actor SET document=? WHERE id=?", (kernel.encode(actor), who))
                    with self.assertRaisesRegex((ValueError, KeyError), reason):
                        portable.validate(self.db)
                finally:
                    self.db.execute("ROLLBACK TO tamper")
                    self.db.execute("RELEASE tamper")
        portable.validate(self.db)

    def test_m81_layout_exports_ancestry_and_restores_with_retry(self):
        self.create("dwarf", self.doc("dwarf", {}))
        receipt = portable.export(self.db, self.dir / "save.zip")
        with ZipFile(self.dir / "save.zip") as z:
            manifest = json.loads(z.read("manifest.json"))
        self.assertEqual(manifest["build"], portable.BUILD)
        self.assertIn("engine/ancestry.py", manifest["digests"])
        portable.verified_restore(self.dir / "save.zip", self.dir / "slot", receipt["sha256"])
        with closing(kernel.connect(self.dir / "slot/state.sqlite")) as again:
            self.assertEqual(characters.load(again, "dwarf"), characters.load(self.db, "dwarf"))
            req = dict(id="retry-me", expected_revision=kernel.state(again)["revision"],
                       actions=[dict(op="character_check", actor="dwarf", attribute="INT", skill="Lore", modifier=0,
                                     dc=12, stakes="Synthetic", public=True,
                                     trait_scopes=[dict(source=ancestry.ref("ancestry.dwarf"),
                                                        purpose="identify_natural_stone_or_ore_by_examination")])])
            first = kernel.transact(again, req, Faces([7]), dm=True)
            self.assertEqual(kernel.transact(again, req, Faces([]), dm=True), first)   # exact retry, no new roll
        # An M8.1 archive missing the ancestry module is refused: the layout is exact per build.
        self.assertRaisesRegex(ValueError, "unexpected bundle layout", portable.restore,
                               rewritten(self.dir / "save.zip", drop="engine/ancestry.py"), self.dir / "slot2")


def rewritten(path, drop=None, db_change=None):
    """A copy of an archive with one member removed or its database changed, re-digested (a tampering control)."""
    with ZipFile(path) as z:
        files = {n: z.read(n) for n in z.namelist() if n != "manifest.json"}
        manifest = json.loads(z.read("manifest.json"))
    if drop:
        files.pop(drop)
    if db_change:
        with TemporaryDirectory() as tmp:
            f = Path(tmp) / "s.sqlite"
            f.write_bytes(files["state.sqlite"])
            con = sqlite3.connect(f)
            db_change(con)
            con.commit()
            con.close()
            files["state.sqlite"] = f.read_bytes()
    manifest["digests"] = {n: hashlib.sha256(b).hexdigest() for n, b in files.items()}
    manifest["runtime"] = portable.fingerprint(manifest["digests"])
    out = io.BytesIO()
    with ZipFile(out, "w", ZIP_DEFLATED) as z:
        for n, b in files.items():
            z.writestr(n, b)
        z.writestr("manifest.json", kernel.encode(manifest))
    out.seek(0)
    return out


class M80Reader(unittest.TestCase):
    """Issue #17: the frozen M8.0 host-fixture seed, written before C3b, restores on the current reader."""

    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.dir = Path(work.name)

    def test_frozen_seed_restores_and_plays_after_the_upgrade(self):
        self.assertEqual(hashlib.sha256(FROZEN.read_bytes()).hexdigest(), FROZEN_SHA)
        receipt = json.loads(FROZEN.with_suffix(".receipt.json").read_text())
        out = portable.verified_restore(FROZEN, self.dir / "slot", receipt)
        self.assertEqual((out["build"], out["legacy"]), ("6.0-master-M8.0", False))
        with closing(kernel.connect(self.dir / "slot/state.sqlite")) as db:
            beasts = [json.loads(r[0])["creature"] for r in db.execute("SELECT document FROM actor")
                      if "creature" in json.loads(r[0])]
            self.assertTrue(beasts)
            self.assertTrue(all(b["spent"] == [] and b["burned"] is False for b in beasts))
            rev = kernel.state(db)["revision"]
            kernel.transact(db, dict(id="after-upgrade", expected_revision=rev, actions=[dict(op="advance", seconds=60)]))
            portable.validate(db)
            receipt2 = portable.export(db, self.dir / "next.zip")
        self.assertEqual(receipt2["build"], portable.BUILD)   # it continues under the current build
        self.assertEqual(FROZEN.read_bytes()[:4], b"PK\x03\x04")  # the frozen archive itself is unchanged

    def test_ambiguous_or_partial_early_records_fail_closed(self):
        def active(con):
            con.execute("UPDATE encounter_guard SET active=1")
        with self.assertRaisesRegex(ValueError, "inside an encounter need adjudication"):
            portable.restore(rewritten(FROZEN, db_change=active), self.dir / "a")

        def partial(con):
            ident, doc = next((i, json.loads(d)) for i, d in con.execute("SELECT id, document FROM actor")
                              if "creature" in json.loads(d))
            doc["creature"]["spent"] = []   # one field present: not the early shape, so strict validation applies
            con.execute("UPDATE actor SET document=? WHERE id=?", (json.dumps(doc), ident))
        with self.assertRaisesRegex(ValueError, "missing or unexpected fields"):
            portable.restore(rewritten(FROZEN, db_change=partial), self.dir / "b")

        def malformed(con):
            ident, doc = next((i, json.loads(d)) for i, d in con.execute("SELECT id, document FROM actor")
                              if "creature" in json.loads(d))
            doc["creature"].update(spent="all", burned="no")
            con.execute("UPDATE actor SET document=? WHERE id=?", (json.dumps(doc), ident))
        with self.assertRaises(ValueError):
            portable.restore(rewritten(FROZEN, db_change=malformed), self.dir / "c")

    def test_current_build_records_are_never_upgraded(self):
        # The same early-shaped record inside an M8.1 archive is refused: only the M8.0 reader upgrades.
        with TemporaryDirectory() as tmp:
            portable.verified_restore(FROZEN, Path(tmp) / "s", FROZEN_SHA)
            with closing(kernel.connect(Path(tmp) / "s/state.sqlite")) as db:
                portable.export(db, Path(tmp) / "m81.zip")

            def strip(con):
                ident, doc = next((i, json.loads(d)) for i, d in con.execute("SELECT id, document FROM actor")
                                  if "creature" in json.loads(d))
                del doc["creature"]["spent"], doc["creature"]["burned"]
                con.execute("UPDATE actor SET document=? WHERE id=?", (json.dumps(doc), ident))
            with self.assertRaisesRegex(ValueError, "missing or unexpected fields"):
                portable.restore(rewritten(Path(tmp) / "m81.zip", db_change=strip), self.dir / "d")


if __name__ == "__main__":
    unittest.main()
