"""Builds tests/fixtures/m82-holds.zip with the exact M8.2 production runtime (m8-catalogues 90a73ec / runtime e7ab3f8).

Run from a detached checkout of that commit:  python -B review/m8/m83/build_m82_fixture.py OUT.zip   (cwd = checkout)
A synthetic save: one caster holds a foe in Arcane Snare (HP 12 recorded on the effect row) and a giant spider webs a
second character (authored web HP 4). Dice are fixed faces through the same Faces helper the suites use."""
import sys
from pathlib import Path

ROOT = Path.cwd()
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import test_m8_creatures as tc  # noqa: E402
import test_m8_spells as sp  # noqa: E402
from engine import catalogue_map as cm, kernel as k, portable  # noqa: E402

SNARE = sp.ref("arcane.arcane_snare")


class Build(tc.Creatures):
    dm, spawn = tc.Creatures.dm, tc.Creatures.spawn
    learn = sp.Protection.learn

    def runTest(self):
        pass


def main(out):
    t = Build()
    t.setUp()
    try:
        t.learn("sn", [SNARE, {"id": "arcane.force_dart", "version": 1}], **sp.AreaDamage.LV2)
        t.make("foe")
        t.make("pc")
        t.op(dict(op="cast", actor="sn", target="foe", spell=SNARE, distance_m=15, vitality=False, public=True,
                  requirements=cm.SPELLS[SNARE["id"]]["program"]["requirements"]), [19])
        t.spawn("sp", "creature.giant_spider", near="pc")
        t.op(dict(op="creature_ability", actor="sp", ability="web", targets=[dict(target="pc", distance_m=5)],
                  reason="Synthetic contest", public=True), [1])
        receipt = portable.export(t.db, Path(out).resolve())
        print(receipt["sha256"], receipt["build"])
    finally:
        t.doCleanups()


if __name__ == "__main__":
    main(sys.argv[1])
