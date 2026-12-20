"""Build and verify the downloadable Proving Grounds playtest bundle.

    python3 proving-grounds/make_bundle.py DIST_DIR

Writes DIST_DIR/ProvingGrounds-<ver>-bundle.zip, SHA256SUMS, INIT-PROMPT.md and VERIFICATION.json.
The bundle is then extracted into a clean directory and played end to end before the build is accepted.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))
import build_campaign  # noqa: E402
from engine import portable  # noqa: E402

VERSION = build_campaign.VERSION
BASELINE = "5daa561"  # last commit containing the unmodified M4.1 engine
ENGINE_DOCS = ("README.md", "DECISIONS.md", "M2-REVIEW.md", "M3-REVIEW.md", "M4-REVIEW.md", "CATALOGUE-INTEGRATION.md")
GUIDE = {"INIT-PROMPT.md": "INIT-PROMPT.md", "UNSUPPORTED.md": "UNSUPPORTED.md", "docs/PLAYTEST-PLAN.md": "PLAYTEST-PLAN.md"}
START_HERE = """# Caldris 6.0 · Proving Grounds playtest bundle

1. Open a new ChatGPT thread with Code Interpreter / data analysis. Paste the contents of `INIT-PROMPT.md`.
2. Attach this ZIP. ChatGPT unzips it, runs `python3 pg.py start`, and begins.
3. Play. Ask for `save` when you stop. To continue later in a new thread: paste `INIT-PROMPT.md` again and attach this ZIP,
   the `saves/PG-r*.zip` you downloaded and its `.diagnostics.jsonl`.

Local use: `unzip` anywhere, then `python3 pg.py help`. State is disposable; delete `play/` to reset.
Limits of the slice: `UNSUPPORTED.md`. Measurement plan: `PLAYTEST-PLAN.md`.
Build: PG-{version}, engine {engine}. `BUNDLE-MANIFEST.json` lists every file's SHA-256 and the engine baseline it was checked against.
"""


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git_blob(path):
    try:
        out = subprocess.run(["git", "show", f"{BASELINE}:{path}"], cwd=ROOT, capture_output=True, check=True)
        return out.stdout
    except (OSError, subprocess.CalledProcessError):
        return None


def gather(start_zip):
    files = {}
    for p in sorted((ROOT / "engine").iterdir()):
        if p.suffix in (".py", ".sql"):
            files[f"engine/{p.name}"] = p.read_bytes()
    files["caldris.py"] = (ROOT / "caldris.py").read_bytes()
    for name in ENGINE_DOCS:
        files[name] = (ROOT / name).read_bytes()
    files["pg.py"] = (HERE / "pg.py").read_bytes()
    for src, dest in GUIDE.items():
        files[dest] = (HERE / src).read_bytes()
    files["START-HERE.md"] = START_HERE.format(version=VERSION, engine=portable.BUILD).encode()
    files[f"saves/{start_zip.name}"] = start_zip.read_bytes()
    receipt = start_zip.with_suffix(".receipt.json")
    files[f"saves/{receipt.name}"] = receipt.read_bytes()
    return files


def write_zip(path, files):
    with ZipFile(path, "x", ZIP_DEFLATED) as z:
        for name in sorted(files):
            info = ZipInfo(name, (2026, 1, 1, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            info.external_attr = (0o755 if name in ("pg.py", "caldris.py") else 0o644) << 16
            z.writestr(info, files[name])


def run(cwd, home, *args, expect_ok=True):
    r = subprocess.run([sys.executable, "pg.py", *map(str, args)], cwd=cwd, capture_output=True, text=True, env={**os.environ, "PG_HOME": str(home)})
    if expect_ok and r.returncode != 0:
        raise SystemExit(f"bundle self-test failed: pg.py {' '.join(map(str, args))}\n{r.stderr or r.stdout}")
    return json.loads(r.stdout or r.stderr)


def self_test(bundle_zip, report):
    """Extract the finished bundle into an empty directory and exercise it as ChatGPT will."""
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        site = base / "unzipped"
        with ZipFile(bundle_zip) as z:
            bad = z.testzip()
            if bad:
                raise SystemExit(f"corrupt member {bad}")
            z.extractall(site)
        sums = {}
        manifest = json.loads((site / "BUNDLE-MANIFEST.json").read_text())
        for name, digest in manifest["files"].items():
            if sha((site / name).read_bytes()) != digest:
                raise SystemExit(f"manifest digest mismatch: {name}")
            sums[name] = digest
        report["manifest_files_verified"] = len(sums)
        steps = []
        pc = "pg.pc.wayfarer"
        started = run(site, site, "start")
        steps.append(("start", started["rev"]))
        run(site, site, "look", "--dm")
        run(site, site, "travel", "quay")
        r = run(site, site, "act", "v001", json.dumps([{"x": "buy", "by": pc, "from": "pg.npc.odrun_pell", "lines": [{"lot": "material.salt", "n": 2}]}]))
        assert r["outcomes"][0]["settled_copper"] == 20, r
        run(site, site, "act", "v002", json.dumps([{"x": "start_fight", "who": [pc, "pg.foe.toll_thug_a"]}]))
        duo = ((pc, "weapon.shortsword", "pg.foe.toll_thug_a"), ("pg.foe.toll_thug_a", "weapon.cudgel", pc))
        first = None
        for who, weapon, target in duo:  # initiative is random: whoever is active acts first
            res = subprocess.run([sys.executable, "pg.py", "act", f"v-t1-{who}", json.dumps([{"x": "atk", "by": who, "on": target, "w": weapon}, {"x": "end", "by": who}])],
                                 cwd=site, capture_output=True, text=True, env={**os.environ, "PG_HOME": str(site)})
            if res.returncode == 0:
                first = who
                break
        if first is None:
            raise SystemExit("combat self-test could not find an active combatant")
        who, weapon, target = next(d for d in duo if d[0] != first)
        run(site, site, "act", f"v-t2-{who}", json.dumps([{"x": "atk", "by": who, "on": target, "w": weapon}, {"x": "end", "by": who}]))
        last = first  # the first mover is active again
        run(site, site, "act", "v003", json.dumps([{"x": "end_fight", "by": last, "res": "truce", "why": "self-test"}]))
        run(site, site, "act", "v004", json.dumps([{"op": "advance", "seconds": 11 * 3600}]))
        run(site, site, "note", "self-test journal entry")
        saved = run(site, site, "save", "selftest")
        before = run(site, site, "look", "--dm")
        sheet_before = run(site, site, "sheet")
        steps.append(("save", saved["rev"]))
        site2 = base / "second_thread"
        site2.mkdir()
        # a second thread has the bundle code but an empty play/ folder
        for item in site.iterdir():
            if item.name not in ("play", "saves"):
                (shutil.copytree if item.is_dir() else shutil.copy2)(item, site2 / item.name)
        z0 = next((site / "saves").glob("PG-r*-selftest.zip"))
        resumed = run(site2, site2, "resume", z0, z0.with_suffix(".diagnostics.jsonl"))
        assert resumed["rev"] == saved["rev"], resumed
        assert run(site2, site2, "look", "--dm") == before
        assert run(site2, site2, "sheet") == sheet_before
        assert run(site2, site2, "verify")["ok"] is True
        run(site2, site2, "act", "v005", json.dumps([{"op": "advance", "seconds": 60}]))
        report["self_test"] = {"steps": steps, "calls_logged_after_rollover": run(site2, site2, "stats")["calls"],
                               "rollover_state_identical": True, "second_save_verified": run(site2, site2, "save", "second")["verified"]}


def build(dist):
    dist = Path(dist)
    dist.mkdir(parents=True, exist_ok=True)
    name = f"ProvingGrounds-{VERSION}-bundle.zip"
    if (dist / name).exists():
        raise SystemExit(f"{dist / name} exists; choose an empty dist directory")
    report = {"version": VERSION, "engine_build": portable.BUILD, "built_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    with tempfile.TemporaryDirectory() as tmp:
        receipt = build_campaign.build(Path(tmp) / "campaign")
        start_zip = next((Path(tmp) / "campaign").glob("*-start.zip"))
        report["start_save"] = {"file": start_zip.name, "sha256": receipt["sha256"], "revision": receipt["resume"]["revision"]}
        files = gather(start_zip)
        # The engine in the bundle must be byte-identical to the M4.1 baseline.
        drift = []
        for path, data in files.items():
            if path.startswith("engine/") or path == "caldris.py" or path in ENGINE_DOCS:
                base = git_blob(path)
                if base is not None and base != data:
                    drift.append(path)
        report["engine_baseline"] = {"commit": BASELINE, "modified_files": drift,
                                     "checked": "git" if git_blob("caldris.py") is not None else "unavailable"}
        if drift:
            raise SystemExit(f"engine files differ from the M4.1 baseline: {drift}")
        manifest = {"version": VERSION, "engine_build": portable.BUILD, "engine_baseline_commit": BASELINE,
                    "files": {k: sha(v) for k, v in sorted(files.items())}}
        files["BUNDLE-MANIFEST.json"] = (json.dumps(manifest, indent=2) + "\n").encode()
        write_zip(dist / name, files)
    self_test(dist / name, report)
    digest = sha((dist / name).read_bytes())
    report["bundle"] = {"file": name, "sha256": digest, "bytes": (dist / name).stat().st_size}
    (dist / "SHA256SUMS").write_text(f"{digest}  {name}\n{sha((HERE / 'INIT-PROMPT.md').read_bytes())}  INIT-PROMPT.md\n")
    shutil.copyfile(HERE / "INIT-PROMPT.md", dist / "INIT-PROMPT.md")
    (dist / "VERIFICATION.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    print(json.dumps(build(sys.argv[1]), indent=2))
