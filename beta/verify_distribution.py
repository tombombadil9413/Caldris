"""Verify an installed Beta 0.1 host distribution, from the folder that holds caldris.py.

    python3.12 -B beta/verify_distribution.py [--workspace DIR] [--full]

1. Integrity: every member listed in DISTRIBUTION.json is present with its SHA-256, nothing else is present, and the
   runtime fingerprint matches.
2. Host self-test with native commands on a disposable synthetic save in the workspace:
   - beta-host-check;
   - report-bug saved, then exactly replayed without a duplicate;
   - the save unchanged byte for byte;
   - report-bug-index;
   - export and verify-restore of the save, then the inbox still listed from the restored save;
   - the no-folder fallback returning a portable report, and report-bug-export.
3. Targeted regression: the bug-report, staging-workflow, AW-01 and personal-beta modules (--full: whole suite).
Without --workspace, a temporary folder is used and every result says it is temporary. A temporary folder
demonstrates the commands, not persistence. Writes VERIFIED.json beside DISTRIBUTION.json and exits non-zero on any
failure.
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
MODULES = ("test_bug_reports", "test_beta_staging", "test_beta_activation", "test_beta_conversion", "test_beta_host_session", "test_aw01_readiness", "test_qa_p2_live", "test_qa_p2_beta")


def fail(message):
    raise SystemExit("VERIFY FAILED: " + message)


def integrity():
    manifest = json.loads((ROOT / "DISTRIBUTION.json").read_text())
    present = {p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*")
               if p.is_file() and "__pycache__" not in p.parts and p.name not in ("DISTRIBUTION.json", "VERIFIED.json")}
    listed = set(manifest["files"])
    if present != listed:
        fail(f"members differ: missing {sorted(listed - present)[:5]}, unexpected {sorted(present - listed)[:5]}")
    for name, digest in manifest["files"].items():
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != digest:
            fail("digest mismatch: " + name)
    sys.path.insert(0, str(ROOT))
    from beta.bugreport import runtime
    if runtime()["fingerprint"] != manifest["runtime_fingerprint"]:
        fail("runtime fingerprint mismatch")
    return manifest


def cli(env, db, command, payload=None, expect=0):
    args = [sys.executable, "-B", str(ROOT / "caldris.py")] + (["--db", str(db)] if db else []) + [command]
    if payload is not None:
        args.append(payload if isinstance(payload, str) else json.dumps(payload))
    proc = subprocess.run(args, cwd=ROOT, env=env, capture_output=True, text=True)
    if proc.returncode != expect:
        fail(f"{command} exited {proc.returncode}: {(proc.stdout + proc.stderr)[-400:]}")
    return json.loads(proc.stdout if proc.stdout.strip() else proc.stderr)


def host_selftest(workspace, temporary):
    inbox = workspace / "bug-reports"
    saves = workspace / "saves"
    for folder in (inbox, saves):
        folder.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, CALDRIS_BETA_WORKSPACE=str(workspace))
    env.pop("CALDRIS_BUG_INBOX", None)
    extra = {"allow_ephemeral": True} if temporary else {}
    db = saves / "selftest.sqlite"
    if db.exists():
        fail(f"{db} already exists; use a fresh workspace")
    cli(env, db, "init-fixture")
    check = cli(env, None, "beta-host-check", dict(extra))
    if not (check["usable"] and check["write_verified"]):
        fail("host check: " + str(check.get("reason")))
    before = hashlib.sha256(db.read_bytes()).hexdigest()
    request = dict(id="selftest-1", message="report bug: distribution self-test", **extra)
    first = cli(env, db, "report-bug", request)
    again = cli(env, db, "report-bug", request)
    if not (first["saved"] and again["replay"] and again["report_id"] == first["report_id"]):
        fail("report-bug save or replay")
    if hashlib.sha256(db.read_bytes()).hexdigest() != before:
        fail("reporting changed the save")
    listed = cli(env, None, "report-bug-index", dict(extra))
    if [r["report_id"] for r in listed["reports"]] != [first["report_id"]]:
        fail("index")
    receipt = cli(env, db, "export", str(saves / "selftest.zip"))
    restored = saves / "restored"
    proc = subprocess.run([sys.executable, "-B", str(ROOT / "caldris.py"), "verify-restore", str(saves / "selftest.zip"),
                           str(restored), receipt["sha256"]], cwd=ROOT, env=env, capture_output=True, text=True)
    if proc.returncode != 0:
        fail("verify-restore: " + (proc.stdout + proc.stderr)[-400:])
    after = cli(env, restored / "state.sqlite", "report-bug", dict(request))
    if not after["replay"]:
        fail("replay after restore")
    bare_env = {k: v for k, v in env.items() if k not in ("CALDRIS_BETA_WORKSPACE", "CALDRIS_BUG_INBOX")}
    unsaved = cli(bare_env, db, "report-bug", dict(id="selftest-2", message="Report Bug"), expect=1)
    if unsaved["saved"] or "portable" not in unsaved:
        fail("fallback without a folder")
    outbox = workspace / "outbox"
    outbox.mkdir(exist_ok=True)
    exported = cli(bare_env, None, "report-bug-export", dict(portable=unsaved["portable"], folder=str(outbox)))
    if exported["persisted"] is not False:
        fail("export must not claim persistence")
    return dict(workspace=str(workspace), temporary=temporary, host_check=check, report_id=first["report_id"],
                replay=True, save_unchanged=True, restored_replay=True, fallback_reason=unsaved["reason"],
                exported_files=sorted(Path(p).name for p in exported["files"].values()))


def regression(full):
    env = dict(os.environ, PYTHONPATH=f"{ROOT}:{ROOT / 'tests'}")
    args = ["-m", "unittest", "discover", "-s", "tests"] if full else ["-m", "unittest", *MODULES]
    proc = subprocess.run([sys.executable, "-B", *args], cwd=ROOT if full else ROOT / "tests", env=env,
                          capture_output=True, text=True)
    tail = (proc.stderr or proc.stdout).strip().splitlines()
    if proc.returncode != 0:
        failed = [line for line in tail if line.startswith(("FAIL:", "ERROR:"))]
        fail("regression:\n" + "\n".join(failed[:60] + tail[-3:]))
    return [line for line in tail if line.startswith(("Ran ", "OK"))]


def main():
    args = sys.argv[1:]
    full = "--full" in args
    workspace = Path(args[args.index("--workspace") + 1]).expanduser().resolve() if "--workspace" in args else None
    manifest = integrity()
    temporary = workspace is None
    if temporary:
        workspace = Path(tempfile.mkdtemp(prefix="caldris-beta-verify-"))
    else:
        workspace.mkdir(parents=True, exist_ok=True)
        sys.path.insert(0, str(ROOT))
        from beta.bugreport import ephemeral
        temporary = ephemeral(workspace)
    result = dict(distribution=manifest["distribution"], commit=manifest["commit"], build=manifest["build"],
                  runtime_fingerprint=manifest["runtime_fingerprint"], members=len(manifest["files"]),
                  python=sys.version.split()[0], host=host_selftest(workspace, temporary), regression=regression(full),
                  full_suite=full,
                  persistence="not demonstrated: a local write shows only that the folder is writable now; read a report "
                              "back in a new session on the real host to demonstrate persistence")
    (ROOT / "VERIFIED.json").write_text(json.dumps(result, indent=1, sort_keys=True) + "\n")
    print(json.dumps(result, indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
