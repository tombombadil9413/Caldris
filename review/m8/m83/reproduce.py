"""M8.3 shared-primitives reproduction on the frozen M8.2 fixture: upgrade, strikes, exact retry, refusals, export,
re-restore, and the M8.2 reader's refusal of the schema 10 archive. No direct database writes.

python -B review/m8/m83/reproduce.py OUT_DIR [M82_CHECKOUT]   (writes reproduction.json)

Dice are fixed faces supplied to the native transaction (synthetic evidence, labelled as such); the requests are the
exact JSON a DM console sends. M82_CHECKOUT is a detached checkout of 90a73ec (production M8.2) for the old reader."""
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT)]
from engine import kernel, portable  # noqa: E402

FIXTURE = ROOT / "tests/fixtures/m82-holds.zip"
DART = {"id": "arcane.force_dart", "version": 1}
REQ = ["somatic", "mental", "authored target and limitations satisfied"]


class Faces:
    def __init__(self, faces): self.faces = iter(faces)
    def randint(self, lo, hi): return next(self.faces)


def features(db):
    return [{k: r[k] for k in ("id", "kind", "origin", "source", "owner", "subject_actor", "hp", "hp_max", "dr")}
            for r in db.execute("SELECT * FROM feature ORDER BY origin")]


def strike(db, key, who, feature, faces, **hit):
    q = dict(id=key, expected_revision=kernel.state(db)["revision"], actions=[dict(
        op="strike_feature", actor=who, feature=feature, hit=hit or {"automatic": "An unresisting restraint"},
        reason="Synthetic strike", public=True, spell=DART, distance_m=5, requirements=REQ, vitality=False)])
    return q, kernel.transact(db, q, Faces(faces), dm=True)


def main(out, old=None):
    out = Path(out).resolve()
    out.mkdir(parents=True)
    receipt = json.loads(FIXTURE.with_suffix(".receipt.json").read_text())
    r = dict(runtime=subprocess.check_output(["git", "-C", ROOT, "rev-parse", "HEAD"], text=True).strip(),
             build=portable.BUILD, python=sys.version.split()[0], fixture=dict(file=FIXTURE.name, sha256=receipt["sha256"],
             build=receipt["build"]), dice="fixed faces (synthetic)")
    slot = out / "slot"
    restored = portable.verified_restore(FIXTURE, slot, receipt)
    db = kernel.connect(slot / "state.sqlite")
    try:
        r["upgrade"] = dict(archive=[restored["build"], restored["schema"]],
                            slot_user_version=db.execute("PRAGMA user_version").fetchone()[0], features=features(db))
        by = {f["origin"]: f["id"] for f in r["upgrade"]["features"]}
        rev = kernel.state(db)["revision"]
        try:
            strike(db, "bad-dc", "sn", by["spell"], [8], dc=40, basis="out of bounds")
            r["refusal"] = "accepted (unexpected)"
        except ValueError as exc:
            r["refusal"] = dict(error=str(exc), revision_unchanged=kernel.state(db)["revision"] == rev,
                                features_unchanged=features(db) == r["upgrade"]["features"])
        q, first = strike(db, "snare-1", "sn", by["spell"], [4])
        again = kernel.transact(db, q, Faces([8]), dm=True)   # the identical request: replayed, never re-rolled
        r["snare_strike"] = dict(request=q, result=first, exact_retry_identical=again == first, features=features(db))
        q, web = strike(db, "web-1", "pc", by["creature"], [8])
        r["web_strike"] = dict(request=q, result=web, restraints_left=[tuple(x) for x in db.execute(
            "SELECT target,source,cause FROM condition_instance ORDER BY target")], features=features(db))
        portable.validate(db)
        exported = portable.export(db, out / "m83.zip")
        r["export"] = exported
    finally:
        db.close()
    again = portable.verified_restore(out / "m83.zip", out / "slot2", exported)
    db = kernel.connect(out / "slot2/state.sqlite")
    try:
        r["re_restore"] = dict(build=again["build"], schema=again["schema"], features=features(db))
    finally:
        db.close()
    if old:
        p = subprocess.run([sys.executable, "-B", str(Path(old) / "caldris.py"), "--db", str(out / "unused.sqlite"),
                            "verify-restore", str(out / "m83.zip"), str(out / "old-slot"), exported["sha256"]],
                           capture_output=True, text=True, cwd=old)
        r["m82_reader"] = dict(commit=subprocess.check_output(["git", "-C", old, "rev-parse", "HEAD"], text=True).strip(),
                               exit=p.returncode, stdout=p.stdout.strip()[-400:], stderr=p.stderr.strip()[-400:],
                               slot_created=(out / "old-slot").exists())
    (out / "reproduction.json").write_text(json.dumps(r, indent=1, sort_keys=True) + "\n")
    print(json.dumps({k: r[k] for k in ("runtime", "build")}))


if __name__ == "__main__":
    main(*sys.argv[1:])
