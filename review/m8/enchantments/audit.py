"""Generate an inventory of the original M8D rows and their required native consumers."""
import csv
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import sys

from engine.bindings import CATALOGUE_BINDINGS, catalogue_effect
from engine.catalogue_integration import archive_files, enchantment_pair, source_text


# Primary remaining dependency for each supported or staged authored effect.
FAMILIES = {
    "Weapon hit or penetration": """
        consecrated_edge ember_edge winter_edge thunder_edge force_edge keen_edge
        piercing_point huntsman_s_point
    """,
    "Scoped checks and circumstances": """
        duskweave unremarkable_finish steady_heart firesafe_apron smith_s_hand winter_lining
        rime_treads mason_s_measure surefoot_sole quiet_sole herbal_lens graft_knife calm_rein
        briar_guard unyielding_shield lens_of_appraisal force_grip
    """,
    "Armor and resistance": "glacial_plate reinforced_harness",
    "Eligible reaction or automatic trigger": """
        mirror_guard clear_thought thermal_shunt deflection_band ghost_edge
        ward_of_the_last_breath fallcatch_ring
    """,
    "Healing or bodily state": """
        merciful_band restorative_reliquary physician_s_rest stasis_casket gill_pendant
        adaptation_cloak
    """,
    "Bounded senses, illusion or light": """
        night_ink darkglass false_face_brooch vanishing_mantle procession_of_echoes
        everglow beacon_lens witness_lamp cinder_compass ore_needle seismic_plate
        wind_vane echo_chamber trail_locket silent_screen mist_cloak unseen_pavilion
    """,
    "Targeted ability or opposed resolution": "dread_seal furnace_scepter disjunction_rod",
    "Authored object, contents or environmental state": """
        hidden_compartment sanitary_vessel purity_basin hearthstone ember_key kiln_heart
        smoke_draw forged_memory solar_crucible cool_cup clear_condenser thawing_clasp
        preserver_chest harbor_anchor plumb_charm mineral_sieve foundation_rune deepwork_frame
        draught_fan dryweave speaking_horn root_hook seed_keeper pollinator_frame orchard_covenant
        living_span true_mark sentinel_chime tempering_frame cold_archive
        hallowed_threshold tempest_bell
    """,
    "Movement or paired gate": "windstep_boots sky_harness sailkeeper threshold_gate",
    "Spatial container": "spatial_pouch spatial_coffer",
    "Bound focus reservoir capacity": "reservoir_i reservoir_ii",
}


# A candidate is independently exercised but still awaits the production event/claim bridge.
CANDIDATES = {
    "enchant.steady_heart": "candidate; pinned Wight fear cause and equipped-lot scope/stacking bridge",
    "enchant.deflection_band": "candidate; incoming physical attack, reaction budget and lot charge",
    "enchant.thermal_shunt": "candidate; reaction before damage, designated fire component and D08 trait",
    "enchant.ward_of_the_last_breath": "candidate; living dying transition, stabilize once and lot charge",
}
SPECIAL_DEPS = {
    "enchant.firesafe_apron": "environmental heat scope plus undefined incidental heat reduction",
    "enchant.forged_memory": "ordinary heat durability provenance; generic exposure is insufficient",
    "enchant.ghost_edge": "sight eligibility and first melee attack identity across unresolved encounter/re-entry",
    "enchant.reservoir_i": "bound storage, donor proof and cap/loss decisions",
    "enchant.reservoir_ii": "bound storage, donor proof, strongest same-vessel and cap/loss decisions",
}
DEPENDENCIES = {
    "Scoped checks and circumstances": "shared equipped/used lot resolver and authored circumstance",
    "Eligible reaction or automatic trigger": "native event identity, event timing and exact lot charge",
    "Healing or bodily state": "specific native bodily or treatment state and time",
    "Bounded senses, illusion or light": "bounded world sensing, light, concealment or illusion primitive",
    "Targeted ability or opposed resolution": "authored item activation, range, target and effect-specific opposition",
    "Authored object, contents or environmental state": "typed persistent object/environment state and exact use",
    "Movement or paired gate": "specific travel/movement or paired placed gate event",
    "Spatial container": "native bound container capacity and nested-spatial prohibition",
}


def read_source(path):
    expected = "4bcbafc024208f264c088ed9b286430131d8a39dd44624c28ead1c93ab0efcd7"
    if sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError("unexpected source archive")
    files = archive_files(path, "MANIFEST.json", "sha256")
    return json.loads(files["enchantments.json"], parse_float=Decimal)["entries"]


def main():
    path = Path("review/Caldris-Enchantments-v0.1.zip")
    authored = read_source(path)
    pairs = [(key, family) for family, names in FAMILIES.items() for key in names.split()]
    groups = {"enchant."+key: family for key, family in pairs}
    if len(authored) != 100 or len(pairs) != len(groups) or set(groups) != {row["id"] for row in authored}:
        raise ValueError((len(authored), set(groups) ^ {row["id"] for row in authored}))
    output = []
    for original in sorted(authored, key=lambda x: x["id"]):
        effect, recipe = enchantment_pair(original)
        program = catalogue_effect(dict(id=effect["id"], version=effect["version"]), effect["data"])
        if (program is not None) != (effect["id"] in CATALOGUE_BINDINGS):
            raise ValueError("mapping source pin did not match")
        key = effect["id"]
        family = groups[key]
        remaining = "" if program else CANDIDATES.get(key) or SPECIAL_DEPS.get(key) or DEPENDENCIES[family]
        output.append(dict(
            enchantment=effect["id"], binding_technique=recipe["id"], revision=effect["version"],
            source_sha256=sha256(source_text(original).encode()).hexdigest(),
            family=family, vessel_class=original["vessel_category"], mode=original["mode"],
            item_capacity=original["item_capacity_cost"], wearer_load=original["personal_arcane_load"]["load"],
            energy=source_text(original["energy"]), unkindled=original["unkindled_use"],
            binding_mp=original["binding"]["mana_cost_provisional"], work_seconds=recipe["data"]["work_seconds"],
            completion_dc=original["binding"]["completion_dc"], exact_bill=source_text(recipe["data"]["inputs"]),
            effect_status="native consumer verified with synthetic bindings" if program else "staged",
            candidate_status="isolated candidate tested" if key in CANDIDATES else "",
            remaining_native_dependency=remaining,
            technique_status="staged; needs reviewed vessel/facility and project procedure",
            effect=original["effect"], limitations=original["limitations"]))
    writer = csv.DictWriter(sys.stdout, fieldnames=list(output[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(output)


if __name__ == "__main__":
    main()
