"""Generate the reviewed manufacturing-recipe pins in engine/catalogue_map.py (batch P1).

Pins each manufacturing recipe by the sha256 of the catalogue_source text the importer stores, built by the same
production_records() path from the pinned archive. A recipe whose terms the engine cannot honour exactly is left
out and listed, so it fails closed. Deterministic: rerunning on the same archive rewrites an identical block.

Usage: python -B review/m8/gen_production.py [--check]"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine import catalogue_integration as ci  # noqa: E402
from engine.characters import SKILLS  # noqa: E402
from engine.equipment import QUALITIES  # noqa: E402
from engine.catalogue_map import EXACT_BATCH  # noqa: E402

ARCHIVE = ROOT / "review/Caldris-Final-Catalogue-Additions-v0.1.zip"
BEGIN, END = "# BEGIN GENERATED CRAFT PINS\n", "# END GENERATED CRAFT PINS\n"


def pins():
    raw = {r["id"]: r for r in json.loads(ci.archive_files(ARCHIVE, "MANIFEST.json", "files")["recipes.json"])}
    out, excluded = {}, {}
    for record in ci.production_records(ci.archive_files(ARCHIVE, "MANIFEST.json", "files")):
        if record["kind"] != "recipe" or record["id"] not in raw:
            continue  # alchemical formulas and binding techniques are separate batches
        src = raw[record["id"]]
        reasons = [why for ok, why in (
            (src["skill"] in SKILLS, f"skill {src['skill']!r} is not in the registry"),
            (src["batch_rule"] == EXACT_BATCH, "nonstandard batch rule"),
            (src["byproducts"] == [], "byproducts need a salvage schedule"),
            (len(src["outputs"]) == 1, "multiple outputs"),
            (src["base_quality"] == "standard", "nonstandard base quality"),
            (src["quality_dc_modifiers"] == dict(zip(QUALITIES, (-4, -2, 0, 3, 6, 9))), "nonstandard quality DCs"),
            (record["version"] == 1, "revision other than 1")) if not ok]
        if reasons:
            excluded[record["id"]] = reasons
        else:
            out[record["id"]] = hashlib.sha256(record["data"]["catalogue_source"].encode()).hexdigest()
    return dict(sorted(out.items())), excluded


def block(found):
    body = "".join(f'    "{k}": "{v}",\n' for k, v in found.items())
    return BEGIN + "CRAFT.update({\n" + body + "})\n" + END


if __name__ == "__main__":
    found, excluded = pins()
    path = ROOT / "engine/catalogue_map.py"
    text = path.read_text()
    new = block(found)
    if BEGIN in text:
        current = text[text.index(BEGIN):text.index(END) + len(END)]
        updated = text.replace(current, new)
    else:
        anchor = "def production_plan(ref, data):"
        updated = text.replace(anchor, new + "\n\n" + anchor)
    if "--check" in sys.argv:
        sys.exit(0 if updated == text else 1)
    path.write_text(updated)
    print(json.dumps({"pinned": len(found), "excluded": excluded}, indent=1))
