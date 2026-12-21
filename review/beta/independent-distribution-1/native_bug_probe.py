"""Independent native CLI evidence for issue 19 using a disposable synthetic save."""
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from engine import host
from test_bug_reports import BugReports

ROOT = Path.cwd()


def cli(workspace, database, command, *args, expected_codes=(0,)):
    argv = [sys.executable, "-B", str(ROOT / "caldris.py"), "--db", str(database), command]
    argv.extend(json.dumps(arg) if isinstance(arg, dict) else str(arg) for arg in args)
    env = dict(os.environ, CALDRIS_BETA_WORKSPACE=str(workspace))
    env.pop("CALDRIS_BUG_INBOX", None)
    env.pop("CALDRIS_EPHEMERAL_ROOTS", None)
    process = subprocess.run(argv, cwd=ROOT, env=env, capture_output=True, text=True)
    assert process.returncode in expected_codes, (command, process.stdout, process.stderr)
    return json.loads(process.stdout or process.stderr)


def main(root):
    case = BugReports()
    case.setUp()
    try:
        case.commit("schedule", [dict(op="schedule", id="test-prompt", due=1, notice="Choose",
                                      decision=True, public=True)], dm=True)
        case.roll("known-roll", 12)
        case.commit("tick", [dict(op="advance", seconds=1)])
        before = case.fingerprint_save()
        assert host.next_step(case.db)["required"] == "answer"
        with TemporaryDirectory(dir=root, prefix="bug-cli-") as name:
            workspace = Path(name)
            inbox = workspace / "bug-reports"
            inbox.mkdir()

            request = dict(id="bare-native", message="rEpOrT bUg", viewer="pc")
            saved = cli(workspace, case.path, "report-bug", request)
            metadata = json.loads(Path(saved["destination"]["metadata"]).read_text())
            assert saved["saved"] and metadata["description_inferred"]
            assert metadata["context"]["last_public_action"]["receipt"] == "known-roll", metadata["context"]
            assert metadata["context"]["pending_boundary"] == dict(required="answer", decision="test-prompt", prompt="Choose")

            archive = workspace / "trusted.zip"
            receipt = cli(workspace, case.path, "export", archive)
            assert metadata["runtime"]["fingerprint"] == receipt["runtime"]["sha256"]
            restored = workspace / "restored"
            cli(workspace, case.path, "verify-restore", archive, restored, receipt["sha256"])
            replay = cli(workspace, restored / "state.sqlite", "report-bug", request)
            assert replay["saved"] and replay["replay"] and replay["report_id"] == saved["report_id"]
            assert cli(workspace, case.path, "report-bug-index", {})["count"] == 1

            described = cli(workspace, case.path, "report-bug", dict(id="described-native", message="Report Bug: gate opened twice  "))
            desc = json.loads(Path(described["destination"]["metadata"]).read_text())["description"]
            refusal = cli(workspace, case.path, "report-bug", dict(id="portable-native", message="Report Bug",
                          inbox=str(workspace / "absent")), expected_codes=(1,))
            assert not refusal["saved"] and "portable" in refusal
            filed = cli(workspace, case.path, "report-bug-file", dict(portable=refusal["portable"]))
            assert filed["saved"] and filed["report_id"] == refusal["report_id"]

            request = dict(id="failed-markdown", message="Report Bug", inbox=str(workspace / "absent"))
            refused = cli(workspace, case.path, "report-bug", request, expected_codes=(1,))
            report_id = refused["report_id"]
            # Simulate a normal destination failure on the Markdown file only. The sidecar remains writable.
            broken = inbox / (report_id + ".md")
            broken.mkdir()
            del request["inbox"]
            failed = cli(workspace, case.path, "report-bug", request, expected_codes=(1,))
            assert not failed["saved"] and "portable" in failed
            broken.rmdir()
            repeated = cli(workspace, case.path, "report-bug", request, expected_codes=(0, 1))
            missing = not (inbox / f"{report_id}.md").is_file()
            assert case.fingerprint_save() == before
            print(json.dumps(dict(native_bare=True, case_insensitive=True, pending_decision_retained=True,
                                  save_unchanged=True, replay_after_trusted_restore=True, fallback_filed=True,
                                  description_trailing_spaces_preserved=desc.endswith("  "),
                                  incomplete_report_retry_claimed_saved=repeated["saved"],
                                  incomplete_report_markdown_missing=missing, storage="local persistent folder")))
    finally:
        case.doCleanups()


if __name__ == "__main__":
    main(Path(sys.argv[1]))
