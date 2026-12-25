"""Assemble the private Beta 0.1 launch package (BETA-LAUNCH.md §2) in a private folder. Never inside the source tree.

    python3.12 -B beta/build_private_package.py <plan.json>

plan.json names "out" (a private folder) and "distribution" (the host candidate zip). The procedures and
host_session.py are taken from inside that distribution, so they always match its runtime. The world comes from
either of two sources:

- Fresh. Give "staging" (a folder with staging-edition-1.zip, its receipt and launch-edition-1.json), "conversion"
  (conversion-report.json) and "source" (the original creative baseline zip, copied byte-identically). Optional:
  "launch" (a reviewed launch request that replaces the staged one; it must equal the staged request except for its
  two distinct review passes), "rulings" (the private DM rulings file, copied byte-identically to dm-rulings/) and
  "rulings_sha256" (its expected digest).
- Rebuilt. Give "from_package" (an earlier private launch package) and "from_package_sha256" (its trusted digest).
  Every world/, source/ and dm-rulings/ member is carried over byte-identically after the earlier package's own
  PACKAGE.json is checked. Only the distribution, the procedures and host_session.py change.

Either way the staged world's runtime must equal the distribution's. Writes Caldris-Beta-0.1-Private-Launch.zip and
its .sha256 beside it, and prints the member digests. Nothing is activated.
"""
import hashlib
import io
import json
from pathlib import Path
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
NAME = "Caldris-Beta-0.1-Private-Launch"
DOCS = ("BETA-LAUNCH.md", "BETA-HOST-SETUP.md", "BETA-QUICKSTART.md", "dm/PROTOCOL.md", "dm/ENCOUNTERS.md")
TOOL = "host_session.py"
STAMP = (1980, 1, 1, 0, 0, 0)
CARRIED = ("world/", "source/", "dm-rulings/")


def private(path):
    path = Path(path).expanduser().resolve()
    if path == ROOT or ROOT in path.parents:
        raise SystemExit("refused: private material must stay outside the source tree")
    return path


def sha(data):
    return hashlib.sha256(data).hexdigest()


def distribution_files(data):
    """The distribution's DISTRIBUTION.json, procedures and host tool, read from inside its zip."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        tops = {n.split("/")[0] for n in z.namelist()}
        if len(tops) != 1:
            raise SystemExit("refused: the distribution must hold one host folder")
        top = next(iter(tops)) + "/"
        try:
            manifest = json.loads(z.read(top + "DISTRIBUTION.json"))
            files = {doc: z.read(top + doc) for doc in DOCS}
            files[TOOL] = z.read(top + "beta/" + TOOL)
        except KeyError as exc:
            raise SystemExit(f"refused: the distribution lacks {exc}")
    for name, body in files.items():
        listed = manifest["files"].get(name if name != TOOL else "beta/" + TOOL)
        if listed != sha(body):
            raise SystemExit("refused: distribution member does not match DISTRIBUTION.json: " + name)
    return manifest, files


def earlier_package(plan):
    data = private(plan["from_package"]).read_bytes()
    if sha(data) != plan.get("from_package_sha256"):
        raise SystemExit("refused: the earlier package does not match its trusted SHA-256")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        prefix = NAME + "/"
        listed = json.loads(z.read(prefix + "PACKAGE.json"))["files"]
        present = {n[len(prefix):] for n in z.namelist() if not n.endswith("/")} - {"PACKAGE.json"}
        if present != set(listed):
            raise SystemExit("refused: the earlier package's inventory does not match its PACKAGE.json")
        members = {}
        for name, digest in listed.items():
            body = z.read(prefix + name)
            if sha(body) != digest:
                raise SystemExit("refused: earlier package member digest mismatch: " + name)
            if name.startswith(CARRIED):
                members[name] = body
    for need in ("world/staging-edition-1.zip", "world/staging-edition-1.receipt.json", "world/launch-edition-1.json"):
        if need not in members:
            raise SystemExit("refused: the earlier package lacks " + need)
    return members


def fresh_world(plan):
    staging = private(plan["staging"])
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
        "world/staging-edition-1.zip": (staging / "staging-edition-1.zip").read_bytes(),
        "world/staging-edition-1.receipt.json": (staging / "staging-edition-1.receipt.json").read_bytes(),
        "world/launch-edition-1.json": launch,
        "world/conversion-report.json": private(plan["conversion"]).read_bytes(),
        "source/" + Path(plan["source"]).name: private(plan["source"]).read_bytes(),
    }
    if "rulings" in plan:
        rulings = private(plan["rulings"]).read_bytes()
        json.loads(rulings)
        if plan.get("rulings_sha256") not in (None, sha(rulings)):
            raise SystemExit("refused: DM rulings digest mismatch")
        members["dm-rulings/" + Path(plan["rulings"]).name] = rulings
    return members


def build(plan_path):
    plan = json.loads(Path(plan_path).read_text())
    out = private(plan["out"])
    out.mkdir(parents=True, exist_ok=True)
    if "from_package" in plan and any(k in plan for k in ("staging", "conversion", "source", "launch", "rulings")):
        raise SystemExit("refused: give either an earlier package or fresh world inputs, not both")
    world = earlier_package(plan) if "from_package" in plan else fresh_world(plan)
    receipt = json.loads(world["world/staging-edition-1.receipt.json"])
    if sha(world["world/staging-edition-1.zip"]) != receipt["sha256"]:
        raise SystemExit("refused: staged archive does not match its receipt")
    dist_bytes = Path(plan["distribution"]).read_bytes()
    dist_manifest, dist_files = distribution_files(dist_bytes)
    if (receipt.get("runtime") or {}).get("sha256") != dist_manifest["runtime_fingerprint"]:
        raise SystemExit("refused: the staged world was made by a different runtime than this distribution")
    members = {Path(plan["distribution"]).name: dist_bytes, **world, **dist_files}
    manifest = dict(format="caldris.beta.private-launch.1", active=False,
                    files={k: sha(v) for k, v in sorted(members.items())})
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
