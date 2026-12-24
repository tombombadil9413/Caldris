"""Beta 0.1 launch: the one authorized staging-to-live activation transaction (scope.activate, kernel.ACTIVATION).

Exercised on a disposable nonprivate real-mode fixture: the public synthetic edition with `synthetic` false, staged by
beta/stage_world.py exactly as a reviewed real world is. Nothing here uses private world content."""
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest import mock

import test_beta_staging
from authoring.character_example import draft
from engine import characters, host, kernel, portable, scope
from test_m3 import Faces

ROOT = Path(__file__).resolve().parents[1]


class Activation(test_beta_staging.StagingWorkflow):
    def plan(self, **kw):
        # Two staged origins, so that an origin subset is a genuinely different launch selection.
        path = super().plan(**kw)
        files = json.loads(path.read_text())
        envelope = json.loads(Path(files["envelope"]).read_text())
        envelope["catalogue"].append(test_beta_staging.origin("test.second-origin", dict(id="ancestry.orc", version=1)))
        Path(files["envelope"]).write_text(json.dumps(envelope))
        launch = json.loads(Path(files["launch"]).read_text())
        launch["origins"].append(dict(id="test.second-origin", version=1))
        Path(files["launch"]).write_text(json.dumps(launch))
        return path

    def setUp(self):
        super().setUp()
        receipt = test_beta_staging.stage_world.stage(self.plan())
        self.assertTrue(receipt["ok"], receipt.get("stopped_at"))
        self.path = self.workspace / "staging-edition-1.sqlite"
        self.launch = json.loads((self.workspace / "launch-edition-1.json").read_text())
        self.db = kernel.connect(self.path)
        self.addCleanup(self.db.close)

    # The staging workflow's own tests run in their module, not again here.
    test_reviewed_edition_stages_inactive_with_a_redacted_receipt = None
    test_an_unexecutable_starting_choice_stops_at_readiness = None
    test_a_formerly_blocked_ancestry_is_ready = None
    test_refusals_before_any_import = None
    test_a_changed_catalogue_archive_or_launch_manifest_is_refused = None

    def statement(self):
        return scope.activation_statement(self.db, self.launch)["statement"]

    def request(self, **change):
        action = dict(op="activate_campaign", edition=1, launch=self.launch, save_uid=kernel.state(self.db)["save_uid"],
                      authorization=dict(by="player", statement=self.statement()))
        action.update(change)
        return dict(id=kernel.ACTIVATION, expected_revision=0, guard=scope.guard(self.db), actions=[action])

    def activate(self, **change):
        return kernel.transact(self.db, self.request(**change), dm=True)

    def unchanged(self):
        self.assertEqual(kernel.state(self.db)["revision"], 0)
        self.assertIsNone(kernel.activation(self.db))
        self.assertEqual(self.db.execute("SELECT count(*) FROM scheduled").fetchone()[0], 0)

    def tx(self, key, actions, dm=False):
        rev = kernel.state(self.db)["revision"]
        return kernel.transact(self.db, dict(id=key, expected_revision=rev, actions=actions), Faces(()), dm=dm)

    def doc(self, origin="test.origin"):
        return dict(draft(), origin=dict(id=origin, version=1), place=dict(id="a", version=1),
                    ancestry=dict(id="ancestry.dwarf", version=1), ancestry_choices={}, relationships=[], spells=[],
                    perks=[], gear=[])

    def create(self, ident, doc):
        rev = self.tx("draft-" + ident, [dict(op="edit_draft", actor=ident, changes=doc)])["revision"]
        self.tx("confirm-" + ident, [dict(op="confirm_draft", actor=ident, draft_revision=rev, confirm=True)])
        return characters.load(self.db, ident)

    # ------------------------------------------------------------------------------------------------------------
    def test_play_is_refused_before_activation(self):
        with self.assertRaisesRegex(ValueError, "the campaign is not activated"):
            self.tx("early", [dict(op="advance", seconds=1)], dm=True)
        with self.assertRaisesRegex(ValueError, "the campaign is not activated"):
            self.tx("draft-early", [dict(op="edit_draft", actor="pc", changes=self.doc())])
        self.assertFalse(kernel.active(self.db))
        self.unchanged()

    def test_unauthorized_stale_tampered_and_wrong_save_requests_are_refused(self):
        other = dict(self.launch, manifest="0" * 64)
        cases = [
            (dict(save_uid="f" * 32), "names another save"),
            (dict(edition=2), "latest installed edition"),
            (dict(launch=other, authorization=dict(by="player", statement=self.statement())), "wrong baseline digest"),
            (dict(launch=dict(self.launch, origins=[dict(id="test.missing", version=1)])), "unpinned origin"),
            (dict(authorization=dict(by="dm", statement=self.statement())), "authorized by the player"),
            (dict(authorization=dict(by="player", statement="yes")), "does not match"),
            (dict(authorization=None), "player authorization required"),
        ]
        for change, reason in cases:
            with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason):
                self.activate(**change)
            self.unchanged()
        with self.assertRaisesRegex(ValueError, "DM adjudication required"):
            kernel.transact(self.db, self.request())                         # the player route cannot activate
        with self.assertRaisesRegex(ValueError, "guarded DM request"):
            kernel.transact(self.db, {k: v for k, v in self.request().items() if k != "guard"}, dm=True)
        stale = self.request()
        stale["guard"] = dict(stale["guard"], stamp="0")
        with self.assertRaisesRegex(ValueError, "stale context"):
            kernel.transact(self.db, stale, dm=True)
        with self.assertRaisesRegex(ValueError, "reserved"):
            kernel.transact(self.db, dict(self.request(), id="some-other-id"), dm=True)
        with self.assertRaisesRegex(ValueError, "reserved"):
            kernel.transact(self.db, dict(self.request(), actions=self.request()["actions"] + [dict(op="advance", seconds=1)]), dm=True)
        self.unchanged()

    def test_the_confirmation_binds_the_exact_launch_request(self):
        # QA (Codex 6a07d9b): approving the full origin list must not authorize a different selection.
        approved = self.statement()
        subset = dict(self.launch, origins=self.launch["origins"][:1])
        reviewed = dict(self.launch, review=dict(self.launch["review"], critical=dict(by="x", notes="another pass")))
        for changed in (subset, reviewed):
            self.assertNotEqual(scope.activation_statement(self.db, changed)["statement"], approved)
            with self.assertRaisesRegex(ValueError, "does not match"):
                self.activate(launch=changed, authorization=dict(by="player", statement=approved))
            self.unchanged()
        self.assertIn("test.second-origin v1", approved)
        self.assertIn(scope.digest(self.launch), approved)
        outcome = self.activate()["outcomes"][0]
        self.assertEqual((outcome["launch_sha256"], len(outcome["origins"])), (scope.digest(self.launch), 2))

    def test_authorized_activation_is_one_transition_with_an_exact_replay(self):
        request = self.request()
        first = kernel.transact(self.db, request, dm=True)
        outcome = first["outcomes"][0]
        self.assertEqual((first["revision"], outcome["activated"], outcome["edition"], outcome["seconds"]), (1, True, 1, 0))
        self.assertEqual(outcome["manifest"], self.launch["manifest"])
        self.assertTrue(kernel.active(self.db))
        self.assertEqual(kernel.state(self.db)["mode"], "staging")              # never relabelled synthetic
        armed = self.db.execute("SELECT count(*) FROM scheduled WHERE resolved=0").fetchone()[0]
        self.assertEqual(outcome["armed_events"], armed)
        self.assertGreater(armed, 0)
        self.assertEqual(kernel.transact(self.db, request, dm=True), first)    # exact retry: same receipt
        self.assertEqual((kernel.state(self.db)["revision"],
                          self.db.execute("SELECT count(*) FROM scheduled").fetchone()[0]), (1, armed))
        changed = json.loads(json.dumps(request))
        changed["actions"][0]["authorization"] = dict(by="player", statement="I changed my mind")
        with self.assertRaisesRegex(ValueError, "conflicting retry"):
            kernel.transact(self.db, changed, dm=True)
        portable.validate(self.db)
        self.assertTrue(scope.readiness(self.db, self.launch)["campaign_active"])
        with self.assertRaisesRegex(ValueError, "no inactive staging save"):
            scope.activation_statement(self.db, self.launch)

    def test_a_failure_inside_activation_rolls_everything_back(self):
        with mock.patch("engine.timeline.initialize", side_effect=ValueError("simulated failure")), \
                self.assertRaisesRegex(ValueError, "simulated failure"):
            self.activate()
        self.unchanged()
        self.assertEqual(self.activate()["outcomes"][0]["activated"], True)    # the same request then succeeds

    def test_create_play_save_and_restore_after_activation(self):
        self.activate()
        pc = self.create("pc", self.doc())
        self.assertEqual(pc["place"]["id"], "a")
        rev = self.tx("draft-other", [dict(op="edit_draft", actor="other", changes=self.doc(origin="fixture.origin"))])["revision"]
        self.assertEqual(characters.draft_view(self.db, "other")["invalid"], "origin not offered at this launch")
        with self.assertRaisesRegex(ValueError, "draft changed, incomplete or invalid"):
            self.tx("confirm-other", [dict(op="confirm_draft", actor="other", draft_revision=rev, confirm=True)])
        self.tx("wait", [dict(op="advance", seconds=30)], dm=True)
        before = kernel.state(self.db)
        self.assertEqual(before["seconds"], 30)
        receipt = portable.export(self.db, self.dir / "live.zip")
        portable.verified_restore(self.dir / "live.zip", self.dir / "restored", receipt["sha256"])
        restored = kernel.connect(self.dir / "restored" / "state.sqlite")
        self.addCleanup(restored.close)
        self.assertEqual(kernel.state(restored), before)
        self.assertTrue(kernel.active(restored))
        # The armed authored milestone (fixture second 60, private effect) fires after restore and stops for the DM.
        rev = kernel.state(restored)["revision"]
        out = kernel.transact(restored, dict(id="after-restore", expected_revision=rev, actions=[dict(op="advance", seconds=60)]),
                              Faces(()), dm=True)
        self.assertEqual((kernel.state(restored)["seconds"], out["outcomes"][0].get("stop")), (60, "pending"))
        self.assertEqual(host.next_step(restored)["required"], "settle_pending")

    def test_a_forged_activation_receipt_fails_verification(self):
        self.activate()
        row = self.db.execute("SELECT request,result FROM transaction_log WHERE id=?", (kernel.ACTIVATION,)).fetchone()
        request = json.loads(row["request"])
        request["actions"][0]["launch"]["manifest"] = "0" * 64
        self.db.execute("UPDATE transaction_log SET request=? WHERE id=?", (kernel.encode(request), kernel.ACTIVATION))
        with self.assertRaisesRegex(ValueError, "activation does not match its baseline"):
            portable.validate(self.db)

    def test_cli_status_statement_and_activation(self):
        def cli(*args):
            out = subprocess.run([sys.executable, "-B", str(ROOT / "caldris.py"), "--db", str(self.path), *args],
                                 capture_output=True, text=True, cwd=self.dir)
            return out.returncode, json.loads(out.stdout or out.stderr)
        code, status = cli("campaign-status", "{}")
        self.assertEqual((code, status["campaign_active"], status["play_allowed"]), (0, False, False))
        code, stmt = cli("activation-statement", json.dumps(self.launch))
        self.assertEqual(code, 0)
        self.assertIn(kernel.state(self.db)["save_uid"], stmt["statement"])
        code, _ = cli("adjudicate", json.dumps(self.request()))
        self.assertEqual(code, 0)
        code, status = cli("campaign-status", "{}")
        self.assertEqual((status["campaign_active"], status["activation"]["revision"]), (True, 1))

    def test_a_synthetic_save_cannot_be_activated(self):
        synthetic = self.dir / "synthetic.sqlite"
        kernel.init(synthetic, synthetic=True)
        db = kernel.connect(synthetic)
        self.addCleanup(db.close)
        request = dict(self.request(), guard=scope.guard(db))
        with self.assertRaisesRegex(ValueError, "fresh inactive staging save"):
            kernel.transact(db, request, dm=True)


if __name__ == "__main__":
    unittest.main()
