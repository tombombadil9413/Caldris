"""Reproduce the Stream B dependency audit without rewriting the shared ledger.

Run at the repository root:
PYTHONPATH=. python -B review/m8/parallel/codex_ledger_delta.py > review/m8/parallel/codex-ledger-delta.json
"""
from collections import Counter
from decimal import Decimal
from hashlib import sha256
import json

from engine import ancestry, bindings, catalogue_integration as ci, catalogue_map as cm
from review.m8.enchantments.audit import DEPENDENCIES, FAMILIES, SPECIAL_DEPS, read_source
from review.m8.gen_production import ARCHIVE, formula_pins, pins


DOSE_FAMILIES = {
    "clinical, biological or toxin state": """field_clot cleanser insect_balm antivenom_basic water_clear
        cleansing_draught renewal_salve regrowth_elixir venom_veil endurance_elixir""",
    "light, visibility or sound projection": """dusk_eye still_dust clear_ink flash_bead night_salve
        smoke_veil sound_bead shadow_body mirror_skin storm_beacon shadow_pass worldshade""",
    "measured air, falling or movement": """lung_tonic windlift river_breath verdant_adapt arcane_step
        sky_current farstep""",
    "bounded object, terrain or environmental state": """track_chalk resin_patch frost_patch heat_stone
        root_tangle beast_speech firebreak ice_bridge seed_surge force_cell sanctuary_incense winter_seed
        monolith_seal verdant_refuge""",
    "effect-instance dispel opposition and manufacturer snapshot": "ward_break",
    "authenticated area use and target resistance": "fire_burst freeze_burst starfire_ampoule",
    "exact material and duration on a compatible repair": "repair_resin",
    "verified personal MP reservation and actual manufacturing quality": "mana_crystal mana_elixir",
    "pinned full Learned effect and inscription payment": "scroll_light scroll_gust scroll_alarm",
}

ANCESTRY_DEPS = {
    "ancestry.beastkin": "DM active checks, one sense and one locomotion choice",
    "ancestry.draconic": "typed incidental noncombat abrasion required to unlock the package",
    "ancestry.dwarf": "native solid-ground forced displacement call missing, active mineral examination covered",
    "ancestry.elf": "native ordinary dim-light sight required to unlock the package",
    "ancestry.fae_blooded": "observable illusion contradiction and externally imposed supernatural sleep",
    "ancestry.halfling": "actor and gear dimensions versus typed narrow traversal clearance",
    "ancestry.human": "timed relevant residency and a persisted one-use acclimation check",
    "ancestry.mixed_heritage": "creator selection chooses one authored executable package",
    "ancestry.orc": "native ordinary-impact grip loss and foodborne illness opposition",
    "ancestry.riverborn": "baseline voluntary breath duration and duration consumer",
}


def indexed(groups, prefix):
    pairs = [(prefix + name, family) for family, group in groups.items() for name in group.split()]
    out = dict(pairs)
    assert len(out) == len(pairs)
    return out


def binding_rows():
    names = indexed(FAMILIES, "enchant.")
    original = read_source(ARCHIVE.with_name("Caldris-Enchantments-v0.1.zip"))
    assert set(names) == {r["id"] for r in original}
    rows = []
    for src in sorted(original, key=lambda row: row["id"]):
        effect, technique = ci.enchantment_pair(src)
        ident = src["id"]
        live = bindings.catalogue_effect({"id": ident, "version": 1}, effect["data"])
        handler = ("synthetic prebound native" if live else
                   "scoped adapter tested; shared route pending" if ident in bindings.SCOPED_CANDIDATES else "staged")
        bill = src["binding"]
        rows.append(dict(id=ident, technique=technique["id"], family=names[ident], effect=handler,
                         source_sha256=sha256(ci.source_text(src).encode()).hexdigest(),
                         dependency=None if live else SPECIAL_DEPS.get(ident, DEPENDENCIES.get(names[ident])),
                         technique_status="staged; facility and compatibility must be reviewed",
                         inspiration=effect["dependencies"], prerequisites=dict(
                             natural_int=src["min_natural_int"], skill=bill["check_skill"],
                             trained=bill["requires_enchanting_proficiency"], known_independent_technique=True,
                             check_attribute=bill["check_attribute"], skill_rank_minimum=bill["skill_rank_minimum"]),
                         materials=technique["data"]["inputs"], material_units=[r["unit"] for r in bill["materials_provisional"]],
                         work_seconds=technique["data"]["work_seconds"], dc=bill["completion_dc"],
                         mp=bill["mana_cost_provisional"], capacity=src["item_capacity_cost"],
                         personal_load=src["personal_arcane_load"]["load"], vessel=src["vessel_category"],
                         energy=src["energy"], unkindled=src["unkindled_use"]))
    return rows


def consumable_rows():
    names = indexed(DOSE_FAMILIES, "consumable.")
    files = ci.archive_files(ARCHIVE, "MANIFEST.json", "files")
    source = json.loads(files["consumables.json"], parse_float=Decimal)
    assert set(names) == {r["id"] for r in source} - cm.CONSUMABLE_PROGRAMS.keys()
    _, omitted = formula_pins()
    rows = []
    for src in sorted(source, key=lambda row: row["id"]):
        ident, formula = src["id"], src["production"]["recipe_id"]
        native = cm.CONSUMABLE_PROGRAMS.get(ident)
        status = ("mapped partial" if native and native["blocked"] else "mapped native" if native else
                  "native repair consumer; compatible recipe exercised on synthetic workshop" if ident == "consumable.repair_resin" else
                  "adapter tested; DM route pending" if ident in cm.AREA_DOSES else "staged")
        rows.append(dict(id=ident, family=names.get(ident, "existing native effect"), use=status,
                         blocked_facets=native["blocked"] if native else {},
                         source_sha256=sha256(ci.source_text(src).encode()).hexdigest(),
                         formula=formula, formula_status="staged" if formula in omitted else "native formula",
                         formula_blockers=omitted.get(formula, [])))
    return rows


def main():
    craft, craft_omitted = pins()
    assert not craft_omitted and craft.keys() == cm.CRAFT.keys()
    enchantments, doses = binding_rows(), consumable_rows()
    assert len(enchantments) == len({row["technique"] for row in enchantments}) == 100 and len(doses) == 80
    ancestries = [dict(id=key, source_sha256=pin, creator_available=key not in ancestry.BLOCKED,
                       opposition_adapter=key in ("ancestry.dwarf", "ancestry.orc", ancestry.MIXED),
                       dependency=ANCESTRY_DEPS[key]) for key, pin in sorted(ancestry.PINS.items())]
    print(json.dumps(dict(base="8d5e4b90328de7d43299d6b83750a85ab3ad021b", manufacturing_plans=len(craft),
                          effect_totals=dict(Counter(r["effect"] for r in enchantments)),
                          consumable_totals=dict(Counter(r["use"] for r in doses)),
                          ancestry=ancestries, enchantments_and_binding_bills=enchantments, consumables=doses), indent=2))


if __name__ == "__main__":
    main()
