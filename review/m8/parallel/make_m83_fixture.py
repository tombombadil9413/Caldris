"""Produce tests/fixtures/m83-ward.zip with the exact round-one Stream A runtime (271e3b7, schema 10, build M8.3):
a synthetic save holding a live Barkskin ward. Run from a checkout of that commit:
    cd <checkout>/tests && python3 <this file> <output-directory>
"""
import json
import sys
from pathlib import Path

import test_m8_spells as ts
from test_m3 import Faces
from engine import catalogue_map as cm, kernel as k, portable

BARK = {"id": "verdance.barkskin", "version": 1}


class Make(ts.M3):
    learn = ts.Protection.learn

    def runTest(self):
        pass


def main(out):
    m = Make()
    m.setUp()
    m.learn("druid", [BARK], level=4, stats=dict.fromkeys(("STR", "AGI", "VIT", "CHA"), 0) | {"INT": 3, "SPI": 2}, affinities=["Verdance"])
    m.make("ally")
    m.op(dict(op="cast", actor="druid", target="ally", spell=BARK, distance_m=0, vitality=False,
              requirements=cm.SPELLS[BARK["id"]]["program"]["requirements"], public=True))
    receipt = portable.export(m.db, Path(out) / "m83-ward.zip")
    print(json.dumps({"build": receipt["build"], "sha256": receipt["sha256"], "runtime": receipt["runtime"]}))
    m.doCleanups()


if __name__ == "__main__":
    main(sys.argv[1])
