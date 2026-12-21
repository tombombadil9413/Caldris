"""Round two layout: the exact prior reader (round-one Stream A runtime 271e3b7, schema 10) must refuse a schema 11
archive cleanly and create no destination. Run with that checkout first on the path:
    PYTHONPATH=<checkout>:<checkout>/tests python3 verify_r2_prior_reader.py <current checkout> <output json>
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

current, out = Path(sys.argv[1]), Path(sys.argv[2])
from engine import portable   # the prior runtime

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    make = ("import sys,json; sys.path[:0]=[%r,%r]\n"
            "import test_stream_a_antimagic as t\n"
            "class X(t.AntiMagic):\n    def runTest(self): pass\n"
            "x=X(); x.setUp(); x.setup_dispel()\n"
            "from engine import portable\n"
            "r=portable.export(x.db, __import__('pathlib').Path(%r)/'r2.zip'); print(json.dumps(r))\n") % (str(current), str(current / "tests"), str(tmp))
    receipt = json.loads(subprocess.run([sys.executable, "-c", make], capture_output=True, text=True, check=True, cwd=current / "tests",
                                        env={"PATH": "/usr/bin:/bin"}).stdout.strip().splitlines()[-1])
    dest = tmp / "restored"
    try:
        portable.verified_restore(tmp / "r2.zip", dest, receipt)
        refused = None
    except ValueError as err:
        refused = str(err)
    result = {"prior_runtime_build": portable.BUILD, "archive_build": receipt["build"], "archive_sha256": receipt["sha256"],
              "refused": refused, "destination_created": dest.exists()}
    out.write_text(json.dumps(result, indent=1, sort_keys=True) + "\n")
    print(json.dumps(result))
