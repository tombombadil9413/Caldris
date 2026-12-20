"""Pin the player's original file in the source tree, without conversion or resampling."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine import image_prompt


def pin(source, root=ROOT):
    data = source.read_bytes()
    if data.startswith(b"\xff\xd8\xff"):
        ext = "jpg"
    elif data.startswith(b"\x89PNG\r\n\x1a\n"):
        ext = "png"
    elif data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        ext = "webp"
    else:
        raise ValueError("expected the original JPEG, PNG or WebP file")
    profile_path = root / image_prompt.PROFILE
    profile = image_prompt.read_profile(profile_path.read_bytes())
    path = f"dm/styles/{image_prompt.DEFAULT}.{ext}"
    anchor = dict(path=path, sha256=hashlib.sha256(data).hexdigest())
    if profile["primary_anchor"] not in (None, anchor):
        raise ValueError("a different primary reference is already pinned")
    target = root / path
    if target.exists():
        if target.read_bytes() != data:
            raise ValueError("the reference path already contains different bytes")
    else:
        with target.open("xb") as f:
            f.write(data)
    profile["primary_anchor"] = anchor
    profile_path.write_text(json.dumps(profile, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return anchor


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    print(json.dumps(pin(parser.parse_args().source)))
