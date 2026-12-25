"""Beta 0.1 private-world staging workflow: reviewed creative baseline -> inactive native staging save.

    python3.12 -B beta/stage_world.py <plan.json>

The plan (kept in the private workspace, never in Git) names:
  workspace   an existing private folder outside the Caldris source tree; outputs go here
  envelope    the reviewed world-import envelope {"pack": <edition>, "catalogue": [<origin and setting records>]}
  launch      the launch request {"edition", "review", "origins"[, "manifest"]}; the manifest is taken from the
              installed baseline and must equal any manifest supplied
  foundation  optional: extra catalogue records the envelope's origins depend on, imported first
Every step is a native `caldris.py` command on a fresh staging database. The six catalogue imports are pinned to the
exact source archives below; the people come from engine/people.py itself. The campaign stays inactive: staging refuses play, there is no activation command, and the
workflow confirms zero actors, zero armed timers and a refused gameplay transaction. The receipt holds only counts,
digests, IDs from readiness errors and command results, never creative text. The first failing step stops the run and
is named in the receipt; nothing is retried or patched.
"""
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
CATALOGUES = (
    ("import-dm", "dm/Caldris-v0.2.zip", "20b497bf3175491bfaca12b6e466cc8bee5b1514bbb3dd18b6b0b789e17350de"),
    ("import-equipment", "review/Caldris-Equipment-Materials-v0.1.zip", "00db6b189e2cbc2fa26ef5f6f69598716ed53624229d9f8b40f565610163fe28"),
    ("import-perk-review", "review/Caldris-Perks-v0.1.zip", "ed44bebcfa576fa13ec48a7aafa794f2887d1f5553903bbae8e7ed879563e419"),
    ("import-enchantments", "review/Caldris-Enchantments-v0.1.zip", "4bcbafc024208f264c088ed9b286430131d8a39dd44624c28ead1c93ab0efcd7"),
    ("import-production", "review/Caldris-Final-Catalogue-Additions-v0.1.zip", "d504bbcd47d019febaba19346d43f3d18aec042339d048d7c7c845821e4d4bf7"),
    ("import-population", "review/Caldris-Final-Catalogue-Additions-v0.1.zip", "d504bbcd47d019febaba19346d43f3d18aec042339d048d7c7c845821e4d4bf7"),
)


class Stop(Exception):
    pass


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def cli(db, *args):
    terms = [json.dumps(a) if isinstance(a, (dict, list)) else str(a) for a in args]
    proc = subprocess.run([sys.executable, "-B", str(ROOT / "caldris.py"), "--db", str(db), *terms],
                          cwd=ROOT, capture_output=True, text=True)
    text = proc.stdout if proc.stdout.strip() else proc.stderr
    try:
        body = json.loads(text)
    except ValueError:
        body = {"error": text.strip()[-500:]}
    return proc.returncode == 0, body


def inside(path, root):
    path, root = Path(path).resolve(), Path(root).resolve()
    return path == root or root in path.parents


def stage(plan_path):
    plan_path = Path(plan_path).resolve()
    plan = json.loads(plan_path.read_text())
    receipt = dict(workflow="caldris-beta-0.1-staging", version=1, steps=[], ok=False)
    from beta.bugreport import runtime
    receipt["runtime"] = runtime()

    def step(name, ok, body):
        receipt["steps"].append(dict(step=name, ok=ok, result=body))
        if not ok:
            raise Stop(name)
        return body

    workspace = Path(plan.get("workspace", "")).expanduser()
    try:
        step("workspace", workspace.is_dir() and not inside(workspace, ROOT),
             {"workspace": str(workspace)} if workspace.is_dir() and not inside(workspace, ROOT) else
             {"error": "workspace must be an existing private folder outside the Caldris source tree"})
        workspace = workspace.resolve()
        inputs = {}
        for key in ("envelope", "launch", "foundation"):
            if key in plan:
                path = Path(plan[key]).expanduser().resolve()
                step("input:" + key, path.is_file(), {"sha256": sha(path)} if path.is_file() else {"error": f"missing {key} file"})
                inputs[key] = path
        step("inputs", "envelope" in inputs and "launch" in inputs, {} if "envelope" in inputs and "launch" in inputs
             else {"error": "plan needs envelope and launch"})
        envelope = json.loads(inputs["envelope"].read_text())
        launch = json.loads(inputs["launch"].read_text())
        edition = launch.get("edition")
        step("envelope-shape", isinstance(envelope, dict) and "pack" in envelope and envelope["pack"].get("synthetic") is False,
             {} if isinstance(envelope, dict) and envelope.get("pack", {}).get("synthetic") is False
             else {"error": "the envelope must hold a reviewed pack with synthetic false"})
        db = workspace / f"staging-edition-{edition}.sqlite"
        step("fresh-database", not db.exists(), {"database": db.name} if not db.exists() else {"error": f"{db.name} already exists; use a fresh workspace path"})
        step("init", *cli(db, "init"))
        if "foundation" in inputs:
            step("import-foundation", *cli(db, "import", "@" + str(inputs["foundation"])))
        for command, archive, pin in CATALOGUES:
            actual = sha(ROOT / archive)
            step("pin:" + archive, actual == pin, {"sha256": actual} if actual == pin else {"error": "catalogue archive does not match its pin", "sha256": actual})
            step(command, *cli(db, command, ROOT / archive))
        step("import-people", *cli(db, "import-people"))   # the rows are the engine's own (engine/people.py)
        pack_path = workspace / f"pack-edition-{edition}.json"   # @file: a whole world exceeds one argument's limit
        pack_path.write_text(json.dumps(envelope["pack"]))
        step("world-check", *cli(db, "world-check", "@" + str(pack_path)))
        step("world-import", *cli(db, "world-import", "@" + str(inputs["envelope"])))
        ok, manifest = cli(db, "dm-manifest", {"edition": edition})
        step("dm-manifest", ok, {"manifest": manifest.get("manifest")} if ok else manifest)
        if "manifest" in launch:
            step("launch-manifest", launch["manifest"] == manifest["manifest"],
                 {} if launch["manifest"] == manifest["manifest"] else {"error": "the launch request names a different manifest"})
        bound = dict(launch, manifest=manifest["manifest"])
        bound_path = workspace / f"launch-edition-{edition}.json"
        bound_path.write_text(json.dumps(bound, indent=1, sort_keys=True) + "\n")
        ok, ready = cli(db, "world-ready", "@" + str(bound_path))
        receipt["readiness"] = ready
        step("world-ready", ok, ready)
        step("verify", *cli(db, "verify"))
        ok, refused = cli(db, "transact", {"id": "staging-probe", "expected_revision": 0, "actions": [{"op": "advance", "seconds": 1}]})
        step("play-refused", not ok and "staging is paused" in refused.get("error", ""), refused)
        with sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True) as conn:
            counts = dict(actors=conn.execute("SELECT count(*) FROM actor").fetchone()[0],
                          armed_timers=conn.execute("SELECT count(*) FROM scheduled WHERE resolved=0").fetchone()[0],
                          content_revisions=conn.execute("SELECT count(*) FROM content").fetchone()[0],
                          canon_by_kind=dict(conn.execute("SELECT kind,count(*) FROM canon GROUP BY kind ORDER BY kind").fetchall()),
                          mode=conn.execute("SELECT mode FROM state").fetchone()[0])
        receipt["counts"] = counts
        step("inactive", counts["mode"] == "staging" and counts["actors"] == 0 and counts["armed_timers"] == 0, counts)
        archive = workspace / f"staging-edition-{edition}.zip"
        ok, exported = cli(db, "export", archive)
        step("export", ok, {k: exported.get(k) for k in ("file", "sha256", "runtime")} if ok else exported)
        receipt.update(ok=True, database=db.name, archive=archive.name, archive_sha256=exported["sha256"],
                       manifest=manifest["manifest"])
    except Stop as stop:
        receipt["stopped_at"] = str(stop)
    out = (workspace if workspace.is_dir() and not inside(workspace, ROOT) else plan_path.parent) / "staging-receipt.json"
    if not inside(out, ROOT):
        out.write_text(json.dumps(receipt, indent=1, sort_keys=True) + "\n")
        receipt["receipt_file"] = str(out)
    return receipt


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
    result = stage(sys.argv[1])
    print(json.dumps({k: result.get(k) for k in ("ok", "stopped_at", "readiness", "counts", "archive_sha256", "manifest", "receipt_file")}, indent=1))
    sys.exit(0 if result["ok"] else 1)
