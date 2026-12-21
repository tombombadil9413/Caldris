"""Beta 0.1 baseline conversion (beta/convert_baseline.py), on a nonprivate synthetic baseline built from public fixtures."""
from copy import deepcopy
import hashlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import zipfile

from beta import convert_baseline as cb
from engine import world
from test_m61 import ready


def baseline():
    pack = ready()
    pack.update(world="synthetic-conversion-check", synthetic=False)
    civil = next(c for c in pack["calendar"] if c["id"] == pack["clock"])
    civil.pop("anchor", None)
    civil.pop("weekdays", None)
    for m in pack["milestone"]:
        m.pop("trigger", None)
        m.pop("effect", None)
    for q in pack["quest"]:
        q["deadline"].pop("trigger", None)
    months = [m if isinstance(m, str) else m["name"] for m in civil["months"]]
    m, q = pack["milestone"][0], next(q for q in pack["quest"] if q["deadline"]["kind"] == "fixed")
    plan = dict(format=cb.PLAN_FORMAT, world=pack["world"], edition=pack["revision"], active=False,
                calendar_anchor=dict(calendar=civil["id"], year=412, month=months[0], day=5, second_of_day=3600,
                                     weekday="Two", weekdays=["One", "Two", "Three"],
                                     weekday_anchor=dict(year=412, month=months[0], day=1, weekday="One")),
                occurrences=[dict(id=m["id"], subject=m["subject"], trigger="independent_absolute",
                                  time_basis="launch_elapsed_seconds", at=m["at"], scope=m["scope"],
                                  policy="private scoped adjudication; synthetic"),
                             dict(id="deadline.x", subject=q["id"], trigger="independent_absolute",
                                  time_basis="launch_elapsed_seconds", at=q["deadline"]["at"], policy="synthetic")],
                origin_proposals=[dict(id="origin.synthetic", place=pack["place"][0]["id"], name="Synthetic",
                                       context="c", limitations="l", status="s")])
    return pack, plan


def archive(pack, plan, tamper=None):
    files = {cb.WORLD: json.dumps(pack).encode(), cb.PLAN: json.dumps(plan).encode()}
    manifest = dict(files={k: hashlib.sha256(v).hexdigest() for k, v in files.items()})
    if tamper:
        files[cb.PLAN] = files[cb.PLAN] + b" "
    raw = io.BytesIO()
    with zipfile.ZipFile(raw, "w") as z:
        for k, v in {**files, "MANIFEST.json": json.dumps(manifest).encode()}.items():
            z.writestr(k, v)
    return raw.getvalue()


class Conversion(unittest.TestCase):
    def test_conversion_adds_only_supplied_launch_fields_and_validates(self):
        pack, plan = baseline()
        envelope, launch, report = cb.convert(pack, plan)
        out = envelope["pack"]
        world.validate(out)
        civil = next(c for c in out["calendar"] if c["id"] == out["clock"])
        self.assertEqual(civil["anchor"], dict(year=412, month=1, day=5, second=3600, weekday=2))
        self.assertEqual(out["milestone"][0]["trigger"], "absolute")
        self.assertEqual(out["milestone"][0]["effect"], dict(kind="private"))
        self.assertEqual([o["data"]["ancestries"] for o in envelope["catalogue"]],
                         [[dict(id=k, version=1) for k in cb.EXECUTABLE]])
        self.assertEqual(envelope["catalogue"][0]["data"]["gear"], [])
        self.assertNotEqual(launch["review"]["authorship"]["notes"], launch["review"]["critical"]["notes"])
        self.assertIn("not an independent review", launch["review"]["critical"]["by"])
        self.assertNotIn("manifest", launch)
        stripped = deepcopy(out)
        stripped["calendar"] = pack["calendar"]
        for a, b in zip(stripped["milestone"], pack["milestone"]):
            a.pop("trigger"), a.pop("effect")
        for a in stripped["quest"]:
            a["deadline"].pop("trigger", None)
        self.assertEqual(stripped, pack)                                      # nothing else changed
        self.assertEqual(report["origins"], 1)

    def test_mismatches_stop_the_conversion(self):
        pack, plan = baseline()
        bad = deepcopy(plan)
        bad["occurrences"][0]["at"] += 1
        with self.assertRaisesRegex(cb.Refused, "milestone without an exact occurrence"):
            cb.convert(pack, bad)
        bad = deepcopy(plan)
        bad["calendar_anchor"]["weekday"] = "Three"
        with self.assertRaisesRegex(cb.Refused, "weekday anchor disagrees"):
            cb.convert(pack, bad)
        bad = deepcopy(plan)
        bad["occurrences"].append(dict(bad["occurrences"][0], id="milestone.extra"))
        with self.assertRaisesRegex(cb.Refused, "occurrences without a matching"):
            cb.convert(pack, bad)
        bad = deepcopy(plan)
        bad["origin_proposals"][0]["place"] = "place.nowhere"
        with self.assertRaisesRegex(cb.Refused, "origin place not in the edition"):
            cb.convert(pack, bad)

    def test_archive_digests_and_output_location_are_enforced(self):
        pack, plan = baseline()
        with TemporaryDirectory() as tmp:
            good = Path(tmp) / "good.zip"
            good.write_bytes(archive(pack, plan))
            digest = hashlib.sha256(good.read_bytes()).hexdigest()
            out = Path(tmp) / "out"
            out.mkdir()
            self.assertEqual(cb.main(good, digest, out)["source"]["internal_digests"], "verified")
            with self.assertRaisesRegex(cb.Refused, "baseline archive digest mismatch"):
                cb.main(good, "0" * 64, out)
            bad = Path(tmp) / "bad.zip"
            bad.write_bytes(archive(pack, plan, tamper=True))
            with self.assertRaisesRegex(cb.Refused, "internal digest mismatch"):
                cb.main(bad, hashlib.sha256(bad.read_bytes()).hexdigest(), out)
            with self.assertRaisesRegex(cb.Refused, "outside the source tree"):
                cb.main(good, digest, cb.ROOT / "review")


if __name__ == "__main__":
    unittest.main()
