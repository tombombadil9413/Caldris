"""Executable binding energy and reviewed, vessel-specific experimental procedures."""
from hashlib import sha256
import json

from . import characters as c, equipment as eq, encounter, kernel
from .resolution import boolean, fields, identifier, integer, label, require


# Exact canonical authored rows and reviewed equipment effects.
CATALOGUE_BINDINGS = {
    "enchant.consecrated_edge": ("f71d95b7b8c95227003c0a876aaae6ce90a4b50a5b9c895525333379982187cd",
                                 {"group": "weapon-undead-radiant", "target": "undead",
                                  "component": "radiant", "component_flat": 2}),
    "enchant.huntsman_s_point": ("84a76786fe4539a683d38ac5add6322dff86b8515afd26b0e3988835f0a4e681",
                                 {"group": "weapon-natural-beast-damage", "target": "natural_beast",
                                  "damage_flat": 1}),
    "enchant.keen_edge": ("ceb1ed8d10c0fab7d62833bb99f5741a563a5ff623c8eb919382debd8120cdba",
                          {"group": "edged-weapon-damage", "damage_flat": 1,
                           "damage_types": ("piercing", "slashing")}),
    "enchant.piercing_point": ("3ca9f5cf2fa5dc0d85b9b08bd42a270e6101d1103a3ce89c55bcf18979102792",
                               {"group": "weapon-penetration", "penetration": 1}),
    "enchant.ember_edge": ("78379d555970ba3a13664798630472267af219f9fe04e21711e5f646dda6aa0c",
                           {"group": "weapon-fire-damage", "component": "fire", "dice": (1, 4)}),
    "enchant.winter_edge": ("ecd37664a7c15f424d5db6a8eb3bb48a4f2193363c93dfabacc62a8ae325ef56",
                            {"group": "weapon-cold-damage", "component": "cold", "dice": (1, 4)}),
    "enchant.thunder_edge": ("2abf1663a3783ebfe8ab4d6ce6f001db7e76440f99ea6ef6e01dc9a586f88055",
                             {"group": "weapon-lightning-damage", "component": "lightning", "dice": (1, 4)}),
    "enchant.force_edge": ("73870ac1d24c73aa5956fc0b837867e107863ab495862c8583404a6d0b231f17",
                           {"group": "weapon-force-damage", "component": "force", "dice": (1, 4)}),
    "enchant.reinforced_harness": ("9c0f03bc8d221aa52d285ab0d7b4c8ff048c4efb276093c0e8323fdeaaa8f172",
                                    {"scope": "wearer", "vessel": "armor", "group": "armor-dr", "armor_dr": 1}),
    "enchant.reservoir_i": ("361a61a9caf88fb8ca199d73b82efa61993a4f89e72c4680f7f40bb549f7194b",
                           {"scope": "storage", "vessel": "focus", "group": "bound-storage-i", "reservoir_cap": 4}),
    "enchant.reservoir_ii": ("6481bbadc39d4e7dadbfa06703941a7f7d39135595eb541d981c9c9f75eddb8e",
                            {"scope": "storage", "vessel": "focus", "group": "bound-storage-ii", "reservoir_cap": 10}),
    "enchant.forged_memory": ("50606e82b104bfa849c9fd89534b04ef36a53d077b38e569b7511b9fd2034e91",
                             {"scope": "wearer", "group": "tool-heat-wear", "tool_wear": "ordinary_heat"}),
    "enchant.glacial_plate": ("c621e179d716816a8e477d6746c47fd7452bf12d4addb7222eb42807b38bcff9",
                              {"scope": "wearer", "vessel": "armor", "group": "resist-cold", "resistance": "cold"}),
    "enchant.steady_heart": ("c4c8c4b5f03be67bab91234ce59a929ef96881db817f57e5d8feeda3bed3e6b8",
                            {"scope": "wearer", "group": "supernatural-fear",
                             "worn_effect": ("item.work_tunic", "torso")}),
    "enchant.deflection_band": ("46f4373ed2dab1697ef7ce42d1639d79a54c4d1fbced281e195736a60a4f12ba",
                               {"scope": "wearer", "group": "physical-defense-reaction",
                                "worn_effect": ("item.work_gloves", "gloves"), "event": "physical_attack"}),
    "enchant.ward_of_the_last_breath": ("577caac4f91bee1defa012514080c51c59e83b74b203af10cb342939a5819125",
                                      {"scope": "wearer", "group": "enter-dying",
                                       "worn_effect": ("item.travel_cloak", "shoulders"), "event": "enter_dying"}),
}


REACTION_CANDIDATES = {
    "enchant.mirror_guard": ("f55a6c84264050322769273a6def47e95f3f5ed44f20cd29b7745eb5b7eb172f",
                              dict(scope="wearer", vessel="shield", group="mirror-sight",
                                   event="sight_attack", reaction_location="held")),
    "enchant.clear_thought": ("c49fe9c1adbc16002006e0d261baaa7c1d096ce46e8f49d7d1c063f5ca5f3471",
                               dict(scope="wearer", group="clear-thought", event="magical_resistance",
                                    reaction_location="worn")),
}


def catalogue_effect(ref, data):
    """Resolve only the published revision of an immutable source row."""
    key = ref["id"]
    mapped = CATALOGUE_BINDINGS.get(key)
    if mapped is None and getattr(encounter, "ITEM_REACTION_V2", False):
        mapped = REACTION_CANDIDATES.get(key)
    if mapped is None and getattr(c, "ITEM_SCOPE_CAUSES_V2", False) and key in SCOPED_CANDIDATES:
        pin, form, _, _, _ = SCOPED_CANDIDATES[key]
        mapped = pin, dict(scope="wearer", group=key, scope_form=form)
    if mapped is None or type(ref["version"]) is not int or ref["version"] != 1:
        return None
    pin, effect = mapped
    source = data.get("catalogue_source")
    if not isinstance(source, str) or sha256(source.encode()).hexdigest() != pin:
        return None
    row = json.loads(source)
    require(data["wearer_load"] == row["personal_arcane_load"]["load"]
            and data["item_capacity"] == row["item_capacity_cost"]
            and data["power_source"] == row["energy"]["type"]
            and data["tier"] == row["tier"], "binding energy or capacity mismatch")
    if "reservoir_cap" in effect:
        energy = row["energy"]
        require(energy["storage_mp"] == effect["reservoir_cap"] and energy["initial_mp"] == 0
                and energy["transfer_minutes_per_mp"] == 1 and energy["natural_regeneration"] is False,
                "unreviewed reservoir terms")
    if "event" in effect:
        effect = dict(effect, energy=row["energy"], kindled_only=row["unkindled_use"] != "yes")
        validate_energy(effect["energy"])
    return {"scope": "intrinsic", **effect}


def definition(db, ref):
    data = c.record(db, ref, {"enchantment"})
    effect = catalogue_effect(ref, data) if "catalogue_source" in data else data.get("binding")
    require(effect is not None, "missing executable binding")
    return dict(data, binding=effect)


def require_vessel(db, item, binding):
    effect = binding["binding"]
    if "worn_effect" in effect:
        vessel, slot = effect["worn_effect"]
        data = c.record(db, item["entry"], {"equipment"})
        require(item["entry"] == {"id": vessel, "version": 1}
                and data.get("profile", {}).get("category") == "clothing"
                and (eq.where(item) not in eq.WORN or eq.where(item) == slot), "incompatible worn vessel")
    if "scope_form" in effect:
        require(scope_compatible(db, item, effect["scope_form"], active=False), "incompatible scope vessel")
    if effect.get("reaction_location") == "worn":
        require(scope_compatible(db, item, "clothing", active=False), "incompatible worn vessel")
    if "tool_wear" in effect:
        data = c.record(db, item["entry"], {"equipment"})
        require(data.get("profile", {}).get("category") == "craft_tools", "binding requires a craft tool")
    if "vessel" in effect:
        c.record(db, item["entry"], {effect["vessel"]})
    if effect["scope"] == "intrinsic":
        vessel = c.record(db, item["entry"], {"weapon"})
        if "damage_types" in effect:
            require(vessel["damage_type"] in effect["damage_types"]
                    and vessel.get("profile", {}).get("skill") in ("bladed", "polearms"),
                    "binding requires an edged weapon")


# Hook (a), M8D shared contract v1. Initial integration is a worn work tunic only.
FEAR_CAPABILITY = ("bonus", "resist_supernatural_fear", ("resistance",), "fear", "supernatural_fear")

def item_scope(db, actor, lot_id, ref, purpose):
    """Return one vetted item scope for the shared check resolver."""
    fields(ref, ("id", "version"))
    if getattr(c, "ITEM_SCOPE_CAUSES_V2", False) and ref["id"] in SCOPED_CANDIDATES:
        return scoped_candidate(db, actor, lot_id, ref, purpose, cause=SCOPED_CANDIDATES[ref["id"]][2])
    line = eq.lot(actor, identifier(lot_id))
    require(ref in line.get("enchants", ()), "binding not on the claimed lot")
    vessel = c.record(db, line["entry"], {"equipment"})
    require(line["entry"] == {"id": "item.work_tunic", "version": 1}
            and vessel.get("profile", {}).get("category") == "clothing"
            and eq.where(line) == "torso" and line["count"] == 1, "incompatible worn vessel")
    require(eq.active(line) and ref["id"] not in line.get("disabled", {}), "binding inactive or suppressed")
    require(ref["id"] == "enchant.steady_heart" and type(ref["version"]) is int and ref["version"] == 1,
            "unreviewed item scope revision")
    data = c.record(db, ref, {"enchantment"})
    raw = data.get("catalogue_source")
    require(isinstance(raw, str) and sha256(raw.encode()).hexdigest()
            == "c4c8c4b5f03be67bab91234ce59a929ef96881db817f57e5d8feeda3bed3e6b8",
            "unreviewed item scope source")
    require(data["wearer_load"] == data["item_capacity"] == 2 and data["power_source"] == "self_sustaining",
            "item scope energy or capacity mismatch")
    require(purpose == "resist_supernatural_fear", "no such item scope purpose")
    return dict(purpose=purpose, skills=("any",), contexts=("resistance",), attributes=None,
                grant="bonus", amount=2, against="fear", excludes=(), group=None,
                cause="supernatural_fear", capability=FEAR_CAPABILITY)


# Isolated scoped candidates. They are deliberately absent from CATALOGUE_BINDINGS
# until the shared resolver has a corresponding trusted circumstance.
SCOPED_CANDIDATES = {
    "enchant.duskweave": ("5aa6b3d34845c7e0f6569f617913fda7386f71e7ffd899408052f11454e5f811",
                          "clothing", "visual_stealth_in_partial_concealment_or_dim_light", "active", ("Stealth",)),
    "enchant.quiet_sole": ("36e9923c5559e3170f6037c74864214cd36c528dea9486eee7e14cdbf3d80099",
                           "footwear", "conceal_ordinary_footsteps", "active", ("Stealth",)),
    "enchant.rime_treads": ("a0c6ace7ad5a57c67adc43b16a561ff474df9308c31797b4770955abaff0b176",
                            "footwear", "avoid_slipping_on_ice", "active", ("any",)),
    "enchant.surefoot_sole": ("142ced6e9e6767d875ed1183e431f58d13d8ae7e5757c57fdd699f4a57458025",
                              "footwear", "keep_footing_on_loose_earth_or_gravel", "active", ("any",)),
    "enchant.winter_lining": ("e8d3c1b4c6ac91aff500e4b77f3afc3a0fe073e8d7739feff0e32dde9fe6dd0d",
                              "clothing", "resist_environmental_cold", "resistance", ("any",)),
    "enchant.briar_guard": ("9e1844fc8ef4686343735a3193fc3c886d0c7dd65620b8bc83339ec19391de66",
                            "armor", "resist_ordinary_plant_abrasion", "resistance", ("any",)),
    "enchant.lens_of_appraisal": ("c9300ea6f6f3e09977d13ce6fa4cfdf1118008b139c3d944878ba038cbf7e4de",
                                  "focus", "identify_enchantments_with_focus", "active", ("any",)),
}


def scoped_candidate(db, actor, lot_id, ref, purpose, *, cause):
    """Prepare the exact claim terms after the shared consumer attests the actual circumstance and active use."""
    fields(ref, ("id", "version"))
    require(isinstance(ref["id"], str) and type(ref["version"]) is int and ref["version"] == 1
            and ref["id"] in SCOPED_CANDIDATES, "unreviewed scope revision")
    pin, vessel, expected, context, skills = SCOPED_CANDIDATES[ref["id"]]
    require(purpose == cause == expected, "scope does not cover this native cause")
    line = eq.lot(actor, identifier(lot_id))
    require(ref in line.get("enchants", ()) and line["count"] == 1 and eq.active(line)
            and ref["id"] not in line.get("disabled", {}), "binding is not active on the claimed lot")
    data = c.record(db, ref, {"enchantment"})
    raw = data.get("catalogue_source")
    require(isinstance(raw, str) and sha256(raw.encode()).hexdigest() == pin, "unreviewed scope source")
    source = json.loads(raw)
    require(source["energy"]["type"] == data["power_source"] == "self_sustaining"
            and data["item_capacity"] == source["item_capacity_cost"]
            and data["wearer_load"] == source["personal_arcane_load"]["load"], "scope energy or capacity mismatch")
    require(source["unkindled_use"] == "yes" or actor["aptitude"] == "Kindled", "Kindled scope")
    require(scope_compatible(db, line, vessel, active=True), "incompatible scope vessel")
    return dict(purpose=purpose, skills=skills, contexts=(context,), attributes=None,
                grant="bonus", amount=2, against=None, excludes=(), group=None, cause=cause,
                capability=("bonus", purpose, (context,), None, cause))


def scope_compatible(db, line, vessel, *, active):
    entry = kernel.lookup(db, **line["entry"])
    location = eq.where(line)
    if vessel == "armor":
        return entry["kind"] == "armor" and (not active or location == "torso")
    if vessel == "focus":
        return entry["kind"] == "focus" and (not active or location in eq.HAND)
    if entry["kind"] != "equipment" or entry["data"].get("profile", {}).get("category") != "clothing":
        return False
    if vessel == "footwear":
        return entry["id"] in ("item.leather_boots", "item.soft_shoes") and (not active or location == "feet")
    return not active or location in eq.WORN


def mitigated_wear(db, item, event, points):
    """A local binding protects its own intact vessel, without a character-wide resistance."""
    if event != "ordinary_heat" or item.get("condition", 1) == 0:
        return points
    for ref in item.get("enchants", ()):
        if ref["id"] in item.get("disabled", {}):
            continue
        binding = definition(db, ref)
        if binding["binding"].get("tool_wear") == event:
            require_vessel(db, item, binding)
            return (points + 1) // 2
    return points


def event_charge(db, actor, item, ref, event):
    """Validate one native event against an equipped lot and project its current charge."""
    require(ref in item.get("enchants", ()), "binding not on the claimed lot")
    data = definition(db, ref)
    effect = data["binding"]
    require(effect.get("event") == event, "ineligible item event")
    require_vessel(db, item, data)
    location = eq.where(item)
    if "worn_effect" in effect:
        suitable = location == effect["worn_effect"][1]
    else:
        suitable = location in (eq.HAND if effect.get("reaction_location") == "held" else eq.WORN)
    require(suitable and eq.active(item) and item["count"] == 1
            and ref["id"] not in item.get("disabled", {}), "binding inactive or suppressed")
    require(not effect.get("kindled_only") or actor["aptitude"] == "Kindled", "Kindled effect")
    state = energy_at(db, item, ref)
    require(not state["active"] and state["charges"] >= effect["energy"]["cost_per_activation"],
            "insufficient charges or already active")
    return state


def item_reaction(db, defender, actor, spec, triggers):
    fields(spec, ("lot", "binding"))
    ref = spec["binding"]
    fields(ref, ("id", "version"))
    if ref["id"] == "enchant.mirror_guard":
        trigger = "sight_attack"
        guard = dict(defense=0, disadvantage=True)
    else:
        require(ref["id"] == "enchant.deflection_band", "ineligible item reaction")
        trigger = "physical_attack"
        guard = dict(defense=2)
    require(trigger in triggers, "ineligible item reaction")
    encounter.living(actor, True)
    encounter.turn_available(db, defender, reaction=True)
    item = eq.lot(actor, identifier(spec["lot"]))
    state = event_charge(db, actor, item, ref, trigger)
    return dict(lot=spec["lot"], binding=ref, charge=1, **guard), state


def resistance_reaction(db, ident, actor, spec, *, cause):
    """Prepare Clear Thought for a shared authenticated resistance roll; caller commits exactly once."""
    fields(spec, ("lot", "binding"))
    ref = spec["binding"]
    fields(ref, ("id", "version"))
    require(ref["id"] == "enchant.clear_thought" and cause in ("magical_fear", "magical_confusion"),
            "ineligible resistance reaction")
    encounter.living(actor, True)
    encounter.turn_available(db, ident, reaction=True)
    item = eq.lot(actor, identifier(spec["lot"]))
    state = event_charge(db, actor, item, ref, "magical_resistance")
    return dict(lot=spec["lot"], binding=ref, charge=1, modifier=3), state


def spend_event_charge(actor, guard, state):
    item = eq.lot(actor, guard["lot"])
    item["energy"][guard["binding"]["id"]] = dict(state, charges=state["charges"]-guard["charge"])


def on_dying(db, actor, cause):
    """Use the first eligible worn ward at a true living transition."""
    if cause not in ("lethal_damage", "decisive_dying") or actor.get("life") in ("dying", "dead"):
        return False
    ref = {"id": "enchant.ward_of_the_last_breath", "version": 1}
    candidates = [item for item in actor["gear"] if ref in item.get("enchants", ())]
    for item in sorted(candidates, key=eq.identity):
        if eq.where(item) != "shoulders" or not eq.active(item) or ref["id"] in item.get("disabled", {}):
            continue
        state = energy_at(db, item, ref)
        if state["active"] or not state["charges"]:
            continue
        state = event_charge(db, actor, item, ref, "enter_dying")
        spend_event_charge(actor, {"lot": eq.identity(item), "binding": ref, "charge": 1}, state)
        return True
    return False


def validate_energy(spec):
    mode = spec["type"]
    common = ("type", "requires_personal_mp")
    require(boolean(spec["requires_personal_mp"]) == (mode == "personal_mana"), "invalid energy source")
    if mode == "charges":
        fields(spec, common + ("max_charges", "cost_per_activation", "initial_charges", "recharge_method",
                               "hours_per_charge", "recharge_sequential", "recharge_while_intact_and_inactive"))
        integer(spec["cost_per_activation"], 1, integer(spec["max_charges"], 1))
        integer(spec["hours_per_charge"], 1)
        require(integer(spec["initial_charges"]) == 0 and spec["recharge_method"] == "natural"
                and boolean(spec["recharge_sequential"]) and boolean(spec["recharge_while_intact_and_inactive"]),
                "invalid sequential recharge")
    elif mode == "personal_mana":
        fields(spec, common + ("activation_mp", "vitality_substitution", "reservoir_substitution"))
        integer(spec["activation_mp"], 1)
        require(spec["vitality_substitution"] is False and spec["reservoir_substitution"] is False,
                "personal MP required")
    else:
        require(mode == "self_sustaining", "unmapped energy mode")
        fields(spec, common)


def new_state(db):
    return dict(at=kernel.state(db)["seconds"], charges=0, elapsed=0, active=False)


def validate_state(db, item):
    state = item.get("energy", {})
    require(isinstance(state, dict), "invalid binding energy")
    expected = set()
    for ref in item.get("enchants", []):
        effect = definition(db, ref)["binding"]
        spec = effect.get("energy")
        if not spec:
            continue
        key = ref["id"]
        expected.add(key)
        entry = state.get(key)
        fields(entry, ("at", "charges", "elapsed", "active"))
        integer(entry["at"], 0, kernel.state(db)["seconds"])
        limit = spec.get("max_charges", 0)
        integer(entry["charges"], 0, limit)
        integer(entry["elapsed"], 0, spec.get("hours_per_charge", 1) * 3600 - 1)
        require(entry["charges"] < limit or not entry["elapsed"], "stored excess recharge")
        if boolean(entry["active"]):
            require("event" not in effect, "event binding cannot stay active")
            require(key not in item.get("disabled", {}) and item.get("condition", 1) > 0, "disabled energy use")
    require(state.keys() == expected, "unbound charges")


def energy_at(db, item, ref):
    data = definition(db, ref)["binding"]["energy"]
    state = dict(item["energy"][ref["id"]])
    now = kernel.state(db)["seconds"]
    if data["type"] == "charges" and item.get("condition", 1) > 0 and not state["active"]:
        seconds = state["elapsed"] + now - state["at"]
        count, partial = divmod(seconds, data["hours_per_charge"] * 3600)
        state["charges"] = min(data["max_charges"], state["charges"] + count)
        state["elapsed"] = partial if state["charges"] < data["max_charges"] else 0
    state["at"] = now
    return state


def stop(db, item, key):
    if key in item.get("energy", {}):
        ref = next(r for r in item["enchants"] if r["id"] == key)
        state = energy_at(db, item, ref)
        state["active"] = False
        item["energy"][key] = state


def activate(db, actor, item, ref, rolls):
    key = ref["id"]
    require(eq.active(item) and ref in item.get("enchants", []) and key in item.get("energy", {}),
            "no available activation")
    binding = definition(db, ref)["binding"]
    require(not binding.get("kindled_only") or actor["aptitude"] == "Kindled", "Kindled effect")
    require("event" not in binding, "binding requires its native event")
    state = energy_at(db, item, ref)
    require(not state["active"], "already active")
    energy = binding["energy"]
    if energy["type"] == "charges":
        require(state["charges"] >= energy["cost_per_activation"], "insufficient charges")
        state["charges"] -= energy["cost_per_activation"]
    if energy["type"] == "personal_mana":
        cost = energy["activation_mp"]
        require(actor["aptitude"] == "Kindled" and (c.spendable_mp(actor) or 0) >= cost, "insufficient personal mana")
        actor["resources"]["mp"] -= cost
    success = True
    if "control_dc" in binding:
        view = c.derived(db, actor)
        test = rolls.check("Binding control", "SPI", view["effective"]["SPI"],
                           encounter.rank(actor, "Spiritual Attunement"), 0, binding["control_dc"],
                           dis=view["arcane_status"] in ("unstable", "overloaded", "critical"), who=actor)
        success = test["met_dc"]
    if success:
        item.get("disabled", {}).pop(key, None)
        state["active"] = True
    item["energy"][key] = state
    return dict(activated=success, charges=state["charges"])


def validate_risk(program, refs):
    fields(program, ("review", "vessel", "excess", "severe", "instability"))
    label(program["review"])
    fields(program["vessel"], ("id", "version"))
    refs.append((identifier(program["vessel"]["id"]), integer(program["vessel"]["version"], 1), None))
    integer(program["excess"], 1)
    require(program["severe"] in ("destroy", "ruin_binding"), "missing severe risk result")
    label(program["instability"])


def experiment(db, item, plan, excess, consent):
    risk = plan.get("risk")
    require(risk and item["entry"] == risk["vessel"] and risk["excess"] == excess and not item.get("experiment"),
            "no reviewed overbinding procedure for this vessel")
    require(consent is True, "explicit overbinding consent required")
    require(not item.get("container") and not c.record(db, item["entry"], c.GEAR).get("container"),
            "container experiments require a contents procedure")


def validate_experiment(db, item, excess):
    if "experiment" not in item:
        require(excess <= 0, "unreviewed overcapacity")
        return
    state = item["experiment"]
    fields(state, ("recipe", "instability", "result"))
    from .professions import recipe
    plan = recipe(db, state["recipe"])["production"]
    risk = plan["risk"]
    require(risk["vessel"] == item["entry"] and state["instability"] == risk["instability"]
            and state["result"] == "bound" and plan["binding"] in item["enchants"] and 0 < excess == risk["excess"],
            "invalid experimental result")

# The approved fixed-workshop proposal names this exact synthetic demonstration.
# The production catalogue has no reviewed live technique/station pairing yet.
KEEN_FIXTURE = {"binding": "enchant.keen_edge", "vessel": {"id": "weapon.dagger", "version": 1},
                "facility": "bench"}


def technique_plan(db, ref, data):
    """Resolve the approved fixture pairing from the untouched binding row and exact bill."""
    from decimal import Decimal
    from .catalogue_integration import material_lines
    if ref != {"id": "binding.keen_edge", "version": 1} or not db.execute(
            "SELECT 1 FROM sqlite_schema WHERE type='table' AND name='fixed_facility'").fetchone():
        return None
    binding_ref = {"id": KEEN_FIXTURE["binding"], "version": 1}
    bound = definition(db, binding_ref)
    source = json.loads(bound["catalogue_source"], parse_float=Decimal)
    bill = source["binding"]
    require(data["binding_source"] == binding_ref and source["binding_technique_id"] == ref["id"]
            and data["inputs"] == material_lines(bill["materials_provisional"])
            and data["outputs"] == [] and data["work_seconds"] == int(bill["base_work_hours"] * 3600)
            and data["skill"] == bill["check_skill"], "binding source or bill mismatch")
    plan = dict(type="enchant", attribute=bill["check_attribute"], base_dc=bill["completion_dc"],
                quality_limit="masterwork", mp=bill["mana_cost_provisional"], tier=source["tier"],
                binding=binding_ref, severe="lose_inputs", exceptional="target", extraordinary="target")
    return dict(data, production=plan, requirements=[], facility=KEEN_FIXTURE["facility"],
                reviewed_vessel=KEEN_FIXTURE["vessel"], fixed_required=True)
