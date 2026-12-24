"""Generate the reviewed production pins in engine/catalogue_map.py: manufacturing recipes (P1), formulas (P2).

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
from decimal import Decimal  # noqa: E402

ARCHIVE = ROOT / "review/Caldris-Final-Catalogue-Additions-v0.1.zip"
BEGIN, END = "# BEGIN GENERATED CRAFT PINS\n", "# END GENERATED CRAFT PINS\n"
ABEGIN, AEND = "# BEGIN GENERATED ALCHEMY PINS\n", "# END GENERATED ALCHEMY PINS\n"
CBEGIN, CEND = "# BEGIN GENERATED CONSUMABLE PINS\n", "# END GENERATED CONSUMABLE PINS\n"


def consumable_pins():
    """Digests for the hand-reviewed use programs (catalogue_map.CONSUMABLE_PROGRAMS); the review is the table."""
    from engine.catalogue_map import CONSUMABLE_PROGRAMS
    rows = {x["id"]: x for x in json.loads(ci.archive_files(ARCHIVE, "MANIFEST.json", "files")["consumables.json"], parse_float=Decimal)}
    return {k: hashlib.sha256(ci.source_text(rows[k]).encode()).hexdigest() for k in sorted(CONSUMABLE_PROGRAMS)}


def formula_pins():
    """Formulas whose consumable terms the engine honours exactly; the plan check itself is alchemy_plan."""
    out, excluded = {}, {}
    for src in json.loads(ci.archive_files(ARCHIVE, "MANIFEST.json", "files")["consumables.json"], parse_float=Decimal):
        p = src["production"]
        scroll = src["scroll_spell_id"] is not None   # its mana is the spell's own cost (player ruling, DECISIONS.md)
        reasons = [why for ok, why in (
            (not scroll or p["production_mana_cost_draft"] is None and p["requires_qualified_magical_source"], "unreviewed scroll terms"),
            (p["energy_reservation"] is None, "energy reservation needs a stored-energy program"),
            (scroll or isinstance(p["production_mana_cost_draft"], int), "no production mana terms"),
            (scroll or p["requires_qualified_magical_source"] == bool(p["production_mana_cost_draft"]), "magical source without mana"),
            (p["batch_additional_work_fraction"] == Decimal("0.6"), "nonstandard batch fraction"),
            (src["quantity_per_batch_unit"] == 1 and src["quality"] == "standard", "nonstandard unit or quality")) if not ok]
        if reasons:
            excluded[p["recipe_id"]] = reasons
        else:
            out[p["recipe_id"]] = hashlib.sha256(ci.source_text(src).encode()).hexdigest()
    return dict(sorted(out.items())), excluded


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


def block(found, begin=BEGIN, end=END, name="CRAFT"):
    body = "".join(f'    "{k}": "{v}",\n' for k, v in found.items())
    return begin + name + ".update({\n" + body + "})\n" + end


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
    formulas, fexcluded = formula_pins()
    new = block(formulas, ABEGIN, AEND, "ALCHEMY")
    if ABEGIN in updated:
        updated = updated.replace(updated[updated.index(ABEGIN):updated.index(AEND) + len(AEND)], new)
    else:
        anchor = "def alchemy_plan(ref, data, formula):"
        updated = updated.replace(anchor, new + "\n\n" + anchor)
    consumables = consumable_pins()
    new = block(consumables, CBEGIN, CEND, "CONSUMABLE_PINS")
    updated = updated.replace(updated[updated.index(CBEGIN):updated.index(CEND) + len(CEND)], new)
    if "--check" in sys.argv:
        sys.exit(0 if updated == text else 1)
    path.write_text(updated)
    print(json.dumps({"pinned": len(found), "excluded": excluded, "formulas": len(formulas), "formulas_excluded": fexcluded, "consumable_programs": len(consumables)}, indent=1))
