"""Issue #18 inputs: inherited M8.1 encounters built by the original M8.1 reader, never by direct database writes.

The trusted source is the native seed inside the frozen M8.1 perk-tranche kit (4ac5c94); its bundled reader
(runtime 994719b) restores the seed, commits real guarded host turns with deterministic dice, and exports a schema 8
archive. The M8.2 reader then verified-restores that archive. Used by tests/test_m82_limited_use.py and by
review/m8/migration-fix/build_kit.py, which ships the same construction for independent retest."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
KIT = ROOT / "review/m8/perk-tranche/evidence/Caldris-M81-Perk-Tranche.zip"
KIT_SHA = "28d1ae7a5ede69326b7244f858b1d5236457f3b72471c037ca53addf0457e9db"
SEED_SHA = "057a7600574e3eb72029e47f126c33708080db9d4d64c4f2d955fe64ab4851e8"
# The inherited states of #18: an active encounter guard (revision 20) and a managed battle inside it (revision 21).
PATHS = {
    "active": [dict(op="encounter", actor="hero", active=True)],
    "battle": [dict(op="encounter", actor="hero", active=True),
               dict(op="start_battle", actors=["hero", "courier"], public=True)],
}
FACES = {"start_battle": [20, 1]}   # initiative: hero 20, courier 1, so hero acts first

OLD = r'''
import json, sys
from pathlib import Path
args = json.loads(sys.argv[1])
sys.path.insert(0, args["reader"])
from engine import host, kernel, portable
class Faces:
    def __init__(self, faces): self.faces = iter(faces)
    def randint(self, lo, hi):
        value = next(self.faces); assert lo <= value <= hi; return value
portable.verified_restore(args["seed"], args["slot"], args["seed_sha"])
db = kernel.connect(Path(args["slot"]) / "state.sqlite")
assert portable.BUILD == "6.0-master-M8.1", portable.BUILD
for i, (action, faces) in enumerate(args["steps"]):
    guard = host.look(db, {"viewer": "hero"})["context"]["guard"]
    out = host.turn(db, dict(id="inherit-%d" % i, guard=guard, viewer="hero", actions=[action]), Faces(faces))
    assert out["committed"], out
receipt = portable.export(db, args["out"])
print(json.dumps(receipt))
'''


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def extract(kit, into):
    """The frozen kit's seed, its receipt and its original M8.1 reader, each checked against its trusted digest."""
    into = Path(into)
    if sha(kit) != KIT_SHA:
        raise AssertionError("wrong M8.1 perk-tranche kit digest")
    with ZipFile(kit) as z:
        z.extractall(into, ["M81-perk-seed.zip", "M81-perk-seed.receipt.json"] +
                     [n for n in z.namelist() if n.startswith("reader/")])
    if sha(into / "M81-perk-seed.zip") != SEED_SHA:
        raise AssertionError("wrong M8.1 seed digest")
    return into / "M81-perk-seed.zip", into / "reader"


def inherited(path, into, kit=KIT):
    """Build the named inherited schema 8 archive with the original reader; return (archive, receipt)."""
    into = Path(into)
    into.mkdir(parents=True, exist_ok=True)
    seed, reader = extract(kit, into / "m81")
    steps = [(a, FACES.get(a["op"], [])) for a in PATHS[path]]
    out = into / f"inherited-{path}.zip"
    args = dict(reader=str(reader), seed=str(seed), seed_sha=SEED_SHA, slot=str(into / f"old-{path}"),
                steps=steps, out=str(out))
    done = subprocess.run([sys.executable, "-I", "-B", "-c", OLD, json.dumps(args)], cwd=into, capture_output=True,
                          text=True, timeout=120)
    if done.returncode:
        raise AssertionError(done.stderr)
    return out, json.loads(done.stdout)
