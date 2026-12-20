"""Isolated M8D programs. Native consumers must supply verified event and vessel facts."""
from dataclasses import dataclass
from hashlib import sha256
import json

from engine import characters, equipment
from engine.resolution import fields, identifier, integer, require


@dataclass(frozen=True)
class Program:
    pin: str
    event: str
    operation: str
    amount: int


PROGRAMS = {
    "enchant.steady_heart": Program(
        "c4c8c4b5f03be67bab91234ce59a929ef96881db817f57e5d8feeda3bed3e6b8",
        "resist_supernatural_fear", "check_bonus", 2),
    "enchant.deflection_band": Program(
        "46f4373ed2dab1697ef7ce42d1639d79a54c4d1fbced281e195736a60a4f12ba",
        "before_physical_attack_roll", "physical_defense", 2),
    "enchant.thermal_shunt": Program(
        "d145d791355a9d2efdbe7f00d4c41c47caf5101f311feed316237371555070d8",
        "before_damage", "component_resistance", 0),
    "enchant.ward_of_the_last_breath": Program(
        "577caac4f91bee1defa012514080c51c59e83b74b203af10cb342939a5819125",
        "enter_dying", "stabilize", 0),
}


@dataclass(frozen=True)
class Event:
    """Engine-supplied facts tied to one event, never decoded from a player claim."""
    id: str
    bearer: str
    phase: str
    reaction_available: bool = False
    living: bool = False
    stabilization_possible: bool = False
    components: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class Energy:
    lot: str
    source: tuple[str, int]
    charges: int
    active: bool


def prepare(db, actor_id, actor, claim, event, *, reviewed_vessels, energy_state=None, used=()):
    """Return a scoped check or a one-event intent. The shared owner commits it atomically.

    Reviewed vessels are explicit (item id, version, equipment position) tuples from an
    eventual native compatibility contract. Energy represents the existing per-lot
    energy projection for this exact lot/ref. This function spends neither charges nor time.
    """
    fields(claim, ("source", "lot"), ("component",))
    ref = claim["source"]
    fields(ref, ("id", "version"))
    program = PROGRAMS.get(ref["id"])
    require(program and type(ref["version"]) is int and ref["version"] == 1,
            "unreviewed enchantment revision")
    stored = characters.record(db, ref, {"enchantment"})
    raw = stored.get("catalogue_source")
    require(isinstance(raw, str) and sha256(raw.encode()).hexdigest() == program.pin,
            "unreviewed enchantment source")
    source = json.loads(raw)
    identifier(event.id)
    require(event.bearer == actor_id and event.phase == program.event, "wrong native event")
    lot = equipment.lot(actor, claim["lot"])
    place = equipment.where(lot)
    vessel = lot["entry"]
    require((vessel["id"], vessel["version"], place) in reviewed_vessels, "incompatible vessel")
    require(equipment.active(lot) and lot["count"] == 1 and ref in lot.get("enchants", ())
            and ref["id"] not in lot.get("disabled", {}), "binding is unavailable")
    require(source["unkindled_use"] == "yes" or actor["aptitude"] == "Kindled", "Kindled effect")
    require(stored["wearer_load"] == source["personal_arcane_load"]["load"]
            and stored["item_capacity"] == source["item_capacity_cost"], "binding capacity differs from source")
    if program.operation == "check_bonus":
        require("component" not in claim, "unexpected component")
        scope = dict(purpose=program.event, skills=("any",), contexts=("resistance",), attributes=None,
                     grant="bonus", amount=program.amount, against="fear", excludes=(), group=None)
        return dict(scope=scope, lot=claim["lot"], source=ref, wearer_load=stored["wearer_load"])

    use = (event.id, actor_id, ref["id"])
    require(use not in used, "same-event effect already used")
    energy = source["energy"]
    charge_cost = energy["cost_per_activation"]
    require(energy_state is not None and energy_state.lot == claim["lot"]
            and energy_state.source == (ref["id"], ref["version"]) and energy_state.active is False,
            "unavailable lot energy")
    require(integer(energy_state.charges, 0, energy["max_charges"]) >= charge_cost, "insufficient charges")
    reaction = program.operation != "stabilize"
    if reaction:
        require(event.reaction_available and actor["resources"]["hp"] > 0
                and actor.get("life", "alive") == "alive", "reaction unavailable")
    else:
        require(event.living and event.stabilization_possible and actor["resources"]["hp"] == 0
                and actor.get("life") == "dying", "no eligible dying transition")
    if program.operation == "component_resistance":
        component = claim.get("component")
        matches = tuple(kind for key, kind in event.components if key == component)
        require(component is not None and matches == ("fire",), "choose a fire component")
        payload = dict(component=component, trait="resistant")
    else:
        require("component" not in claim, "unexpected component")
        payload = dict(amount=program.amount) if reaction else {}
    return dict(use=use, lot=claim["lot"], source=ref, operation=program.operation, payload=payload,
                charge_cost=charge_cost, reaction=reaction, wearer_load=stored["wearer_load"])
