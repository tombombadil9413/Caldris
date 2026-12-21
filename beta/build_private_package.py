"""Assemble the private Beta 0.1 launch package (BETA-LAUNCH.md §2) in a private folder. Never inside the source tree.

    python3.12 -B beta/build_private_package.py <plan.json>

plan.json names: "out" (private folder), "distribution" (host candidate zip), "staging" (folder with
staging-edition-1.zip, its receipt and launch-edition-1.json), "conversion" (conversion-report.json) and "source"
(the original creative baseline zip, copied byte-identically). Optional: "launch" (a reviewed launch request that
replaces the staged one; it must equal the staged request except for its two distinct review passes), "rulings" (the
private DM rulings file, copied byte-identically to dm-rulings/) and "rulings_sha256" (its expected digest). Writes Caldris-Beta-0.1-Private-Launch.zip and its
.sha256 beside it, and prints the member digests. Nothing is activated.
"""
import hashlib
import json
from pathlib import Path
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
NAME = "Caldris-Beta-0.1-Private-Launch"
DOCS = ("BETA-LAUNCH.md", "BETA-HOST-SETUP.md", "BETA-QUICKSTART.md", "dm/PROTOCOL.md")
STAMP = (1980, 1, 1, 0, 0, 0)


def private(path):
    path = Path(path).expanduser().resolve()
    if path == ROOT or ROOT in path.parents:
        raise SystemExit("refused: private material must stay outside the source tree")
    return path


def build(plan_path):
    plan = json.loads(Path(plan_path).read_text())
    out = private(plan["out"])
    out.mkdir(parents=True, exist_ok=True)
    staging = private(plan["staging"])
    receipt = json.loads((staging / "staging-edition-1.receipt.json").read_text())
    archive = (staging / "staging-edition-1.zip").read_bytes()
    if hashlib.sha256(archive).hexdigest() != receipt["sha256"]:
        raise SystemExit("refused: staged archive does not match its receipt")
    staged_launch = (staging / "launch-edition-1.json").read_bytes()
    launch = staged_launch
    if "launch" in plan:
        launch = private(plan["launch"]).read_bytes()
        a, b = json.loads(staged_launch), json.loads(launch)
        review = b.get("review") or {}
        if {k: v for k, v in a.items() if k != "review"} != {k: v for k, v in b.items() if k != "review"}:
            raise SystemExit("refused: the reviewed launch request differs from the staged one beyond its review")
        if set(review) != {"authorship", "critical"} or review["authorship"]["notes"] == review["critical"]["notes"]:
            raise SystemExit("refused: the reviewed launch request needs two distinct review passes")
    members = {
        Path(plan["distribution"]).name: Path(plan["distribution"]).read_bytes(),
        "world/staging-edition-1.zip": archive,
        "world/staging-edition-1.receipt.json": (staging / "staging-edition-1.receipt.json").read_bytes(),
        "world/launch-edition-1.json": launch,
        "world/conversion-report.json": private(plan["conversion"]).read_bytes(),
        "source/" + Path(plan["source"]).name: private(plan["source"]).read_bytes(),
    }
    if "rulings" in plan:
        rulings = private(plan["rulings"]).read_bytes()
        json.loads(rulings)
        if plan.get("rulings_sha256") not in (None, hashlib.sha256(rulings).hexdigest()):
            raise SystemExit("refused: DM rulings digest mismatch")
        members["dm-rulings/" + Path(plan["rulings"]).name] = rulings
    for doc in DOCS:
        members[doc] = (ROOT / doc).read_bytes()
    manifest = dict(format="caldris.beta.private-launch.1", active=False,
                    files={k: hashlib.sha256(v).hexdigest() for k, v in sorted(members.items())})
    members["PACKAGE.json"] = (json.dumps(manifest, indent=1, sort_keys=True) + "\n").encode()
    target = out / (NAME + ".zip")
    if target.exists():
        raise SystemExit("refused: package already exists; use a fresh folder")
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        for name in sorted(members):
            info = zipfile.ZipInfo(f"{NAME}/{name}", STAMP)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, members[name])
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    (out / (NAME + ".zip.sha256")).write_text(f"{digest}  {NAME}.zip\n")
    return dict(package=str(target), sha256=digest, members=len(members), files=manifest["files"])


if __name__ == "__main__":
    print(json.dumps(build(sys.argv[1]), indent=1))
