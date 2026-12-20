"""Default illustration and portable DM contract, including previous archive layout."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine import image_prompt as images, kernel, portable
from authoring.pin_style_anchor import pin


def cli(reader, cwd, **request):
    result = subprocess.run([sys.executable, "-B", reader / "caldris.py", "image-prompt", "-"],
                            cwd=cwd, input=json.dumps(request), text=True, capture_output=True)
    if result.returncode:
        raise AssertionError(result.stderr)
    return json.loads(result.stdout)


class ImagePrompt(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.profile = images.read_profile((ROOT / images.PROFILE).read_bytes())

    def test_scene_without_game_access(self):
        q = dict(request="Generate this scene as an image", scene="A single boat at dawn.")
        reply = cli(ROOT, self.root, **q)
        self.assertEqual(list(self.root.iterdir()), [])
        self.assertEqual(reply["style"], "caldris_default")
        self.assertEqual(reply["primary_anchor"], self.profile["primary_anchor"])
        self.assertIn(q["scene"], reply["prompt"])
        self.assertIn(self.profile["brief"], reply["prompt"])
        self.assertNotIn(self.profile["reference_description"], reply["prompt"])
        self.assertNotIn("stone room", reply["prompt"])

    def test_overrides_expire_and_exclude_default(self):
        q = dict(request="An illustration of a compass", format="item")
        for style in ("woodblock print on rice paper", "none"):
            reply = images.build(dict(q, style=style))
            self.assertEqual(reply["style"], style)
            self.assertIsNone(reply["primary_anchor"])
            self.assertNotIn(self.profile["brief"], reply["prompt"])
            if style != "none":
                self.assertIn(style, reply["prompt"])
        for request in ("Render this in watercolor", "A portrait, style: ink wash",
                        "Make it pixel art", "Create a watercolor portrait", "Draw it in a woodblock style",
                        "Draw this in the style of an illuminated manuscript"):
            reply = images.build(dict(request=request))
            self.assertNotEqual(reply["style"], images.DEFAULT)
            self.assertIsNone(reply["primary_anchor"])
            self.assertNotIn(self.profile["brief"], reply["prompt"])
        self.assertEqual(images.build(q)["style"], images.DEFAULT)

    def test_technical_intent_and_explicit_choices(self):
        for request, kind in (("Draw a map of town", "map"), ("Show this as a diagram", "diagram"),
                              ("Create an inventory screen", "ui"), ("Character sheet", "ui")):
            reply = images.build(dict(request=request))
            self.assertEqual((reply["format"], reply["style"], reply["primary_anchor"]), (kind, None, None))
            self.assertNotIn(self.profile["brief"], reply["prompt"])
        q = dict(request="An explorer reading a map", scene="A charcoal diagram on a wall.")
        self.assertEqual(images.build(q)["style"], images.DEFAULT)
        self.assertEqual(images.build(dict(q, format="ui"))["style"], None)
        self.assertEqual(images.build(dict(q, format="map", style="linework"))["style"], "linework")
        self.assertEqual(images.build(dict(q, format="diagram", style=images.DEFAULT))["style"], images.DEFAULT)

    def test_rejects_raw_context_and_invalid_fields(self):
        for change in (dict(request=" "), dict(scene={}), dict(style=[]), dict(format="unsupported"),
                       dict(dm_only="hidden"), dict(guard={}), dict(primary_anchor="../state.sqlite")):
            with self.assertRaises(ValueError):
                images.build({"request": "Draw it", **change})
        for path in ("../art.jpg", "state.sqlite", "/etc/passwd"):
            with self.assertRaises(ValueError):
                images.read_profile(json.dumps(dict(self.profile, primary_anchor={
                    "path": path, "sha256": "a" * 64})))

    def export(self, name):
        dbfile = self.root / (name + ".sqlite")
        kernel.init(dbfile)
        db = kernel.connect(dbfile)
        try:
            return portable.export(db, self.root / name)
        finally:
            db.close()

    def test_portable_reader_and_previous_build(self):
        receipt = self.export("save.zip")
        slot = self.root / "slot"
        portable.verified_restore(self.root / "save.zip", slot, receipt)
        self.assertEqual(cli(slot, self.root, request="Draw the scene"),
                         images.build(dict(request="Draw the scene")))
        with ZipFile(self.root / "save.zip") as src, ZipFile(self.root / "old.zip", "x") as old:
            manifest = json.loads(src.read("manifest.json"))
            self.assertIn(images.PROFILE, manifest["digests"])
            self.assertIn("engine/image_prompt.py", manifest["digests"])
            self.assertIn(b"caldris_default", src.read("dm/PROTOCOL.md"))
            removed = {images.PROFILE, "engine/image_prompt.py"}
            if self.profile["primary_anchor"]:
                removed.add(self.profile["primary_anchor"]["path"])
            for member in removed:
                del manifest["digests"][member]
            for name in manifest["digests"]:
                old.writestr(name, src.read(name))
            manifest["runtime"] = portable.fingerprint(manifest["digests"])
            manifest["build"] = portable.M80_BUILD
            old.writestr("manifest.json", kernel.encode(manifest))
        self.assertEqual(portable.restore(self.root / "old.zip", self.root / "old")["build"], portable.M80_BUILD)

    def test_anchor_survives_transfer_and_corruption_is_rejected(self):
        # Exercise packaging with inert test bytes, independent of the artwork.
        local = self.root / "source"
        (local / "dm/styles").mkdir(parents=True)
        for name in ("engine", "catalogues", "caldris.py", "dm/PROTOCOL.md"):
            (local / name).symlink_to(ROOT / name)
        for path in ROOT.glob("*.md"):
            (local / path.name).symlink_to(path)
        data = b"\x89PNG\r\n\x1a\ntest-only reference bytes"
        source = self.root / "original.png"
        source.write_bytes(data)
        name = "dm/styles/caldris_default.png"
        (local / images.PROFILE).write_text(json.dumps(dict(self.profile, primary_anchor=None)))
        anchor = pin(source, local)
        self.assertEqual(anchor, dict(path=name, sha256=portable.sha(data)))
        self.assertEqual(pin(source, local), anchor)
        source.write_bytes(data + b"different")
        with self.assertRaisesRegex(ValueError, "already pinned"):
            pin(source, local)
        with patch.object(portable, "ROOT", local):
            receipt = self.export("anchored.zip")
        slot = self.root / "anchored"
        portable.verified_restore(self.root / "anchored.zip", slot, receipt)
        self.assertEqual((slot / name).read_bytes(), data)
        self.assertEqual(cli(slot, self.root, request="Paint a horse")["primary_anchor"], anchor)
        (slot / name).write_bytes(b"changed")
        with patch.object(images, "ROOT", slot):
            with self.assertRaisesRegex(ValueError, "checksum"):
                images.build(dict(request="Paint a horse"))
            self.assertIsNone(images.build(dict(request="Paint a horse", style="mosaic"))["primary_anchor"])
