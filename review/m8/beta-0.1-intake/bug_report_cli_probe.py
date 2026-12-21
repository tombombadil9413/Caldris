"""Independent native CLI evidence for issue 19 using a disposable synthetic save."""
from pathlib import Path
import json
import os
import subprocess
import sys
from tempfile import TemporaryDirectory

from engine import host
from test_bug_reports import BugReports

ROOT = Path(__file__).resolve().parents[3]


def cli(database, command, *args, expected_code=0):
    argv = [sys.executable, "-B", str(ROOT / "caldris.py"), "--db", str(database), command]
    argv.extend(json.dumps(arg) if isinstance(arg, dict) else str(arg) for arg in args)
    process = subprocess.run(argv, cwd=ROOT, capture_output=True, text=True)
    assert process.returncode == expected_code, (command, process.stdout, process.stderr)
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
            os.environ["CALDRIS_BETA_WORKSPACE"] = str(workspace)

            request = dict(id="bare-native", message="rEpOrT bUg", viewer="pc")
            saved = cli(case.path, "report-bug", request)
            metadata = json.loads(Path(saved["destination"]["metadata"]).read_text())
            assert saved["saved"] and metadata["description_inferred"]
            assert metadata["context"]["last_public_action"]["receipt"] == "known-roll", metadata["context"]
            assert metadata["context"]["pending_boundary"] == dict(required="answer", decision="test-prompt", prompt="Choose")

            archive = workspace / "trusted.zip"
            receipt = cli(case.path, "export", archive)
            assert metadata["runtime"]["fingerprint"] == receipt["runtime"]["sha256"]
            restored = workspace / "restored"
            cli(case.path, "verify-restore", archive, restored, receipt["sha256"])
            replay = cli(restored / "state.sqlite", "report-bug", request)
            assert replay["saved"] and replay["replay"] and replay["report_id"] == saved["report_id"]
            assert cli(case.path, "report-bug-index", {})["count"] == 1

            described = cli(case.path, "report-bug", dict(id="described-native", message="Report Bug: gate opened twice  "))
            desc = json.loads(Path(described["destination"]["metadata"]).read_text())["description"]
            refusal = cli(case.path, "report-bug", dict(id="portable-native", message="Report Bug",
                          inbox=str(workspace / "absent")), expected_code=1)
            assert not refusal["saved"] and "portable" in refusal
            filed = cli(case.path, "report-bug-file", dict(portable=refusal["portable"]))
            assert filed["saved"] and filed["report_id"] == refusal["report_id"]

            request = dict(id="failed-markdown", message="Report Bug", inbox=str(workspace / "absent"))
            refused = cli(case.path, "report-bug", request, expected_code=1)
            report_id = refused["report_id"]
            # Simulate a normal destination failure on the Markdown file only. The sidecar remains writable.
            broken = inbox / (report_id + ".md")
            broken.mkdir()
            del request["inbox"]
            failed = cli(case.path, "report-bug", request, expected_code=1)
            assert not failed["saved"] and "portable" in failed
            broken.rmdir()
            repeated = cli(case.path, "report-bug", request)
            missing = not Path(repeated["destination"]["markdown"]).is_file()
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
