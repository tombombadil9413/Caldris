"""M8 build compatibility: published M7.x checkpoints stay readable; M8 bundles carry the mapping registry."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine import kernel, portable

M72 = ROOT / "checkpoint/Caldris-6.0-master-M7.2-staging.zip"
M72_SHA = "bcbf31f5dd083c1a869d9b29cc370b8f0412d998fe856646c4461443e2b78e45"


class Compatibility(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def test_m72_checkpoint_restores_and_reexports_as_m8(self):
        out = portable.verified_restore(M72, self.root / "s", M72_SHA)
        self.assertEqual((out["build"], out["legacy"]), (portable.M72_BUILD, False))
        self.assertEqual(out["runtime"]["sha256"], "b4d110c641e60d47e6c8fb8d592d667a05ecb2b9c7b42f81e4f81ca4823d55be")
        db = kernel.connect(self.root / "s/state.sqlite")
        try:
            receipt = portable.export(db, self.root / "m8.zip")
        finally:
            db.close()
        with ZipFile(self.root / "m8.zip") as z:
            manifest = json.loads(z.read("manifest.json"))
        self.assertEqual(manifest["build"], portable.BUILD)
        self.assertIn("engine/catalogue_map.py", manifest["digests"])
        again = portable.verified_restore(self.root / "m8.zip", self.root / "again", receipt["sha256"])
        self.assertEqual(again["resume"], out["resume"])
        self.assertNotEqual(again["runtime"]["sha256"], out["runtime"]["sha256"])

    def test_m8_bundle_without_registry_is_refused(self):
        portable.verified_restore(M72, self.root / "s", M72_SHA)
        db = kernel.connect(self.root / "s/state.sqlite")
        try:
            portable.export(db, self.root / "m8.zip")
        finally:
            db.close()
        with ZipFile(self.root / "m8.zip") as z, ZipFile(self.root / "cut.zip", "w") as w:
            manifest = json.loads(z.read("manifest.json"))
            del manifest["digests"]["engine/catalogue_map.py"]
            manifest["runtime"] = portable.fingerprint(manifest["digests"])
            for name in z.namelist():
                if name != "engine/catalogue_map.py":
                    w.writestr(name, kernel.encode(manifest) if name == "manifest.json" else z.read(name))
        with self.assertRaisesRegex(ValueError, "layout"):
            portable.restore(self.root / "cut.zip", self.root / "cut")


if __name__ == "__main__":
    unittest.main()
