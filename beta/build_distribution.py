"""Build the Beta 0.1 private host distribution from one exact commit (reproducible: same commit, same bytes).

    python3.12 -B beta/build_distribution.py <commit> <out-dir> [--name NAME]

The archive holds the installed host, not only the portable save runtime:
  * engine/, caldris.py, catalogues/, authoring/ and dm/ (the native runtime and authoring contracts);
  * beta/ (Report Bug inbox, host check, staging workflow, this builder and the distribution verifier);
  * the five pinned catalogue source archives the staging workflow imports;
  * tests/ with the historical checkpoints and evidence they read, BETA-QUICKSTART.md, BETA-HOST-SETUP.md, BETA-WORLD-STAGING.md and the docs;
  * DISTRIBUTION.json: commit, tree, build, runtime fingerprint and the SHA-256 of every member.
It leaves out spec/ and the published QA kit folders. No private material is
in the repository, so none can be packaged; a private world is staged separately with BETA-WORLD-STAGING.md.
"""
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import subprocess
import sys
import tarfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
NAME = "Caldris-Beta-0.1-Host-Candidate-1"
KEEP_ARCHIVES = {"dm/Caldris-v0.2.zip", "review/Caldris-Equipment-Materials-v0.1.zip", "review/Caldris-Perks-v0.1.zip",
                 "review/Caldris-Enchantments-v0.1.zip", "review/Caldris-Final-Catalogue-Additions-v0.1.zip"}
STAMP = (1980, 1, 1, 0, 0, 0)


def included(name):
    """Everything tracked except spec/ (creative-process specifications), earlier host candidates and the published QA kit folders, whose
    archives are verified separately. Historical checkpoints and evidence stay: the regression suite reads them."""
    path = PurePosixPath(name)
    if path.parts[0] == "spec" or name.endswith(".pyc") or "__pycache__" in path.parts:
        return False
    if path.parts[:2] == ("review", "beta") and len(path.parts) > 2 and path.parts[2].startswith(("distribution-", "launch-")):
        return False   # earlier published host candidates are delivered separately, never nested in a later one
    if path.parts[:3] == ("review", "beta", "pending"):
        return False   # stored host reports from play sessions are development notes, not part of a host
    return not any(part.startswith("integration-evidence") for part in path.parts)


def members(commit):
    raw = subprocess.run(["git", "-C", str(ROOT), "archive", "--format=tar", commit], check=True, capture_output=True).stdout
    out = {}
    with tarfile.open(fileobj=io.BytesIO(raw)) as tar:
        for info in tar.getmembers():
            if info.isfile() and included(info.name):
                out[info.name] = tar.extractfile(info).read()
    return out


def fingerprint(files):
    """The runtime fingerprint the bug reports record: engine code and SQL, caldris.py and shipped rule data."""
    sys.path.insert(0, str(ROOT))
    from engine import portable
    from beta.bugreport import RUNTIME_FILES
    digests = {k: hashlib.sha256(v).hexdigest() for k, v in files.items()
               if (k.startswith("engine/") and k.count("/") == 1 and k.endswith((".py", ".sql"))) or k in RUNTIME_FILES}
    return portable.fingerprint(digests)["sha256"]


def build(commit, out, name=NAME):
    commit = subprocess.run(["git", "-C", str(ROOT), "rev-parse", commit + "^{commit}"], check=True,
                            capture_output=True, text=True).stdout.strip()
    tree = subprocess.run(["git", "-C", str(ROOT), "rev-parse", commit + "^{tree}"], check=True,
                          capture_output=True, text=True).stdout.strip()
    files = members(commit)
    for needed in ("caldris.py", "beta/bugreport.py", "beta/stage_world.py", "beta/verify_distribution.py",
                   "beta/convert_baseline.py", "beta/build_private_package.py", "beta/host_session.py", "dm/PROTOCOL.md", "dm/ENCOUNTERS.md", "BETA-LAUNCH.md",
                   "BETA-QUICKSTART.md", "BETA-HOST-SETUP.md", "BETA-WORLD-STAGING.md", *KEEP_ARCHIVES):
        if needed not in files:
            raise SystemExit(f"commit {commit[:12]} lacks {needed}")
    build_id = next(line.split('"')[1] for line in files["engine/portable.py"].decode().splitlines() if line.startswith("BUILD="))
    manifest = dict(distribution=name, commit=commit, tree=tree, build=build_id, schema=11,
                    runtime_fingerprint=fingerprint(files), files={k: hashlib.sha256(v).hexdigest() for k, v in sorted(files.items())})
    files["DISTRIBUTION.json"] = (json.dumps(manifest, indent=1, sort_keys=True) + "\n").encode()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    archive = out / (name + ".zip")
    if archive.exists():
        raise SystemExit(f"{archive} already exists")
    with zipfile.ZipFile(archive, "x", zipfile.ZIP_DEFLATED) as z:
        for key in sorted(files):
            info = zipfile.ZipInfo(f"{name}/{key}", STAMP)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, files[key])
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    (out / (archive.name + ".sha256")).write_text(f"{digest}  {archive.name}\n")
    return dict(archive=str(archive), sha256=digest, commit=commit, tree=tree, build=build_id,
                runtime_fingerprint=manifest["runtime_fingerprint"], members=len(files))


if __name__ == "__main__":
    args = sys.argv[1:]
    name = NAME
    if "--name" in args:
        i = args.index("--name")
        name = args[i + 1]
        del args[i:i + 2]
    print(json.dumps(build(args[0], args[1], name), indent=1))
