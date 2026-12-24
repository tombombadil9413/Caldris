"""Beta 0.1 host session tool (beta/host_session.py): the checked start, readback, activation and checkpoint path.

Exercised on the disposable nonprivate staged fixture (test_beta_staging) packaged with beta/build_private_package.py.
The fixture distribution is a stand-in whose runtime is this source tree; its integrity check is the one thing
replaced, because the real check needs a built distribution and the distribution's own verification covers it."""
import hashlib
import io
import json
from pathlib import Path
import os
import subprocess
import sys
import unittest
from unittest import mock
import zipfile

import test_beta_staging
from authoring.character_example import draft
from beta import build_private_package as bp
from beta import host_session as hs
from beta.bugreport import runtime
from test_beta_conversion import fake_distribution

ROOT = Path(__file__).resolve().parents[1]


class HostSession(test_beta_staging.StagingWorkflow):
    test_reviewed_edition_stages_inactive_with_a_redacted_receipt = None
    test_an_unexecutable_starting_choice_stops_at_readiness = None
    test_a_formerly_blocked_ancestry_is_ready = None
    test_refusals_before_any_import = None
    test_a_changed_catalogue_archive_or_launch_manifest_is_refused = None

    def setUp(self):
        super().setUp()
        receipt = test_beta_staging.stage_world.stage(self.plan())
        self.assertTrue(receipt["ok"], receipt.get("stopped_at"))
        self.fingerprint = runtime()["fingerprint"]
        dist = fake_distribution(self.dir / "Caldris-Beta-0.1-Host-Candidate-0.zip", fingerprint=self.fingerprint,
                                 tool=(ROOT / "beta" / "host_session.py").read_bytes())
        for name in ("conversion.json", "source.zip"):
            (self.dir / name).write_bytes(b"{}")
        plan = self.dir / "package.plan.json"
        plan.write_text(json.dumps(dict(out=str(self.dir / "package"), distribution=str(dist), staging=str(self.workspace),
                                        conversion=str(self.dir / "conversion.json"), source=str(self.dir / "source.zip"))))
        built = bp.build(plan)
        self.package, self.package_sha = built["package"], built["sha256"]
        # The stand-in distribution's runtime is this tree; its integrity check is replaced (see the module docstring).
        def unpack(session, archive, dest):
            dest.mkdir(parents=True)
            os.symlink(ROOT, dest / "Caldris-Beta-0.1-Host-Candidate-0")
            return dest / "Caldris-Beta-0.1-Host-Candidate-0"
        patches = (mock.patch.object(hs.Session, "unpack_distribution", unpack),
                   mock.patch.object(hs.Session, "verify_runtime", lambda session, rt: dict(
                       distribution="Caldris-Beta-0.1-Host-Candidate-0", commit="test",
                       runtime_fingerprint=self.fingerprint, members=0)))
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def run_tool(self, *args, home="home"):
        out = io.StringIO()
        with mock.patch("sys.stdout", out):
            code = hs.main([*args, "--home", str(self.dir / home)])
        text = out.getvalue()
        return code, text

    def tool(self, *args, home="home", expect=0):
        code, text = self.run_tool(*args, home=home)
        self.assertEqual(code, expect, text)
        return json.loads(text)

    def start(self, home="home", **kw):
        extra = [x for k, v in kw.items() for x in ("--" + k.replace("_", "-"), v)]
        return self.tool("start", self.package, "--package-sha", self.package_sha, *extra, home=home)

    def transact(self, key, actions, home="home"):
        status = self.tool("status", home=home)
        request = dict(id=key, expected_revision=status["revision"], actions=actions)
        (self.dir / "request.json").write_text(json.dumps(request))
        here = os.getcwd()
        os.chdir(self.dir)
        try:
            code, text = self.run_tool("cli", "transact", "@request.json", home=home)
        finally:
            os.chdir(here)
        self.assertEqual(code, 0, text)
        return [json.loads(line) for line in text.strip().splitlines()][-1]["session"]

    def doc(self):
        return dict(draft(), origin=dict(id="test.origin", version=1), place=dict(id="a", version=1),
                    ancestry=dict(id="ancestry.dwarf", version=1), ancestry_choices={}, relationships=[], spells=[],
                    perks=[], gear=[])

    # ------------------------------------------------------------------------------------------------------------
    def test_start_restores_the_staged_world_and_reads_back_state(self):
        started = self.start()
        status = started["status"]
        self.assertEqual((status["revision"], status["campaign_active"], status["play_allowed"]), (0, False, False))
        self.assertEqual((status["drafts"], status["characters"], status["revisions_not_in_a_checkpoint"]), ([], [], 0))
        self.assertNotIn("warning", status)
        self.assertIn("live save already exists", self.tool("start", self.package, "--package-sha", self.package_sha,
                                                            expect=1)["refused"])

    def test_package_refusals_leave_no_save(self):
        self.assertIn("trusted SHA-256", self.tool("start", self.package, "--package-sha", "0" * 64, expect=1)["refused"])
        partial = self.dir / "partial.zip"
        with zipfile.ZipFile(self.package) as src, zipfile.ZipFile(partial, "w") as dst:
            for info in src.infolist():
                if not info.filename.endswith("world/staging-edition-1.zip"):
                    dst.writestr(info, src.read(info))
        digest = hashlib.sha256(partial.read_bytes()).hexdigest()
        self.assertIn("missing ['world/staging-edition-1.zip']",
                      self.tool("start", str(partial), "--package-sha", digest, expect=1)["refused"])
        self.assertIn("no live save", self.tool("status", expect=1)["refused"])

    def test_activation_needs_the_exact_statement_and_checkpoints_at_once(self):
        self.start()
        statement = self.tool("statement")["statement"]
        wrong = self.dir / "wrong.txt"
        wrong.write_text(statement.replace("starting origins", "origins"))
        self.assertIn("not exactly the current activation statement",
                      self.tool("activate", "--statement-file", str(wrong), expect=1)["refused"])
        self.assertFalse(self.tool("status")["campaign_active"])
        confirmed = self.dir / "confirmed.txt"
        confirmed.write_text(statement)
        result = self.tool("activate", "--statement-file", str(confirmed))
        self.assertTrue(result["activated"])
        status = result["checkpoint"]["status"]
        self.assertEqual((status["revision"], status["activated_at_revision"], status["revisions_not_in_a_checkpoint"]),
                         (1, 1, 0))
        self.assertEqual(len(result["checkpoint"]["download"]["files"]), 2)

    def test_unsaved_work_is_reported_and_a_checkpoint_resumes_after_a_reset(self):
        self.start()
        confirmed = self.dir / "confirmed.txt"
        confirmed.write_text(self.tool("statement")["statement"])
        self.tool("activate", "--statement-file", str(confirmed))
        line = self.transact("draft-pc", [dict(op="edit_draft", actor="pc", changes=self.doc())])
        self.assertEqual((line["revision"], line["revisions_not_in_a_checkpoint"]), (2, 1))
        self.assertIn("sandbox reset loses it", line["warning"])
        status = self.tool("status")
        self.assertEqual([(d["id"], d["draft_revision"], d["confirmable"]) for d in status["drafts"]], [("pc", 2, True)])
        kept = self.tool("checkpoint")
        self.assertEqual((kept["unchanged"], kept["status"]["revisions_not_in_a_checkpoint"]), (False, 0))
        self.assertTrue(self.tool("checkpoint")["unchanged"])
        archive, sha = kept["download"]["files"][0], kept["download"]["sha256"]
        # A sandbox reset: a new home, started from the package and the checkpoint the player kept.
        self.assertIn("does not match trusted digest", self.tool("start", self.package, "--package-sha", self.package_sha,
                                                   "--save", archive, "--save-sha", "0" * 64, home="after", expect=1)["refused"])
        resumed = self.start(home="after", save=archive, save_sha=sha)["status"]
        for key in ("save_uid", "revision", "campaign_active", "drafts"):
            self.assertEqual(resumed[key], kept["status"][key], key)
        self.assertEqual(resumed["revisions_not_in_a_checkpoint"], 0)

    def test_a_save_from_another_runtime_is_refused(self):
        with mock.patch.object(hs.Session, "verify_runtime", lambda session, rt: dict(
                distribution="x", commit="x", runtime_fingerprint="e" * 64, members=0)):
            self.assertIn("runtime", self.tool("start", self.package, "--package-sha", self.package_sha, expect=1)["refused"])
        self.assertFalse((self.dir / "home" / "save").exists())
        self.assertIn("no live save", self.tool("status", expect=1)["refused"])

    def test_the_packaged_tool_runs_standalone(self):
        with zipfile.ZipFile(self.package) as z:
            tool = z.read(bp.NAME + "/host_session.py")
        self.assertEqual(tool, (ROOT / "beta" / "host_session.py").read_bytes())
        script = self.dir / "host_session.py"
        script.write_bytes(tool)
        out = subprocess.run([sys.executable, "-I", "-B", str(script), "status", "--home", str(self.dir / "none")],
                             capture_output=True, text=True, cwd=self.dir)
        self.assertEqual(out.returncode, 1)
        self.assertIn("no live save", json.loads(out.stdout)["refused"])


if __name__ == "__main__":
    unittest.main()
