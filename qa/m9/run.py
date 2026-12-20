"""One independent QA process per engine. No database writes outside disposable directories."""
import argparse
import collections
import hashlib
import importlib
import json
import math
from pathlib import Path
import platform
import random
import sqlite3
import statistics
import subprocess
import sys
import tempfile
import time
import traceback

BASE = "ee255f4f1225bdea94d02277a9d158aa5d25fe72"
ZIP = "bcbf31f5dd083c1a869d9b29cc370b8f0412d998fe856646c4461443e2b78e45"
FP = "b4d110c641e60d47e6c8fb8d592d667a05ecb2b9c7b42f81e4f81ca4823d55be"
CASES = ("baseline", "campaign", "area", "spatial", "properties", "weapon", "sight", "restraint", "catalogue", "host_fixture", "creature_audit", "families", "acceptance", "balance", "actions", "performance", "transfer")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encode(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(x):
    return sha(encode(x).encode())


def stats(samples):
    data = sorted(samples)
    n = len(data)
    return dict(n=n, median=statistics.median(data) if n else None,
                p95=data[math.ceil(.95*n)-1] if n >= 20 else None)


def check(ok, reason):
    if not ok:
        raise AssertionError(reason)


class Blocked(Exception):
    pass


def git(path, *args):
    return subprocess.check_output(["git", "-C", str(path), *args], text=True).strip()


class Lab:
    def __init__(self, args, temp, case, iteration):
        self.args, self.src, self.tmp = args, args.engine, temp
        self.case, self.iteration = case, iteration
        self.out = args.out / f"{case}-{iteration}"
        self.out.mkdir()
        self.seed = args.seed + iteration
        self.rng = random.Random(self.seed)
        self.log = self.out / "events.jsonl"
        self.counts = collections.Counter()
        self.fixture = None

    def emit(self, name, expected, status="pass", **details):
        self.counts[status] += 1
        row = dict(case=self.case, seed=self.seed, fixture=self.fixture, name=name,
                   expected=expected, status=status, **details)
        with self.log.open("a") as f:
            print(encode(row), file=f)

    def save(self, name, data):
        with (self.out / name).open("x") as f:
            json.dump(data, f, sort_keys=True, indent=2, allow_nan=False)
            print(file=f)

    def checkpoint(self):
        from engine import portable, kernel
        path = getattr(self.args,"checkpoint",None) or self.src / "checkpoint/Caldris-6.0-master-M7.2-staging.zip"
        check(sha(path.read_bytes()) == ZIP, "wrong outer digest")
        slot = self.tmp / "staging"
        report = portable.verified_restore(path, slot, ZIP)
        check(report["runtime"] == dict(version=1, sha256=FP, members=40) and report["schema"] == 8,
              "wrong M7.2 fingerprint or schema")
        self.fixture = report["resume"]["save_uid"]
        self.emit("trusted restore", "pinned staging checkpoint", **report)
        return kernel.connect(slot/"state.sqlite")


def baseline(lab):
    from engine import kernel, portable
    db = lab.checkpoint()
    try:
        state = kernel.state(db)
        counts = {t: db.execute(f'SELECT count(*) FROM "{t}"').fetchone()[0] for t in
                  "actor creator_draft scheduled edition canon arc transaction_log occurrence pending journey persona".split()}
        check(not any(counts.values()) and state["mode"] == "staging" and
              state["revision"] == state["seconds"] == 0, "staging is not empty")
        counts.update({t: db.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in ("head","content")})
        check((counts["head"],counts["content"]) == (1420,1426), "catalogue drift")
        lab.emit("inventory","empty staging, 1420 identities / 1426 revisions", counts=counts)
        restored = json.loads(subprocess.check_output([sys.executable,"-B","caldris.py","verify"],cwd=lab.tmp/"staging"))
        check(restored == state, "bundled reader disagreement")
        receipt = portable.export(db, lab.tmp / "probe.zip")
        lab.emit("re-export","preserve checkpoint state",receipt=receipt)
        check(receipt["resume"] == restored, "re-export state")
        if lab.args.commit == BASE:
            check(receipt["runtime"]["sha256"] == FP, "baseline source fingerprint differs")
        for test in sorted((lab.src/"tests").glob("test_*.py")):
            lab.emit(test.name, "inventory only", "inventory", tests=test.read_text().count("def test_"))
    finally:
        db.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--engine", type=Path, required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--checkpoint", type=Path, help="optional external copy of the trusted M7.2 staging ZIP")
    parser.add_argument("--seed", type=int, default=907)
    parser.add_argument("--repetitions", type=int, default=1)
    parser.add_argument("--size", type=int, default=20)
    parser.add_argument("--mode", choices=("smoke","mixed","stress"), default="smoke")
    parser.add_argument("--scenarios", nargs="+", choices=CASES, default=CASES)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.engine = args.engine.resolve()
    if sys.flags.optimize or min(args.repetitions,args.size)<1 or len(set(args.scenarios)) != len(args.scenarios):
        parser.error("enable asserts, use positive counts and unique scenarios")
    check(git(args.engine,"rev-parse","HEAD") == args.commit, "commit mismatch, use full SHA")
    check(not git(args.engine,"status","--porcelain"), "engine checkout must be clean")
    args.out.mkdir(parents=True, exist_ok=False)
    sys.path[:0] = [str(args.engine), str(args.engine/"tests")]
    from engine import kernel, portable
    check(kernel.ROOT.resolve() == args.engine, "engine import isolation")
    pins = {str(p.relative_to(args.engine)):sha(p.read_bytes()) for p in
            sorted((args.engine/"catalogues").glob("**/*")) if p.is_file()}
    result = dict(engine=args.commit, build=portable.BUILD, python=platform.python_version(),
                  platform=platform.platform(), sqlite=sqlite3.sqlite_version, seed=args.seed, mode=args.mode,
                  size=args.size, scenarios=args.scenarios, repetitions=args.repetitions,
                  pins=pins, qa={p.name:sha(p.read_bytes()) for p in Path(__file__).parent.glob("*.py")}, runs=[])
    with tempfile.TemporaryDirectory() as work:
        sample = Path(work)/"runtime"
        kernel.init(sample)
        db = kernel.connect(sample)
        try:
            result["runtime"] = portable.export(db,Path(work)/"runtime.zip")["runtime"]
        finally:
            db.close()
    for name in args.scenarios:
        for rep in range(args.repetitions):
            with tempfile.TemporaryDirectory() as work:
                lab = Lab(args, Path(work), name, rep)
                start = time.perf_counter()
                try:
                    if name == "baseline":
                        baseline(lab)
                    else:
                        if not Path(__file__).with_name(name+".py").exists():
                            raise Blocked("scenario not installed")
                        importlib.import_module(name).run(lab)
                    check(lab.counts, "no assertions recorded")
                except Blocked as exc:
                    lab.emit(name, "available capability", "blocked", reason=str(exc))
                except Exception:
                    lab.emit(name, "successful execution", "failure", error=traceback.format_exc().replace(str(work),"<temp>"))
                    print(traceback.format_exc(),file=sys.stderr)
                result["runs"].append(dict(case=name,repeat=rep,counts=lab.counts,
                                          elapsed_s=round(time.perf_counter()-start,4)))
                print(result["runs"][-1], flush=True)
    result["artifacts"] = {str(p.relative_to(args.out)):sha(p.read_bytes()) for p in args.out.glob("*/*") if p.is_file()}
    (args.out/"summary.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    return int(any(r["counts"]["failure"] for r in result["runs"]))


if __name__ == "__main__":
    sys.modules["run"] = sys.modules[__name__]
    sys.exit(main())
