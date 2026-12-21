"""Build the single standalone Phase 1 integration verification kit (disposable synthetic saves only).

    python3 build_integration_kit.py build  --engine <clean checkout> --pin <commit> --prior1 <271e3b7 checkout> \
                                            --prior2 <7e24772 checkout> --out <new dir>
    python3 build_integration_kit.py verify --archive <zip> --digest <sha256> --out <new dir>

The kit holds the exact runtime tree, synthetic seeds built with the engine's own native flows, the M8.2 holds and
M8.3 ward migration inputs, the exact prior readers, receipts with SHA-256, and verify_kit.py, which runs every
native command with an explicit --db. No private campaign material is used or contained."""
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

ARTIFACT = "Caldris-M8-Integration-Phase1-Kit-Corrected-5.zip"
HERE = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def require(ok, message):
    if not ok:
        raise AssertionError(message)


def seeds(runtime, folder):
    """Each seed comes from the same native fixtures the integration tests use, then portable.export."""
    code = r'''
import json, sys
from pathlib import Path
runtime, out = Path(sys.argv[1]), Path(sys.argv[2])
sys.path[:0] = [str(runtime), str(runtime / "tests")]
import test_integration as t
from engine import portable, c_placeholder
'''
    code = code.replace(", c_placeholder", "")
    code += r'''
def export(case, name):
    case.setUp()
    return case

jobs = []
case = t.Facilities("test_facility_administration_is_dm_only_before_replay_and_exactly_retryable")
case.setUp(); case.stock_edge("pc"); jobs.append(("workshop", case))
case = t.AreaDoses("test_area_dose_routes_dm_only_before_replay_prevalidates_and_retries_exactly")
case.setUp(); case.make("npc"); case.make("third"); case.give("pc", "consumable.fire_burst", "burst"); jobs.append(("dose", case))
case = t.RitualMana("test_reservation_is_not_a_debit_is_not_spendable_and_completion_pays_once_from_both_compartments")
case.setUp(); case.druid(); case.make("ally"); case.store("druid", 1); jobs.append(("caster", case))
case = t.Reactions("test_clear_thought_is_one_charged_reaction_before_the_fear_roll")
case.setUp(); case.make("pc"); case.spawn("wt", "creature.wight"); case.spawn("wt2", "creature.wight")
case.op(dict(op="encounter", actor="pc", active=True))
case.wear("pc", "item.work_tunic", "tunic", "torso", "enchant.clear_thought"); case.battle("wt", "wt2", "pc"); jobs.append(("reaction", case))
receipts = {}
for name, case in jobs:
    receipts[name] = portable.export(case.db, out / f"seed-{name}.zip")
print(json.dumps(receipts))
'''
    done = subprocess.run([sys.executable, "-B", "-c", code, str(runtime), str(folder)], cwd=runtime / "tests",
                          capture_output=True, text=True, env={"PATH": "/usr/bin:/bin:/usr/local/bin", "PYTHONPATH": f"{runtime}:{runtime / 'tests'}"})
    require(done.returncode == 0, done.stderr[-2000:])
    return json.loads(done.stdout.strip().splitlines()[-1])


def tree(root, dest, zipf, prefix):
    names = subprocess.check_output(["git", "-C", root, "ls-files", "-z"]).decode().split("\0")
    for name in filter(None, names):
        if name.startswith("spec/"):   # planning directives are not runtime and may mention campaign background
            continue
        if name.startswith("review/m8/parallel/integration-evidence") and name.endswith(".zip"):
            continue   # published kits are evidence, not runtime; nesting them doubled each kit's size
        zipf.write(Path(root) / name, f"{prefix}/{name}")


def build(a):
    runtime = a.engine.resolve()
    require(subprocess.check_output(["git", "-C", runtime, "rev-parse", "HEAD"], text=True).strip() == a.pin, "wrong checkout")
    require(not subprocess.check_output(["git", "-C", runtime, "status", "--porcelain"], text=True), "checkout must be clean")
    a.out.mkdir(parents=True)
    with TemporaryDirectory() as folder:
        temp = Path(folder)
        receipts = seeds(runtime, temp)
        manifest = {}
        archive = a.out / ARTIFACT
        with ZipFile(archive, "x", ZIP_DEFLATED) as kit:
            tree(runtime, "", kit, "runtime")
            for prior, label in ((a.prior1, "prior-reader-271e3b7"), (a.prior2, "prior-reader-7e24772")):
                names = subprocess.check_output(["git", "-C", prior.resolve(), "ls-files", "-z", "caldris.py", "engine"]).decode().split("\0")
                for name in filter(None, names):
                    kit.write(prior.resolve() / name, f"{label}/{name}")
            for name in sorted(receipts):
                kit.write(temp / f"seed-{name}.zip", f"seeds/seed-{name}.zip")
                kit.write(temp / f"seed-{name}.receipt.json", f"seeds/seed-{name}.receipt.json")
            for name in ("m82-holds.zip", "m82-holds.receipt.json", "m83-ward.zip", "m83-ward.receipt.json"):
                kit.write(runtime / "tests/fixtures" / name, f"migration-inputs/{name}")
            kit.write(HERE / "verify_kit.py", "verify_kit.py")
            kit.write(HERE / "KIT-START-HERE.md", "START-HERE.md")
            kit.writestr("SOURCE.json", json.dumps(dict(runtime_commit=a.pin, seeds={k: v["sha256"] for k, v in receipts.items()},
                                                        runtime_fingerprint=receipts["workshop"]["runtime"]), indent=1, sort_keys=True))
        digest = sha(archive)
        (a.out / (ARTIFACT + ".sha256")).write_text(f"{digest}  {ARTIFACT}\n")
        print(json.dumps(dict(archive=ARTIFACT, sha256=digest)))


def verify(a):
    require(sha(a.archive) == a.digest, "wrong kit digest")
    a.out.mkdir(parents=True)
    with ZipFile(a.archive) as kit:
        require(kit.testzip() is None, "invalid ZIP")
        kit.extractall(a.out / "kit")
    done = subprocess.run([sys.executable, "-B", "verify_kit.py"], cwd=a.out / "kit", capture_output=True, text=True)
    sys.stdout.write(done.stdout)
    sys.stderr.write(done.stderr)
    raise SystemExit(done.returncode)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("build", "verify"))
    p.add_argument("--engine", type=Path)
    p.add_argument("--pin")
    p.add_argument("--prior1", type=Path)
    p.add_argument("--prior2", type=Path)
    p.add_argument("--archive", type=Path)
    p.add_argument("--digest")
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    (build if a.mode == "build" else verify)(a)


if __name__ == "__main__":
    main()
