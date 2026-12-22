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


def fake_distribution(path, fingerprint="f" * 64, tool=b"# host tool"):
    """A minimal host distribution zip: the members the package builder reads from inside it."""
    from beta import build_private_package as bp
    top = "Caldris-Beta-0.1-Host-Candidate-0/"
    files = {doc: f"# {doc}".encode() for doc in bp.DOCS}
    files["beta/" + bp.TOOL] = tool
    manifest = dict(runtime_fingerprint=fingerprint, files={k: hashlib.sha256(v).hexdigest() for k, v in files.items()})
    with zipfile.ZipFile(path, "w") as z:
        for name, body in files.items():
            z.writestr(top + name, body)
        z.writestr(top + "DISTRIBUTION.json", json.dumps(manifest))
    return path


class PrivatePackage(unittest.TestCase):
    """The private package builder takes a reviewed launch request and the DM rulings only as checked inputs."""

    def setUp(self):
        from beta import build_private_package as bp
        self.bp = bp
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        stage = root / "stage"
        stage.mkdir()
        archive = b"synthetic staged archive"
        (stage / "staging-edition-1.zip").write_bytes(archive)
        (stage / "staging-edition-1.receipt.json").write_text(json.dumps(
            {"sha256": hashlib.sha256(archive).hexdigest(), "runtime": {"sha256": "f" * 64}}))
        self.launch = {"edition": "e1", "manifest": "0" * 64, "origins": [{"id": "o.a", "version": 1}, {"id": "o.b", "version": 1}],
                       "review": {"authorship": {"by": "author", "notes": "authored"}}}
        (stage / "launch-edition-1.json").write_text(json.dumps(self.launch))
        for name, body in (("conversion.json", b"{}"), ("source.zip", b"source"), ("rulings.json", b'{"ruling": "synthetic"}')):
            (root / name).write_bytes(body)
        fake_distribution(root / "Caldris-Beta-0.1-Host-Candidate-0.zip")
        self.root = root
        self.base = dict(distribution=str(root / "Caldris-Beta-0.1-Host-Candidate-0.zip"), staging=str(stage),
                         conversion=str(root / "conversion.json"), source=str(root / "source.zip"))

    def run_plan(self, name, base=None, **extra):
        plan = self.root / f"{name}.plan.json"
        plan.write_text(json.dumps(dict(self.base if base is None else base, out=str(self.root / name), **extra)))
        return self.bp.build(plan)
    def reviewed(self, name, **change):
        doc = dict(deepcopy(self.launch), **change)
        doc["review"]["critical"] = {"by": "independent reviewer", "notes": "independent critical pass"}
        path = self.root / f"{name}.json"
        path.write_text(json.dumps(doc))
        return str(path)

    def test_reviewed_launch_and_rulings_are_packaged_byte_identically(self):
        rulings = (self.root / "rulings.json").read_bytes()
        result = self.run_plan("good", launch=self.reviewed("ok"), rulings=str(self.root / "rulings.json"),
                               rulings_sha256=hashlib.sha256(rulings).hexdigest())
        with zipfile.ZipFile(result["package"]) as z:
            prefix = self.bp.NAME + "/"
            self.assertEqual(z.read(prefix + "dm-rulings/rulings.json"), rulings)
            self.assertEqual(z.read(prefix + "world/launch-edition-1.json"), Path(self.root / "ok.json").read_bytes())
            manifest = json.loads(z.read(prefix + "PACKAGE.json"))
        self.assertFalse(manifest["active"])
        self.assertIn("dm-rulings/rulings.json", manifest["files"])

    def test_launch_changes_and_bad_rulings_are_refused(self):
        refusals = (
            ("subset", dict(launch=self.reviewed("subset", origins=self.launch["origins"][:1])), "beyond its review"),
            ("manifest", dict(launch=self.reviewed("manifest", manifest="1" * 64)), "beyond its review"),
            ("digest", dict(rulings=str(self.root / "rulings.json"), rulings_sha256="0" * 64), "digest mismatch"),
        )
        for name, extra, message in refusals:
            with self.subTest(name), self.assertRaises(SystemExit) as caught:
                self.run_plan(name, **extra)
            self.assertIn(message, str(caught.exception))
            self.assertFalse((self.root / name / (self.bp.NAME + ".zip")).exists())
        single = self.root / "single.json"
        single.write_text(json.dumps(self.launch))
        with self.assertRaises(SystemExit) as caught:
            self.run_plan("single", launch=str(single))
        self.assertIn("two distinct review passes", str(caught.exception))
        with self.assertRaises(SystemExit):
            self.run_plan("inside", rulings=str(Path(self.bp.ROOT) / "README.md"))

    def test_procedures_and_host_tool_come_from_the_distribution(self):
        result = self.run_plan("tools")
        with zipfile.ZipFile(result["package"]) as z:
            prefix = self.bp.NAME + "/"
            self.assertEqual(z.read(prefix + "host_session.py"), b"# host tool")
            self.assertEqual(z.read(prefix + "BETA-LAUNCH.md"), b"# BETA-LAUNCH.md")
        fake_distribution(self.root / "other.zip", fingerprint="e" * 64)
        with self.assertRaises(SystemExit) as caught:
            self.run_plan("runtime", distribution=str(self.root / "other.zip"))
        self.assertIn("different runtime", str(caught.exception))

    def test_a_rebuild_carries_the_world_and_rulings_byte_identically(self):
        first = self.run_plan("first", launch=self.reviewed("ok"), rulings=str(self.root / "rulings.json"))
        fake_distribution(self.root / "Caldris-Beta-0.1-Host-Candidate-1.zip", tool=b"# newer host tool")
        rebuilt = dict(distribution=str(self.root / "Caldris-Beta-0.1-Host-Candidate-1.zip"),
                       from_package=first["package"], from_package_sha256=first["sha256"])
        second = self.run_plan("second", base=rebuilt)
        carried = {k: v for k, v in first["files"].items() if k.startswith(self.bp.CARRIED)}
        self.assertEqual({k: v for k, v in second["files"].items() if k.startswith(self.bp.CARRIED)}, carried)
        self.assertIn("dm-rulings/rulings.json", carried)
        self.assertNotIn("Caldris-Beta-0.1-Host-Candidate-0.zip", second["files"])
        for name, extra in (("wrong-sha", dict(rebuilt, from_package_sha256="0" * 64)),
                            ("mixed", dict(rebuilt, rulings=str(self.root / "rulings.json")))):
            with self.subTest(name), self.assertRaises(SystemExit):
                self.run_plan(name, base=extra)

