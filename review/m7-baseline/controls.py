"""M7 baseline reconciliation controls. Run from the repository root:

    python -B review/m7-baseline/controls.py WORKDIR NEW_CHECKPOINT.zip

WORKDIR and the checkpoint path must not exist. Nothing in checkpoint/ is
modified except creation of the new checkpoint and its receipt. Every CLI call
records its argument list, exit code and a short output excerpt.
"""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import hashlib, json, platform, sqlite3, subprocess, sys, time

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
import review_m61  # noqa: E402
from engine import kernel, portable  # noqa: E402

OLD = ROOT/"checkpoint/Caldris-6.0-master-M6.1-staging.zip"
OLD_RECEIPT = ROOT/"checkpoint/Caldris-6.0-master-M6.1-staging.receipt.json"
M6 = ROOT/"checkpoint/Caldris-6.0-master-M6-staging.zip"
sha = lambda b: hashlib.sha256(b).hexdigest()
log = []


def run(args, cwd=ROOT, expect=0):
    t = time.perf_counter()
    p = subprocess.run([sys.executable, "-B", *map(str, args)], cwd=cwd, capture_output=True, text=True)
    entry = dict(args=["python", "-B", *map(str, args)], cwd=str(cwd), exit=p.returncode,
                 ms=round(1000*(time.perf_counter()-t), 1), out=(p.stdout or p.stderr).strip()[-400:])
    log.append(entry)
    assert (p.returncode == 0) == (expect == 0), entry
    return p.stdout


def engine_files(zip_path):
    with ZipFile(zip_path) as z:
        return {n: sha(z.read(n)) for n in z.namelist() if n.startswith("engine/") or n == "caldris.py"}


def tampered(src, dst, member, mutate):
    with ZipFile(src) as a, ZipFile(dst, "x", ZIP_DEFLATED) as b:
        for n in a.namelist():
            data = a.read(n)
            b.writestr(n, mutate(data) if n == member else data)


def main(work, new):
    work, new = Path(work), Path(new)
    assert not work.exists() and not new.exists()
    work.mkdir(parents=True)
    r = dict(python=platform.python_version(), sqlite=sqlite3.sqlite_version, platform=platform.platform(),
             commit=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
             tree_clean=not subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=no"], cwd=ROOT, text=True).strip())
    old_bytes, m6_bytes = OLD.read_bytes(), M6.read_bytes()
    receipt = json.loads(OLD_RECEIPT.read_text())
    r["source_checkpoint"] = dict(file=OLD.name, bytes=len(old_bytes), sha256=sha(old_bytes),
                                  receipt_match=receipt["sha256"] == sha(old_bytes))
    assert r["source_checkpoint"]["receipt_match"]

    # 1. Handoff section 3 commands on the source checkpoint.
    run(["caldris.py", "world-check", "@authoring/m6/synthetic.json"])
    run(["caldris.py", "restore", OLD, work/"fresh"])
    old_verify = json.loads(run([work/"fresh/caldris.py", "--db", work/"fresh/state.sqlite", "verify"]))
    r["source_verify"] = old_verify
    head = {p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in [*(ROOT/"engine").glob("*.py"), ROOT/"caldris.py"]}
    old_engine = {k: v for k, v in engine_files(OLD).items() if k.endswith(".py")}
    r["source_runtime_differs_from_head"] = sorted(k for k in head if old_engine.get(k) != head[k])

    # 2. New inactive checkpoint: M6 archive -> fresh migration -> export -> restore -> bundled verify -> refusal.
    built = review_m61.checkpoint(new)
    nb = new.read_bytes()
    new_receipt = json.loads(new.with_suffix(".receipt.json").read_text())
    r["new_checkpoint"] = dict(file=new.name, bytes=len(nb), sha256=sha(nb), receipt=new_receipt,
                               receipt_match=new_receipt["sha256"] == sha(nb), build_report=built)
    assert r["new_checkpoint"]["receipt_match"]
    new_engine = {k: v for k, v in engine_files(new).items() if k.endswith(".py")}
    r["new_runtime_matches_head"] = new_engine == head
    assert r["new_runtime_matches_head"]

    # 3. Independent restore of the new checkpoint with the current CLI and its own bundled reader.
    run(["caldris.py", "restore", new, work/"new"])
    v = json.loads(run([work/"new/caldris.py", "--db", work/"new/state.sqlite", "verify"]))
    assert v == new_receipt["resume"] and v["mode"] == "staging" and v["revision"] == v["seconds"] == 0
    a, b = (sqlite3.connect(p) for p in (work/"fresh/state.sqlite", work/"new/state.sqlite"))
    same = {t: list(a.execute(f"SELECT * FROM {t} ORDER BY 1,2")) == list(b.execute(f"SELECT * FROM {t} ORDER BY 1,2"))
            for t in ("content", "head")}
    a.close(); b.close()
    r["catalogue_equivalent_to_source_checkpoint"] = same
    assert all(same.values())
    run(["caldris.py", "restore", new, work/"new"], expect=1)  # existing destination refused

    # 4. No activation: gameplay refused through the bundled reader, state unchanged; no activation command.
    req = json.dumps(dict(id="activate-probe", expected_revision=0, actions=[dict(op="advance", seconds=1)]))
    run([work/"new/caldris.py", "--db", work/"new/state.sqlite", "transact", req], expect=1)
    refusal = log[-1]["out"]
    assert "staging is paused" in refusal
    after = json.loads(run([work/"new/caldris.py", "--db", work/"new/state.sqlite", "verify"]))
    help_text = run(["caldris.py", "--help"])
    r["no_activation"] = dict(refusal=refusal[-120:], state_unchanged=after == v,
                              activation_command_present="activat" in help_text)
    assert after == v and "activat" not in help_text

    # 5. Integrity: tampered member, tampered manifest, truncated archive, unknown member. All must be refused
    # and leave no destination directory.
    cases = {
        "state_byte_flip": ("state.sqlite", lambda d: d[:4096] + bytes([d[4096] ^ 1]) + d[4097:]),
        "engine_edit": ("engine/timeline.py", lambda d: d + b"\n# tamper\n"),
        "manifest_revision": ("manifest.json", lambda d: d.replace(b'"revision":0', b'"revision":1')),
        "resume_mismatch": ("resume.json", lambda d: d.replace(b'"seconds":0', b'"seconds":1')),
    }
    integrity = {}
    for name, (member, mutate) in cases.items():
        z = work/f"{name}.zip"
        tampered(new, z, member, mutate)
        run(["caldris.py", "restore", z, work/name], expect=1)
        integrity[name] = dict(refused=True, error=log[-1]["out"][-90:], no_output=not (work/name).exists())
    z = work/"truncated.zip"; z.write_bytes(nb[:len(nb)//2])
    run(["caldris.py", "restore", z, work/"truncated"], expect=1)
    integrity["truncated"] = dict(refused=True, error=log[-1]["out"][-90:], no_output=not (work/"truncated").exists())
    z = work/"extra.zip"
    with ZipFile(new) as src, ZipFile(z, "x") as dst:
        for n in src.namelist(): dst.writestr(n, src.read(n))
        dst.writestr("extra.py", "print('x')")
    run(["caldris.py", "restore", z, work/"extra"], expect=1)
    integrity["unlisted_member"] = dict(refused=True, error=log[-1]["out"][-90:], no_output=not (work/"extra").exists())
    r["integrity"] = integrity
    assert all(x["no_output"] for x in integrity.values())

    # 6. CLI migration from the restored M6 archive: fresh copy, source bytes untouched, verify.
    run(["caldris.py", "restore", M6, work/"m6"])
    src = work/"m6/state.sqlite"; before = src.read_bytes()
    run(["caldris.py", "--db", src, "migrate-m6", work/"m6-copy.sqlite"])
    mv = json.loads(run(["caldris.py", "--db", work/"m6-copy.sqlite", "verify"]))
    run(["caldris.py", "--db", src, "migrate-m6", work/"m6-copy.sqlite"], expect=1)  # destination reuse refused
    r["cli_migration"] = dict(source_unchanged=src.read_bytes() == before, verify=mv)
    assert r["cli_migration"]["source_unchanged"]

    r["checkpoints_unchanged"] = OLD.read_bytes() == old_bytes and M6.read_bytes() == m6_bytes
    assert r["checkpoints_unchanged"]
    r["commands"] = log
    return r


if __name__ == "__main__":
    print(json.dumps(main(*sys.argv[1:3]), indent=2, default=str))
