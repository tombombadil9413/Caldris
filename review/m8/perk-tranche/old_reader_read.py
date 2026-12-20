"""Old-reader check, step 2 (args: <runtime checkout> <save.zip> <sha256>). Verified-restore a save on the given runtime, validate, then one legal turn."""
import json, sys, tempfile
from pathlib import Path
root, src, digest = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
sys.path[:0] = [str(root), str(root / "tests")]
from engine import kernel as k, portable
from test_m3 import Faces
d = Path(tempfile.mkdtemp()) / "r"
try:
    out = portable.verified_restore(src, d, digest)
    db = k.connect(d / "state.sqlite"); portable.validate(db)
    rev = k.state(db)["revision"]
    k.transact(db, dict(id="after", expected_revision=rev, actions=[dict(op="advance", seconds=30)]), Faces([]), dm=True)
    portable.validate(db)
    print("OK", out["runtime"]["sha256"][:8], "rev", rev, "->", k.state(db)["revision"])
except Exception as x:
    print("REFUSED", type(x).__name__, x)
