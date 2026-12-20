"""Build, publish and verify the A0.1 release: package into release/, bootstrap the ZIP by its digest into a fresh
folder, and run the entry checks (trial.py) from those extracted bytes on each available interpreter. Writes the
package report, the receipt and one trial report per interpreter into evidence/a0.1/."""
import json
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import package

INTERPRETERS = ("python3.12", "python3.13")


def main():
    release, evidence = HERE / "release", HERE / "evidence/a0.1"
    for d in (release, evidence):
        if d.exists():
            raise SystemExit(f"{d} exists: a published release is immutable; remove it deliberately to rebuild")
    report = package.package(release)
    evidence.mkdir(parents=True)
    (evidence / "package.json").write_text(json.dumps(report, indent=2) + "\n")
    archive = release / report["archive"]
    for exe in INTERPRETERS:
        if not shutil.which(exe):
            (evidence / f"trial-{exe}.json").write_text(json.dumps(dict(skipped="interpreter unavailable")) + "\n")
            continue
        with TemporaryDirectory() as tmp:
            kit = Path(tmp) / "kit"
            package.bootstrap(archive, report["sha256"], kit)   # digest first, then extract, then member digests
            p = subprocess.run([exe, "-B", "-W", "default", str(HERE / "trial.py"), str(kit)], capture_output=True, text=True)
            if p.returncode:
                raise SystemExit(f"{exe} trial failed:\n{p.stderr[-3000:]}")
            out = json.loads(p.stdout)
            out["warnings"] = [line for line in p.stderr.splitlines() if "Warning" in line]
            (evidence / f"trial-{exe}.json").write_text(json.dumps(out, indent=2) + "\n")
    return report


if __name__ == "__main__":
    print(json.dumps(main(), indent=2))
