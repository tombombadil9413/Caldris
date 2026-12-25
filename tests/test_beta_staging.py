"""Beta 0.1 private-world staging workflow (beta/stage_world.py), exercised with nonprivate synthetic content only.

The edition here is generated from the public synthetic fixtures with `synthetic` false, as a stand-in for the
reviewed creative baseline. It demonstrates the workflow, not compatibility of the actual world."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

from beta import stage_world
from test_m3 import fixture_records
from test_m4 import records
from test_m61 import ready

ROOT = Path(__file__).resolve().parents[1]
SECRET = "SYNTHETIC-SEALED-TRUTH-staging"


def origin(key, ancestry):
    row = deepcopy(next(r for r in records() if r["id"] == "fixture.origin"))
    row.update(id=key, name=key)
    row["data"].update(places=[dict(id="a", version=1)], ancestries=[ancestry], spells=[])
    return row


class StagingWorkflow(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.dir = Path(work.name)
        self.workspace = self.dir / "private"
        self.workspace.mkdir()

    def plan(self, ancestry=("ancestry.dwarf", 1), synthetic=False, launch_extra=None, **extra):
        pack = ready()
        pack.update(world="synthetic-staging-check", synthetic=synthetic)
        pack["calendar"][0]["anchor"]["year"] = 412
        pack["quest"][0]["truth"] = SECRET
        key = "test.origin"
        envelope = dict(pack=pack, catalogue=[origin(key, dict(id=ancestry[0], version=ancestry[1]))])
        launch = dict(edition=1, review=pack["review"], origins=[dict(id=key, version=1)], **(launch_extra or {}))
        files = {}
        for name, body in (("envelope", envelope), ("launch", launch), ("foundation", records())):
            path = self.dir / f"{name}.json"
            path.write_text(json.dumps(body))
            files[name] = str(path)
        plan = dict(dict(workspace=str(self.workspace), **files), **extra)
        path = self.dir / "plan.json"
        path.write_text(json.dumps(plan))
        return path

    def test_reviewed_edition_stages_inactive_with_a_redacted_receipt(self):
        receipt = stage_world.stage(self.plan())
        self.assertTrue(receipt["ok"], receipt.get("stopped_at"))
        self.assertEqual(receipt["readiness"], {"campaign_active": False, "edition": 1, "ready": True})
        self.assertEqual((receipt["counts"]["mode"], receipt["counts"]["actors"], receipt["counts"]["armed_timers"]),
                         ("staging", 0, 0))
        self.assertTrue((self.workspace / receipt["archive"]).is_file())
        stored = (self.workspace / "staging-receipt.json").read_text()
        self.assertNotIn(SECRET, stored)
        self.assertEqual(json.loads(stored)["archive_sha256"], receipt["archive_sha256"])
        names = [s["step"] for s in receipt["steps"]]
        for expected in ("init", "import-foundation", "import-population", "import-people", "world-check", "world-import",
                         "dm-manifest", "world-ready", "verify", "play-refused", "inactive", "export"):
            self.assertIn(expected, names)

    def test_an_unexecutable_starting_choice_stops_at_readiness(self):
        # Every catalogue ancestry and spell is executable since M8 section 7, so the stop is shown with a synthetic spell
        # that carries authored text and no program.
        path = self.plan(ancestry=("ancestry.human", 1))
        envelope = Path(json.loads(path.read_text())["envelope"])
        body = json.loads(envelope.read_text())
        spell = deepcopy(next(r for r in fixture_records() if r["kind"] == "spell"))
        spell.update(id="test.unmapped", version=1)
        data = spell["data"]
        data["authored"] = dict(id="test.unmapped", name="Synthetic unmapped spell", revision=1, visibility="dm_only",
                                currents=data["currents"], tier=data["tier"], base_mp=data["mp"])
        spell["data"].pop("program", None)
        body["catalogue"].insert(0, spell)
        body["catalogue"][1]["data"]["spells"] = [dict(id="test.unmapped", version=1)]
        envelope.write_text(json.dumps(body))
        receipt = stage_world.stage(path)
        self.assertEqual(receipt["stopped_at"], "world-ready")
        self.assertIn("unmapped starting choice", receipt["readiness"]["error"])
        self.assertFalse(receipt["ok"])

    def test_a_formerly_blocked_ancestry_is_ready(self):
        self.assertTrue(stage_world.stage(self.plan(ancestry=("ancestry.human", 1)))["ok"])

    def test_refusals_before_any_import(self):
        inside = ROOT / "review"
        self.assertEqual(stage_world.stage(self.plan(workspace=str(inside)))["stopped_at"], "workspace")
        self.assertEqual(stage_world.stage(self.plan(synthetic=True))["stopped_at"], "envelope-shape")
        self.assertFalse((inside / "staging-receipt.json").exists())
        (self.workspace / "staging-edition-1.sqlite").write_bytes(b"")
        self.assertEqual(stage_world.stage(self.plan())["stopped_at"], "fresh-database")

    def test_a_changed_catalogue_archive_or_launch_manifest_is_refused(self):
        pins = [(c, a, "0" * 64 if c == "import-perk-review" else p) for c, a, p in stage_world.CATALOGUES]
        with mock.patch.object(stage_world, "CATALOGUES", tuple(pins)):
            self.assertEqual(stage_world.stage(self.plan())["stopped_at"], "pin:review/Caldris-Perks-v0.1.zip")
        self.workspace = self.dir / "second"
        self.workspace.mkdir()
        receipt = stage_world.stage(self.plan(launch_extra=dict(manifest="f" * 64)))
        self.assertEqual(receipt["stopped_at"], "launch-manifest")


if __name__ == "__main__":
    unittest.main()
