"""Issue #18 reproduction: both inherited encounter closure paths, real guarded turns, no database writes.

python -B review/m8/migration-fix/reproduce.py OUT_DIR  (writes reproduction.json)

The original M8.1 reader builds each inherited archive from the trusted seed (tests/m82_inherited.py); the reader
under test (this checkout) verified-restores it, commits the native close, then validates, exports, re-restores
and continues."""
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import m82_inherited as m  # noqa: E402
from engine import host, kernel, limited, portable  # noqa: E402

CLOSE = {
    "active": [dict(op="encounter", actor="hero", active=False)],
    "battle": [dict(op="end_battle", actor="hero", resolution="truce", reason="Synthetic truce", public=True)],
    "continued": [dict(op="end_battle", actor="hero", resolution="truce", reason="Synthetic truce", public=True,
                       encounter_continues=True),
                  dict(op="start_battle", actors=["hero", "courier"], public=True),
                  dict(op="end_battle", actor="hero", resolution="truce", reason="Synthetic truce", public=True,
                       encounter_continues=True),
                  dict(op="encounter", actor="hero", active=False)],
}


class Faces:
    def __init__(self, faces): self.faces = iter(faces)
    def randint(self, lo, hi): return next(self.faces)


def request(db, key, action):
    guard = host.look(db, {"viewer": "hero"})["context"]["guard"]
    return dict(id=key, guard=guard, viewer="hero", actions=[action])


def turn(db, key, action, faces=()):
    q = request(db, key, action)
    return q, host.turn(db, q, Faces(faces))


def attempt(fn):
    try:
        fn()
        return "ok"
    except ValueError as exc:
        return f"refused: {exc}"


def main(out):
    out = Path(out).resolve()
    out.mkdir(parents=True)
    result = dict(runtime=subprocess.check_output(["git", "-C", ROOT, "rev-parse", "HEAD"], text=True).strip(),
                  build=portable.BUILD, python=sys.version.split()[0], seed_sha256=m.SEED_SHA, paths={})
    for name, steps in CLOSE.items():
        source = "active" if name == "active" else "battle"
        archive, receipt = m.inherited(source, out / name)
        portable.verified_restore(archive, out / name / "slot", receipt)
        db = kernel.connect(out / name / "slot/state.sqlite")
        row = dict(inherited=dict(build=receipt["build"], revision=receipt["resume"]["revision"]),
                   restored_serial=list(limited.serial(db)), closes=[])
        for i, action in enumerate(steps):
            last, done = turn(db, f"close-{i}", action, [20, 1] if action["op"] == "start_battle" else ())
            row["closes"].append(dict(op=action["op"], committed=done["committed"], error=done.get("error"),
                                      revision=kernel.state(db)["revision"], serial=list(limited.serial(db))))
        row["validate"] = attempt(lambda: portable.validate(db))
        saved = {}
        row["export"] = attempt(lambda: saved.update(portable.export(db, out / name / "after.zip")))
        if saved:
            portable.verified_restore(out / name / "after.zip", out / name / "again", saved)
            again = kernel.connect(out / name / "again/state.sqlite")
            row["re_restore_serial"] = list(limited.serial(again))
            before = kernel.state(again)["revision"]
            retry = host.turn(again, json.loads(json.dumps(last)), Faces(()))   # the identical closing request
            row["exact_retry"] = dict(committed=retry["committed"], retry=retry.get("retry"), error=retry.get("error"),
                                      same_receipt=retry.get("receipt") == done.get("receipt"),
                                      revision_unchanged=kernel.state(again)["revision"] == before)
            _, nxt = turn(again, "next-encounter", dict(op="encounter", actor="hero", active=True))
            row["next_encounter"] = dict(committed=nxt["committed"], serial=list(limited.serial(again)),
                                         validate=attempt(lambda: portable.validate(again)))
            again.close()
        db.close()
        result["paths"][name] = row
    (out / "reproduction.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return result


if __name__ == "__main__":
    print(json.dumps(main(sys.argv[1]), indent=1))
