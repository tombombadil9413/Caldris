"""Old-reader check, step 1 (developer evidence; args: <runtime checkout> <out.zip> plain|paced). Make a save on the given runtime: a solo Long Haul walker mid-journey (optional) -> export."""
import json, sys, tempfile
from pathlib import Path
root, out, paced = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3] == "paced"
sys.path[:0] = [str(root), str(root / "tests")]
from engine import kernel as k, characters as c, encounter as e, equipment as eq, portable, world
from engine.perk_review import import_review
import test_m4 as m4
from test_m6 import pack
from test_m3 import Faces
class T(m4.M4):
    def runTest(self): pass
t = T(); t.setUp()
import_review(t.db, root / "review/Caldris-Perks-v0.1.zip")
world.install(t.db, pack())
rev = k.state(t.db)["revision"]
k.transact(t.db, dict(id="loc", expected_revision=rev, actions=[dict(op="locate_fixture", actor="pc", place="a")]), Faces([]), dm=True)
if paced:
    a = c.load(t.db, "pc"); a["stats"]["VIT"] = 1; a["xp"] = 3000; a["perks"] = [{"id": "perk.vit.long_haul", "version": 1}]; e.save(t.db, "pc", a)
rev = k.state(t.db)["revision"]
k.transact(t.db, dict(id="go", expected_revision=rev, actions=[dict(op="travel", actor="pc", route="ab", mode="walk", background=True)]), Faces([]), dm=True)
rev = k.state(t.db)["revision"]
k.transact(t.db, dict(id="tick", expected_revision=rev, actions=[dict(op="advance", seconds=60)]), Faces([]), dm=True)
info = portable.export(t.db, out)
print(json.dumps(dict(sha256=info["sha256"], runtime=info["runtime"])))
