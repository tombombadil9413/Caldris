"""M7 gate controls: new inactive checkpoint, verified transfer, legacy readers, tamper and no-activation.

    python -B review/m7/controls.py WORKDIR NEW_CHECKPOINT.zip

Paths must not exist. Existing checkpoints are read only and compared byte for byte afterwards.
"""
from pathlib import Path
from zipfile import ZipFile
import hashlib, json, platform, sqlite3, subprocess, sys, time

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
import review_m61  # noqa: E402
from engine import portable  # noqa: E402
from engine.kernel import encode  # noqa: E402

CK = ROOT/"checkpoint"
LEGACY = ["Caldris-6.0-master-M4-staging", "Caldris-6.0-master-M4.1-staging", "Caldris-6.0-master-M5-staging",
          "Caldris-6.0-master-M6-staging", "Caldris-6.0-master-M6.1-staging", "Caldris-6.0-master-M6.1-staging-643a632"]
sha = lambda b: hashlib.sha256(b).hexdigest()
log = []


def run(args, cwd=ROOT, expect=0):
    t = time.perf_counter()
    p = subprocess.run([sys.executable, "-B", *map(str, args)], cwd=cwd, capture_output=True, text=True)
    entry = dict(args=["python", "-B", *map(str, args)], exit=p.returncode, ms=round(1000*(time.perf_counter()-t), 1),
                 out=(p.stdout or p.stderr).strip()[-300:])
    log.append(entry)
    assert (p.returncode == 0) == (expect == 0), entry
    return p.stdout


def main(work, new):
    work, new = Path(work), Path(new)
    assert not work.exists() and not new.exists()
    work.mkdir(parents=True)
    before = {p.name: p.read_bytes() for p in CK.iterdir()}
    r = dict(python=platform.python_version(), sqlite=sqlite3.sqlite_version, platform=platform.platform(),
             commit=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
             tree_clean=not subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=no"], cwd=ROOT, text=True).strip())

    built = review_m61.checkpoint(new)  # M6 archive -> fresh migration -> M7 export -> restore -> bundled verify -> refusal
    receipt_path = new.with_suffix(".receipt.json")
    receipt = json.loads(receipt_path.read_text())
    data = new.read_bytes()
    with ZipFile(new) as z:
        manifest = json.loads(z.read("manifest.json"))
        members = {n: z.read(n) for n in z.namelist()}
    head = {n: (ROOT/n).read_bytes() for n in members if n not in ("state.sqlite", "resume.json", "manifest.json")}
    r["checkpoint"] = dict(file=new.name, bytes=len(data), sha256=sha(data), receipt=receipt, build=manifest["build"],
                           schema=manifest["schema"], runtime=manifest["runtime"],
                           runtime_matches_head=all(members[n] == b for n, b in head.items()),
                           fingerprint_recomputed=portable.fingerprint({n: sha(b) for n, b in members.items() if n != "manifest.json"}) == manifest["runtime"],
                           migration_review=built["migration"]["migration_review"], counts=built["counts"],
                           gameplay_refused=built["gameplay_refused"], migration_ms=round(built["migration_ms"], 1),
                           export_ms=round(built["verified_export_ms"], 1), restore_ms=round(built["restore_ms"], 1))
    assert receipt["sha256"] == sha(data) and r["checkpoint"]["runtime_matches_head"] and r["checkpoint"]["fingerprint_recomputed"]

    # Verified transfer with the receipt and with a bare digest, then the bundled reader.
    out = json.loads(run(["caldris.py", "verify-restore", new, work/"slot", "@"+str(receipt_path)]))
    assert out["verified"] == "trusted-digest" and not out["legacy"] and out["runtime"] == manifest["runtime"]
    run(["caldris.py", "verify-restore", new, work/"slot2", receipt["sha256"]])
    v = json.loads(run([work/"slot/caldris.py", "--db", work/"slot/state.sqlite", "verify"]))
    look = json.loads(run([work/"slot/caldris.py", "--db", work/"slot/state.sqlite", "look", "{}"]))
    assert v == receipt["resume"] == look["session"] and v["mode"] == "staging"
    r["verified_transfer"] = dict(resume=v, look_next=look["next"])

    # No activation through the adapter or the legacy command, state unchanged.
    turn = dict(id="activate", guard=look["context"]["guard"], actions=[dict(op="advance", seconds=1)])
    refused = json.loads(run([work/"slot/caldris.py", "--db", work/"slot/state.sqlite", "turn", encode(turn)], expect=1))
    run([work/"slot/caldris.py", "--db", work/"slot/state.sqlite", "transact",
         encode(dict(id="activate", expected_revision=0, actions=[dict(op="advance", seconds=1)]))], expect=1)
    after = json.loads(run([work/"slot/caldris.py", "--db", work/"slot/state.sqlite", "verify"]))
    help_text = run(["caldris.py", "--help"])
    r["no_activation"] = dict(turn_error=refused["error"], state_unchanged=after == v, activation_command="activat" in help_text)
    assert "staging is paused" in refused["error"] and after == v and "activat" not in help_text

    # Refusals: wrong digest, wrong receipt, redigested member, truncated, existing destination.
    def bad(name, archive, trusted):
        run(["caldris.py", "verify-restore", archive, work/name, trusted], expect=1)
        return dict(error=log[-1]["out"][-80:], no_output=not (work/name).exists())
    alt = work/"redigested.zip"
    with ZipFile(new) as a, ZipFile(alt, "x") as b:
        m = json.loads(a.read("manifest.json"))
        code = a.read("engine/timeline.py") + b"\n# altered\n"
        m["digests"]["engine/timeline.py"] = sha(code)
        m["runtime"] = portable.fingerprint(m["digests"])
        for n in a.namelist():
            if n not in ("manifest.json", "engine/timeline.py"):
                b.writestr(n, a.read(n))
        b.writestr("engine/timeline.py", code)
        b.writestr("manifest.json", encode(m))
    wrong = work/"wrong.receipt.json"
    wrong.write_text(encode(dict(receipt, resume=dict(receipt["resume"], seconds=1))))
    (work/"half.zip").write_bytes(data[:len(data)//2])
    r["refusals"] = dict(redigested_with_original_digest=bad("r1", alt, receipt["sha256"]),
                         redigested_with_original_receipt=bad("r2", alt, "@"+str(receipt_path)),
                         wrong_receipt_metadata=bad("r3", new, "@"+str(wrong)),
                         wrong_digest=bad("r4", new, "0"*64), truncated=bad("r5", work/"half.zip", receipt["sha256"]))
    run(["caldris.py", "verify-restore", new, work/"slot", receipt["sha256"]], expect=1)
    r["refusals"]["existing_destination"] = dict(error=log[-1]["out"][-80:])
    assert all(x.get("no_output", True) for x in r["refusals"].values())

    # Legacy archives verify against their own receipts and migrate without review work.
    legacy = {}
    for name in LEGACY:
        rp = CK/(name+".receipt.json")
        res = json.loads(run(["caldris.py", "verify-restore", CK/(name+".zip"), work/("L-"+name), "@"+str(rp)]))
        assert res["legacy"] and res["runtime"] is None
        legacy[name] = dict(build=res["build"], schema=res["schema"])
        if res["schema"] == 8:
            mig = json.loads(run(["caldris.py", "--db", work/("L-"+name)/"state.sqlite", "migrate-m61", work/(name+"-m7.sqlite")]))
            legacy[name]["migrate_m61_reviews"] = mig["migration_review"]
        if res["schema"] == 7:
            mig = json.loads(run(["caldris.py", "--db", work/("L-"+name)/"state.sqlite", "migrate-m6", work/(name+"-m7.sqlite")]))
            legacy[name]["migrate_m6_reviews"] = mig["migration_review"]
    r["legacy_verified_restore"] = legacy
    # The superseded M7.0 checkpoint is fingerprinted, not legacy, and remains readable.
    m70 = json.loads(run(["caldris.py", "verify-restore", CK/"Caldris-6.0-master-M7-staging.zip", work/"M70",
                          "@"+str(CK/"Caldris-6.0-master-M7-staging.receipt.json")]))
    assert not m70["legacy"] and m70["build"] == portable.M70_BUILD and m70["runtime"]
    r["m70_verified_restore"] = dict(build=m70["build"], runtime=m70["runtime"])
    # The superseded M7.1 checkpoint is likewise fingerprinted and readable.
    m71 = json.loads(run(["caldris.py", "verify-restore", CK/"Caldris-6.0-master-M7.1-staging.zip", work/"M71",
                          "@"+str(CK/"Caldris-6.0-master-M7.1-staging.receipt.json")]))
    assert not m71["legacy"] and m71["build"] == portable.M71_BUILD and m71["runtime"]
    r["m71_verified_restore"] = dict(build=m71["build"], runtime=m71["runtime"])

    r["existing_checkpoints_unchanged"] = all((CK/n).read_bytes() == b for n, b in before.items())
    assert r["existing_checkpoints_unchanged"]
    r["commands"] = log
    return r


if __name__ == "__main__":
    print(json.dumps(main(*sys.argv[1:3]), indent=2, default=str))
