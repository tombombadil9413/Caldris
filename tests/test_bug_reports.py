"""Issue #19: Beta 0.1 in-game bug reporting (host level, independent of gameplay). Synthetic saves only."""
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest import mock

import test_m4
from test_m61 import ready
from test_qa_p2_consolidated import Counted
from beta import bugreport
from engine import host, kernel as k, portable, world

ROOT = Path(__file__).resolve().parents[1]
SECRET = "SYNTHETIC-SEALED-TRUTH-7f3a"


class BugReports(unittest.TestCase):
    def setUp(self):
        test_m4.M4.setUp(self)
        self.path = self.root / "db"
        self.inbox = self.root / "workspace" / "bug-reports"
        self.inbox.mkdir(parents=True)
        env = mock.patch.dict(os.environ, {}, clear=False)
        env.start()
        self.addCleanup(env.stop)
        for key in ("CALDRIS_BUG_INBOX", "CALDRIS_BETA_WORKSPACE"):
            os.environ.pop(key, None)

    make = test_m4.M4.make
    tx = test_m4.M4.tx

    def commit(self, key, actions, faces=(), dm=False):
        rev = k.state(self.db)["revision"]
        return k.transact(self.db, dict(id=key, expected_revision=rev, actions=actions), Counted(*faces), dm=dm)

    def roll(self, key="roll", face=7):
        return self.commit(key, [dict(op="dice", count=1, sides=20, flat=0, reason="Synthetic", public=True)], (face,))

    def report(self, rid="r1", message="Report Bug", **extra):
        q = dict(id=rid, message=message, inbox=str(self.inbox), allow_ephemeral=True, **extra)
        return bugreport.report(self.path, q)

    def files(self):
        return sorted(p.name for p in self.inbox.iterdir())

    def fingerprint_save(self):
        return (hashlib.sha256(self.path.read_bytes()).hexdigest(), k.state(self.db),
                self.db.execute("SELECT count(*) FROM dice").fetchone()[0],
                self.db.execute("SELECT count(*) FROM transaction_log").fetchone()[0])

    # Routing ---------------------------------------------------------------------------------------------------
    def test_command_routing_is_standalone_and_case_insensitive(self):
        for text in ("Report Bug", "report bug", "  REPORT   BUG  ", "rEpOrT bUg:", "Report Bug:   "):
            self.assertEqual(bugreport.route(text), {"description": None, "verbatim": None}, text)
        self.assertEqual(bugreport.route("Report Bug: the door  opened twice\nthen closed  "),
                         {"description": "the door  opened twice\nthen closed",
                          "verbatim": " the door  opened twice\nthen closed  "})
        self.assertEqual(bugreport.route("report bug:Shop charged me 3 copper")["description"], "Shop charged me 3 copper")
        for text in ("I want to report bug", "Report Bugs", "Report Bug now", "report", None, 7):
            self.assertIsNone(bugreport.route(text), text)

    # Bare command and description ------------------------------------------------------------------------------
    def test_bare_command_captures_the_last_action_without_a_question(self):
        self.roll()
        rev = k.state(self.db)["revision"]
        before = self.fingerprint_save()
        out = self.report()
        self.assertTrue(out["saved"], out)
        self.assertEqual(self.fingerprint_save(), before)                     # nothing in the save changed
        rid = out["report_id"]
        self.assertRegex(rid, r"^BR-[0-9a-f]{16}$")
        self.assertEqual(self.files(), [rid + ".json", rid + ".md"])
        self.assertIn(rid, out["message"])
        self.assertEqual(Path(out["destination"]["markdown"]).resolve(), (self.inbox / (rid + ".md")).resolve())
        meta = json.loads((self.inbox / (rid + ".json")).read_text())
        self.assertEqual((meta["status"], meta["description"], meta["description_inferred"]), ("unreviewed", None, True))
        last = meta["context"]["last_transaction"]
        self.assertEqual((last["revision"], last["receipt_sha256"], last["actions"], last["dice"]),
                         (rev, hashlib.sha256(b"roll").hexdigest(), 1, [f"r{rev}#0"]))
        self.assertNotIn("result", last)                                       # QA: content is never copied
        self.assertEqual(meta["context"]["save_uid"], k.state(self.db)["save_uid"])
        self.assertEqual(meta["context"]["revision"], k.state(self.db)["revision"])
        self.assertIn("inferred from the last action and is unconfirmed", (self.inbox / (rid + ".md")).read_text())

    def test_player_description_is_kept_verbatim_with_host_context_labelled(self):
        self.roll()
        words = "The bandit's dagger  hit twice — once \"for free\".\nSecond line  "
        out = self.report(message="Report Bug: " + words, expected="one hit", observed="two hits",
                          shown="You roll 7. The dagger hits twice.")
        meta = json.loads(Path(out["destination"]["metadata"]).read_text())
        self.assertEqual((meta["description"], meta["description_verbatim"], meta["description_inferred"]),
                         (words.strip(), " " + words, False))                 # trailing spaces kept verbatim
        self.assertEqual(meta["host_supplied"], {"expected": "one hit", "observed": "two hits",
                                                 "shown": "You roll 7. The dagger hits twice."})
        text = Path(out["destination"]["markdown"]).read_text()
        self.assertIn("Expected (host-supplied)", text)
        self.assertIn("Shown to the player for the last action (host-supplied)", text)
        self.assertIn("> " + (" " + words).replace("\n", "\n> "), text)

    def test_runtime_fingerprint_matches_a_save_export(self):
        receipt = portable.export(self.db, self.root / "save.zip")
        info = bugreport.runtime()
        self.assertEqual((info["build"], info["schema"], info["fingerprint"]),
                         (portable.BUILD, 11, receipt["runtime"]["sha256"]))

    # Pending boundaries -----------------------------------------------------------------------------------------
    def install(self, milestone_at, decision_at=None):
        pack = ready()
        pack["milestone"][0].update(at=milestone_at, effect=dict(kind="private"), scope="a")
        pack["quest"][0]["deadline"]["at"] = milestone_at + 172800
        pack["quest"][0]["truth"] = SECRET
        world.install(self.db, pack)
        self.commit("locate", [dict(op="locate_fixture", actor="pc", place="a")], dm=True)
        if decision_at is not None:
            self.commit("gate", [dict(op="schedule", id="gate", due=decision_at, notice="Choose a road",
                                      decision=True, public=True)], dm=True)

    def test_reporting_during_a_pending_decision_leaves_it_pending(self):
        self.install(86400 * 9, decision_at=5)
        self.commit("wait", [dict(op="advance", seconds=10)], dm=True)
        step = host.next_step(self.db)
        self.assertEqual(step["required"], "answer")
        before = self.fingerprint_save()
        out = self.report(viewer="pc")
        self.assertTrue(out["saved"])
        self.assertEqual((self.fingerprint_save(), host.next_step(self.db)), (before, step))
        meta = json.loads(Path(out["destination"]["metadata"]).read_text())
        self.assertEqual(meta["context"]["pending_boundary"], {"required": "answer", "decision": "gate", "prompt": "Choose a road"})
        self.assertEqual(meta["context"]["viewer"]["place"]["id"], "a")
        self.commit("answer", [dict(op="answer", id="gate", choice="Continue")])   # play resumes normally
        self.assertIsNone(host.next_step(self.db)["required"])

    def test_private_state_is_not_reported(self):
        self.install(5)
        self.commit("pass", [dict(op="advance", seconds=10)], dm=True)            # DM action, private settlement due
        self.assertEqual(host.next_step(self.db)["required"], "settle_pending")
        out = self.report(viewer="pc")
        self.assertTrue(out["saved"])
        meta = json.loads(Path(out["destination"]["metadata"]).read_text())
        self.assertIn("withheld", meta["context"]["last_transaction"]["content"])
        self.assertNotIn("result", meta["context"]["last_transaction"])
        self.assertEqual(meta["context"]["pending_boundary"]["note"], "a private settlement is pending (details withheld)")
        pending = [r[0] for r in self.db.execute("SELECT id FROM pending")]
        for path in self.inbox.iterdir():
            body = path.read_text()
            self.assertNotIn(SECRET, body)
            for ident in pending:
                self.assertNotIn(ident, body)

    def test_a_flagged_public_action_on_the_dm_route_is_not_copied(self):
        # QA (Codex d451c7b): flags and op names do not bind the route to what the player saw. A DM-route roll marked
        # public, with a sealed fact in its reason and an identifying receipt id, must not reach the report.
        self.commit("ambush-" + SECRET, [dict(op="dice", count=1, sides=20, flat=0, reason=SECRET, public=True)],
                    (13,), dm=True)
        out = self.report(viewer="pc")
        self.assertTrue(out["saved"])
        for path in self.inbox.iterdir():
            body = path.read_text()
            self.assertNotIn(SECRET, body)
            self.assertNotIn('"faces"', body)
        last = json.loads(Path(out["destination"]["metadata"]).read_text())["context"]["last_transaction"]
        self.assertEqual(last["receipt_sha256"], hashlib.sha256(("ambush-" + SECRET).encode()).hexdigest())

    # Replay and failure -----------------------------------------------------------------------------------------
    def test_exact_replay_does_not_duplicate_and_a_changed_retry_is_refused(self):
        self.roll()
        first = self.report(message="Report Bug: x")
        self.roll("roll-2")
        again = self.report(message="Report Bug: x")
        self.assertEqual((again["saved"], again["replay"], again["report_id"]), (True, True, first["report_id"]))
        self.assertEqual(len(self.files()), 2)
        with self.assertRaisesRegex(ValueError, "conflicting bug report retry"):
            self.report(message="Report Bug: y")
        other = self.report(rid="r2", message="Report Bug: x")
        self.assertNotEqual(other["report_id"], first["report_id"])
        self.assertEqual(len(self.files()), 4)

    def test_without_a_persistent_folder_nothing_is_claimed_and_a_portable_report_is_returned(self):
        self.roll()
        out = bugreport.report(self.path, dict(id="r1", message="Report Bug"))
        self.assertFalse(out["saved"])
        self.assertIn("NOT saved", out["message"])
        self.assertEqual(out["reason"], "no persistent bug-report folder is configured")
        self.assertEqual(out["portable"]["metadata"]["report_id"], out["report_id"])
        self.assertIn(out["report_id"], out["portable"]["markdown"])
        self.assertEqual(self.files(), [])
        filed = bugreport.file_portable(dict(portable=out["portable"], inbox=str(self.inbox), allow_ephemeral=True))
        self.assertEqual((filed["saved"], filed["replay"], len(self.files())), (True, False, 2))
        self.assertTrue(bugreport.file_portable(dict(portable=out["portable"], inbox=str(self.inbox),
                                                     allow_ephemeral=True))["replay"])

    def test_refused_destinations(self):
        cases = {str(self.root / "missing"): "does not exist",
                 str(ROOT / "review"): "outside the Caldris source tree",
                 str(self.path.parent): "separate from the save's folder"}
        for folder, reason in cases.items():
            out = bugreport.report(self.path, dict(id="r-" + reason, message="Report Bug", inbox=folder, allow_ephemeral=True))
            self.assertFalse(out["saved"])
            self.assertIn(reason, out["reason"])
        temporary = bugreport.report(self.path, dict(id="r-temp", message="Report Bug", inbox=str(self.inbox)))
        self.assertFalse(temporary["saved"])
        self.assertIn("temporary storage", temporary["reason"])
        self.assertEqual(self.files(), [])

    def test_a_write_failure_is_reported_not_claimed(self):
        with mock.patch("beta.bugreport.os.replace", side_effect=OSError("disk full")):
            out = self.report()
        self.assertFalse(out["saved"])
        self.assertIn("disk full", out["reason"])
        self.assertFalse(any(p.suffix in (".json", ".md") for p in self.inbox.iterdir()))

    def test_a_failed_markdown_write_leaves_no_sidecar_and_a_retry_saves_both(self):
        # QA (Codex d451c7b): the sidecar is the commit record and is written last.
        self.roll()
        real = bugreport.os.replace
        def fail_markdown(src, dst):
            if str(dst).endswith(".md"):
                raise OSError("markdown destination failed")
            return real(src, dst)
        with mock.patch("beta.bugreport.os.replace", side_effect=fail_markdown):
            first = self.report(message="Report Bug: partial")
        self.assertFalse(first["saved"])
        self.assertFalse(any(p.suffix == ".json" for p in self.inbox.iterdir()))
        again = self.report(message="Report Bug: partial")
        self.assertEqual((again["saved"], again["replay"]), (True, False))
        self.assertEqual(self.files(), [again["report_id"] + ".json", again["report_id"] + ".md"])

    def test_a_replay_verifies_both_files_and_restores_a_missing_markdown(self):
        self.roll()
        first = self.report(message="Report Bug: x")
        md = Path(first["destination"]["markdown"])
        original = md.read_text()
        md.unlink()                                                            # sidecar without its Markdown
        again = self.report(message="Report Bug: x")
        self.assertEqual((again["saved"], again["replay"], again["repaired"]), (True, True, True))
        self.assertEqual(md.read_text(), original)
        self.assertIn("restored", again["message"])
        md.write_text("tampered")
        self.assertTrue(self.report(message="Report Bug: x")["repaired"])
        self.assertEqual(md.read_text(), original)
        self.assertFalse(self.report(message="Report Bug: x")["repaired"])
        md.unlink()
        with mock.patch("beta.bugreport.os.replace", side_effect=OSError("still failing")):
            refused = self.report(message="Report Bug: x")                    # never acknowledged when unverifiable
        self.assertFalse(refused["saved"])
        self.assertIn("still failing", refused["reason"])
        self.assertEqual(refused["portable"]["metadata"]["report_id"], first["report_id"])
        filed = bugreport.file_portable(dict(portable=refused["portable"], inbox=str(self.inbox), allow_ephemeral=True))
        self.assertEqual((filed["replay"], filed["repaired"]), (True, True))   # recovered without duplication
        self.assertEqual((md.read_text(), len(self.files())), (original, 2))

    def test_portable_import_validates_identity_schema_and_containment(self):
        self.roll()
        out = bugreport.report(self.path, dict(id="r1", message="Report Bug: portable"))
        base = dict(inbox=str(self.inbox), allow_ephemeral=True)
        good = out["portable"]["metadata"]
        outside = self.root / "outside"
        outside.mkdir()
        def bad(change, reason):
            meta = json.loads(json.dumps(good))
            change(meta)
            with self.assertRaisesRegex(ValueError, reason):
                bugreport.file_portable(dict(base, portable=dict(metadata=meta, markdown="ignored")))
        bad(lambda m: m.update(report_id="../outside/BR-0000000000000000"), "not canonical")
        bad(lambda m: m.update(report_id="BR-0000000000000000"), "not canonical")
        bad(lambda m: m.update(request_id="other"), "not canonical")
        bad(lambda m: m.update(format=1), "not a Caldris bug report")
        bad(lambda m: m.update(extra="x"), "schema")
        bad(lambda m: m.pop("triage"), "schema")
        bad(lambda m: m.update(status="fixed"), "status")
        bad(lambda m: m["host_supplied"].update(secret={"x": 1}), "host-supplied")
        bad(lambda m: m.update(description=None), "inconsistent description")
        self.assertEqual((self.files(), list(outside.iterdir())), ([], []))
        (self.inbox / (good["report_id"] + ".json")).symlink_to(outside / "elsewhere.json")
        with self.assertRaisesRegex(ValueError, "escapes the inbox"):
            bugreport.file_portable(dict(base, portable=out["portable"]))
        self.assertEqual(list(outside.iterdir()), [])
        (self.inbox / (good["report_id"] + ".json")).unlink()
        forged = dict(json.loads(json.dumps(good)), status="resolved")         # a forged file in the inbox is listed
        (self.inbox / "BR-ffffffffffffffff.json").write_text(json.dumps(forged))
        listed = bugreport.index(dict(base, status="all"))
        self.assertEqual((listed["count"], [i["file"] for i in listed["invalid"]]), (0, ["BR-ffffffffffffffff.json"]))
        with self.assertRaisesRegex(ValueError, "not canonical"):
            bugreport.export_portable(dict(portable=dict(metadata=dict(good, report_id="BR-ffffffffffffffff")),
                                           folder=str(outside)))
        self.assertTrue(bugreport.file_portable(dict(base, portable=out["portable"]))["saved"])

    def test_reporting_never_writes_the_save_or_draws_dice(self):
        self.roll()
        before = self.fingerprint_save()
        with mock.patch("engine.kernel.transact", side_effect=AssertionError("transact called")), \
                mock.patch("secrets.SystemRandom", side_effect=AssertionError("rng used")):
            self.assertTrue(self.report()["saved"])
        self.assertEqual(self.fingerprint_save(), before)
        with closing(bugreport._readonly(self.path)) as db:
            with self.assertRaises(Exception):
                db.execute("UPDATE state SET seconds=seconds+1")

    # Persistence, clarification and review ----------------------------------------------------------------------
    def test_reports_survive_save_restore_and_a_new_session(self):
        self.roll()
        first = self.report(message="Report Bug: before restore")
        receipt = portable.export(self.db, self.root / "save.zip")
        portable.verified_restore(self.root / "save.zip", self.root / "restored", receipt["sha256"])
        env = dict(os.environ, CALDRIS_BETA_WORKSPACE=str(self.inbox.parent))
        def cli(db, command, payload):
            return subprocess.run([sys.executable, "-B", str(ROOT / "caldris.py"), "--db", str(db), command,
                                   json.dumps(payload)], capture_output=True, text=True, env=env, cwd=self.root)
        listed = cli(self.root / "restored/state.sqlite", "report-bug-index", {"allow_ephemeral": True})
        self.assertEqual(listed.returncode, 0, listed.stderr)
        rows = json.loads(listed.stdout)["reports"]
        self.assertEqual([r["report_id"] for r in rows], [first["report_id"]])
        replay = cli(self.root / "restored/state.sqlite", "report-bug",
                     dict(id="r1", message="Report Bug: before restore", allow_ephemeral=True))
        self.assertEqual(json.loads(replay.stdout)["replay"], True)                # same save identity, same request
        fresh = cli(self.root / "restored/state.sqlite", "report-bug",
                    dict(id="after", message="rEpOrT bUg", allow_ephemeral=True))
        self.assertEqual(fresh.returncode, 0, fresh.stderr)
        self.assertEqual(json.loads(fresh.stdout)["saved"], True)
        self.assertEqual(len(self.files()), 4)
        refused = cli(self.root / "restored/state.sqlite", "report-bug", dict(id="x", message="look around"))
        self.assertEqual(refused.returncode, 1)
        self.assertIn("not a Report Bug command", refused.stderr)

    def test_clarification_index_and_separate_triage(self):
        self.roll()
        rid = self.report()["report_id"]
        base = dict(inbox=str(self.inbox), allow_ephemeral=True)
        self.assertFalse(bugreport.clarify(dict(base, report=rid, id="c1", text="It was the second roll"))["replay"])
        self.assertTrue(bugreport.clarify(dict(base, report=rid, id="c1", text="It was the second roll"))["replay"])
        with self.assertRaisesRegex(ValueError, "conflicting clarification retry"):
            bugreport.clarify(dict(base, report=rid, id="c1", text="changed"))
        self.assertIn("It was the second roll", (self.inbox / (rid + ".md")).read_text())
        self.assertEqual([r["report_id"] for r in bugreport.index(base)["reports"]], [rid])
        bugreport.mark(dict(base, report=rid, status="triaged", note="Reproduced on a synthetic save"))
        self.assertEqual(bugreport.index(base)["count"], 0)
        self.assertEqual(bugreport.index(dict(base, status="triaged"))["reports"][0]["status"], "triaged")
        with self.assertRaisesRegex(ValueError, "invalid report id"):
            bugreport.clarify(dict(base, report="../state", id="c2", text="x"))


    # Host support (beta distribution) --------------------------------------------------------------------------
    def test_chatgpt_sandbox_and_declared_roots_are_not_persistent(self):
        self.assertTrue(bugreport.ephemeral("/mnt/data/bug-reports"))
        other = self.root.parent / "declared-scratch-root"
        with mock.patch.dict(os.environ, {"CALDRIS_EPHEMERAL_ROOTS": str(other)}):
            self.assertTrue(bugreport.ephemeral(other / "inbox"))
        self.assertFalse(bugreport.ephemeral("/srv/caldris-persistent/bug-reports"))   # not under a temporary root

    def test_host_check_demonstrates_a_write_without_claiming_persistence(self):
        check = bugreport.host_check(dict(inbox=str(self.inbox), allow_ephemeral=True))
        self.assertEqual((check["usable"], check["write_verified"], check["ephemeral"], check["existing_reports"]),
                         (True, True, True, 0))
        self.assertIn("depends on the host", check["note"])
        self.assertEqual(self.files(), [])                                    # the probe file is removed
        bare = bugreport.host_check({})
        self.assertEqual((bare["usable"], bare["configured"]), (False, None))
        self.assertIn("report-bug-export", bare["fallback"])

    def test_portable_export_is_labelled_as_not_persisted(self):
        self.roll()
        out = bugreport.report(self.path, dict(id="r1", message="Report Bug: no folder"))
        self.assertFalse(out["saved"])
        outbox = self.root / "outbox"
        outbox.mkdir()
        exported = bugreport.export_portable(dict(portable=out["portable"], folder=str(outbox)))
        self.assertEqual((exported["exported"], exported["persisted"]), (True, False))
        self.assertIn("NOT stored persistently", exported["message"])
        self.assertEqual(sorted(p.name for p in outbox.iterdir()), [out["report_id"] + ".json", out["report_id"] + ".md"])
        with self.assertRaisesRegex(ValueError, "outside the Caldris source tree"):
            bugreport.export_portable(dict(portable=out["portable"], folder=str(ROOT / "review")))


if __name__ == "__main__":
    unittest.main()
