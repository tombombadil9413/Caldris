"""M8E batch C1: creature archetypes as pinned, typed sheets.

The authored archive row (pinned at import by catalogue_integration.population_record) supplies every number:
attributes, skill ranks, resources, defenses, natural DR, movement, life and the natural attack. The program table
below adds only what the row states in prose, clause by clause: each ';'-separated clause of special_abilities_text
belongs to exactly one ability, and each ability carries one family code. A changed row changes the clause count
or the digest and fails closed.

Mapped families in C1: TRAIT (typed susceptibility, condition immunity, type-specific DR), LIFE (nonliving, plant,
no bleeding, no breathing), RANK (an unscoped skill rank), NOTE (a restatement of an ordinary rule or a purely
narrative fact that changes no mechanic). Every other family is blocked with its code and stays visible in the
ledger until its batch maps it.
"""
import hashlib
import json
from decimal import Decimal

from . import characters as c, kernel as k
from .resolution import CURRENTS, SKILL_THRESHOLDS, fields, identifier, integer, label, require

PHYSICAL = ("bludgeoning", "piercing", "slashing")
DM_ACTIONS = {"spawn_creature", "creature_reward", "harvest"}
MAPPED = {"TRAIT", "LIFE", "RANK", "NOTE", "MAGIC", "MODE", "RIDER", "GRAPPLE", "RESTRAIN", "DEFEND", "REGEN", "MULTI", "VOLLEY", "HEAL", "CHECK"}
BLOCKED = {
    "C-MAGIC": "innate magical attack or effect: needs a typed creature ability program (C2)",
    "C-MOVE": "movement mode or medium (flight, swim, climb, burrow, passage): no scene geometry",
    "C-CHECK": "scoped skill or resistance modifier: check-scope bridge (C3)",
    "C-SENSE": "special sense: bounded senses batch",
    "C-RIDER": "on-hit rider (poison, chill, numbing): C3",
    "C-GRAPPLE": "grapple at an authored rank, reach or medium: C3",
    "C-RESTRAIN": "restraining ability with its own escape terms: C3",
    "C-CHARGE": "straight-approach charge bonus: no scene geometry",
    "C-PACK": "adjacent-ally bonus: no scene geometry",
    "C-REACH": "authored reach beyond 1 m for engagement: no scene geometry",
    "C-DEFEND": "defensive action or reaction (shell, DR surge, built-in shield): C3",
    "C-MULTI": "multi-target attack action: C3",
    "C-ATTACK": "secondary physical attack profile: C3",
    "C-AREA": "breath or pressure-wave area: R-M8-01 area adapter for creature abilities",
    "C-HEAL": "healing or suppression touch: C3",
    "C-TELEPORT": "teleport: no scene geometry",
    "C-CONCEAL": "concealment, mimicry or illusion: C3 with sight holds",
    "C-OBJECT": "light, ice or ignition affecting objects or terrain: R-M8-03 object state",
    "C-REGEN": "natural recovery or its absence: C3",
    "C-CARRY": "transport or pack capacity: transport rules",
    "C-LOCATION": "location-dependent protection on a called strike: DM context",
    "C-STATE": "trait depending on a state the engine does not record (incorporeal)",
    "C-DM": "adjudicated environmental vulnerability",
    "AUTH-CONFLICT": "the authored attack block contradicts its own prose: needs an authoring revision",
}


def T(*pairs, **kw):
    """Typed traits: T(("fire","resistant"), ...); optional immune_conditions, type_dr, mundane."""
    return dict(traits=dict(pairs), **kw)


RESOLUTIONS = ("defeated", "noncombat")
NONLIVING_WOUNDS = ("structural", "catastrophic")
PD = dict(immune_conditions=("poison", "disease"))      # "immune poison/disease"
POISON = ("poison", "immune")

# id (without "creature."): (ability codes in clause order, a code followed by *n spanning n clauses), extras.
PROGRAMS = {
    "rat": ("RANK C-MOVE", dict(ranks={"Stealth": 2})),
    "fox": ("CHECK C-SENSE", {}),
    "wolf": ("C-PACK", {}),
    "bear": ("GRAPPLE*2", {}),
    "boar": ("C-CHARGE", {}),
    "stag": ("CHECK", {}),
    "lynx": ("RANK MODE", dict(ranks={"Stealth": 3})),
    "eagle": ("MODE*2 C-SENSE", {}),
    "crocodile": ("MODE GRAPPLE", {}),
    "snake": ("RIDER", {}),
    "shark": ("MODE C-SENSE", {}),
    "horse": ("C-CARRY*2", {}),
    "hound": ("CHECK NOTE", {}),
    "raven": ("MODE*2 NOTE", {}),
    "otter": ("MODE NOTE", {}),
    "badger": ("MODE", {}),
    "elk": ("CHECK", {}),
    "panther": ("RANK MODE NOTE", dict(ranks={"Stealth": 3})),
    "mule": ("C-CARRY CHECK", {}),
    "bison": ("C-CHARGE", {}),
    "giant_rat": ("RANK MODE", dict(ranks={"Stealth": 2})),
    "giant_spider": ("RESTRAIN*4", {}),   # M8.3: "web HP4 DR0" is the hold's persistent feature
    "giant_boar": ("C-CHARGE", {}),
    "giant_eagle": ("MODE*2 GRAPPLE", T(partial={"movement while carrying a grappled subject": "C-CARRY"})),
    "giant_crab": ("MODE GRAPPLE", {}),
    "giant_centipede": ("RIDER", {}),
    "giant_frog": ("GRAPPLE*2", {}),
    "giant_lizard": ("MODE C-DM", {}),
    "giant_bat": ("MODE C-SENSE", {}),
    "giant_elk": ("C-REACH CHECK", {}),
    "shade_fox": ("C-CONCEAL*3", {}),
    "lantern_moth": ("C-OBJECT*3", {}),
    "ember_hound": ("TRAIT MAGIC*2", T(("fire", "resistant"))),
    "rime_wolf": ("TRAIT RIDER", T(("cold", "resistant"))),
    "ironback_boar": ("DEFEND", {}),
    "thunderhawk": ("MODE MAGIC", {}),
    "vinecat": ("RESTRAIN", {}),
    "prism_gecko": ("C-TELEPORT*2", {}),
    "mist_stag": ("C-CONCEAL*2", {}),
    "sunwing": ("MODE HEAL*2", {}),
    "glass_serpent": ("TRAIT TRAIT", T(("bludgeoning", "vulnerable"), type_dr={"slashing": 2})),
    "night_owl": ("C-SENSE CHECK", {}),
    "cinder_tortoise": ("TRAIT DEFEND", T(("fire", "resistant"))),
    "frost_hare": ("TRAIT C-OBJECT*2", T(("cold", "resistant"))),
    "stone_ram": ("RANK C-CHARGE*2", dict(ranks={"Athletics": 3})),
    "whisper_ray": ("MODE C-SENSE", {}),
    "orchid_mantis": ("CHECK", {}),
    "folding_hound": ("C-TELEPORT*2", {}),
    "sable_moth_swarm": ("MODE C-CONCEAL NOTE", {}),
    "mercy_serpent": ("C-HEAL*2", {}),
    "skeleton": ("TRAIT LIFE TRAIT", T(POISON, ("bludgeoning", "vulnerable"), no_bleeding=True, **PD)),
    "armored_skeleton": ("TRAIT LIFE NOTE", T(POISON, no_bleeding=True, **PD)),
    "zombie": ("TRAIT LIFE NOTE", T(POISON, no_bleeding=True, **PD)),
    "ghoul": ("RIDER*2", {}),
    "wight": ("TRAIT MAGIC", T(POISON, **PD)),
    "wraith": ("LIFE MODE TRAIT C-MOVE", T(mundane=PHYSICAL)),
    "revenant": ("LIFE TRAIT CHECK NOTE", T(POISON, **PD)),
    "bone_colossus": ("TRAIT TRAIT NOTE", T(POISON, ("bludgeoning", "vulnerable"), **PD)),
    "drowned_dead": ("MODE LIFE GRAPPLE", T(no_bleeding=True, no_breathing=True)),
    "crypt_oracle": ("LIFE MAGIC", {}),
    "clay_servant": ("TRAIT TRAIT", T(POISON, ("bludgeoning", "vulnerable"), no_breathing=True, **PD)),
    "bronze_guard": ("LIFE LIFE DEFEND", T(no_bleeding=True, builtin_shield=2)),
    "stone_golem": ("LIFE TRAIT CHECK", T(POISON, **PD)),
    "iron_golem": ("LIFE TRAIT TRAIT TRAIT", T(POISON, ("slashing", "resistant"), ("lightning", "vulnerable"), **PD)),
    "wood_sentinel": ("LIFE TRAIT NOTE", T(("fire", "vulnerable"))),
    "clockwork_hound": ("LIFE C-SENSE TRAIT", T(("lightning", "vulnerable"))),
    "crystal_sentinel": ("LIFE TRAIT MAGIC", T(("bludgeoning", "vulnerable"))),
    "paper_familiar": ("LIFE MODE TRAIT NOTE", T(("fire", "vulnerable"), partial={"water damage": "C-DM"})),
    "obsidian_sentinel": ("LIFE TRAIT TRAIT LIFE", T(("fire", "resistant"), ("bludgeoning", "vulnerable"), no_bleeding=True)),
    "weaver_automaton": ("LIFE CHECK GRAPPLE", {}),
    "shade_elemental": ("MAGIC*3 C-STATE", {}),
    "radiant_elemental": ("LIFE MAGIC HEAL", {}),
    "flame_elemental": ("LIFE TRAIT MAGIC C-OBJECT", T(("fire", "immune"), ("cold", "vulnerable"))),
    "frost_elemental": ("LIFE TRAIT C-MOVE MAGIC", T(("cold", "immune"), ("fire", "vulnerable"))),
    "stone_elemental": ("LIFE TRAIT C-MOVE*2", T(POISON, **PD)),
    "storm_elemental": ("LIFE MODE TRAIT MAGIC", T(("lightning", "immune"))),
    "verdant_elemental": ("LIFE TRAIT RESTRAIN", T(("fire", "vulnerable"))),
    "arcane_elemental": ("LIFE MAGIC C-TELEPORT*2", {}),
    "cave_troll": ("REGEN*2", T(regen=2)),
    "marsh_hydra": ("MULTI*2", {}),
    "basilisk": ("RESTRAIN NOTE", {}),
    "manticore": ("MODE VOLLEY*2", T(volley=dict(range_m=20, rank=4, dice=(2, 6), type="piercing", sp=3))),
    "mire_lurker": ("MODE GRAPPLE*2", {}),
    "carrion_crawler": ("RIDER*2", {}),
    "mimic": ("C-CONCEAL*2 GRAPPLE", {}),
    "burrow_wyrm": ("MODE C-SENSE", {}),
    "thorn_maw": ("LIFE TRAIT GRAPPLE C-MOVE", T(("fire", "vulnerable"))),
    "mirror_beast": ("C-CONCEAL*2", {}),
    "salt_horror": ("LIFE TRAIT C-DM", T(POISON, partial={"water erosion": "C-DM"}, **PD)),
    "reef_kraken": ("MODE MULTI GRAPPLE NOTE", {}),
    "ash_dragon": ("MODE TRAIT C-AREA*2", T(("fire", "immune"), ("cold", "vulnerable"))),
    "white_dragon": ("MODE TRAIT C-AREA", T(("cold", "immune"), ("fire", "vulnerable"))),
    "storm_dragon": ("MODE TRAIT C-AREA*2", T(("lightning", "immune"))),
    "elder_treant": ("LIFE TRAIT RESTRAIN", T(("fire", "vulnerable"))),
    "phoenix": ("MODE TRAIT HEAL*2", T(("fire", "resistant"))),
    "world_turtle": ("MODE C-LOCATION*3", {}),
    "mirror_sphinx": ("MODE C-CONCEAL*2", {}),
    "astral_colossus": ("LIFE MAGIC C-TELEPORT", {}),
    "abyssal_leviathan": ("MODE C-AREA", {}),
    "night_court_stag": ("C-CONCEAL*2 C-CHECK", {}),
}
# R-M8-08 (d) · authored movement modes: mode -> (metres per round, the media the row restricts it to, or None).
# The first mode is the authored movement_m. A row naming flight or aquatic life without a ground figure has no
# ground speed: that mode fails closed rather than borrowing the best speed. Every other creature walks at movement_m.
F, S, G = "flight", "swim", "ground"
MODES = {
    "eagle": {F: (18, None), G: (4, None)}, "raven": {F: (16, None), G: (3, None)},
    "giant_eagle": {F: (20, None), G: (5, None)}, "giant_bat": {F: (16, None)}, "thunderhawk": {F: (20, None)},
    "sunwing": {F: (16, None)}, "sable_moth_swarm": {F: (12, None)}, "storm_elemental": {F: (20, None)},
    "wraith": {F: (12, None)}, "paper_familiar": {F: (8, None)},
    "ash_dragon": {G: (18, None), F: (24, None)}, "white_dragon": {G: (18, None), F: (24, None)},
    "storm_dragon": {G: (24, None), F: (30, None)}, "phoenix": {G: (24, None), F: (30, None)},
    "mirror_sphinx": {G: (16, None), F: (20, None)}, "manticore": {G: (14, None), F: (18, None)},
    "crocodile": {G: (6, None), S: (12, None)}, "drowned_dead": {G: (8, None), S: (10, None)},
    "giant_crab": {G: (6, None), S: (8, None)}, "mire_lurker": {G: (8, None), S: (12, None)},
    "otter": {G: (8, None), S: (12, None)},
    "abyssal_leviathan": {S: (20, None)}, "shark": {S: (16, None)}, "reef_kraken": {S: (16, None)},
    "whisper_ray": {S: (14, None)}, "world_turtle": {S: (12, None)},
    "giant_lizard": {G: (10, None), "climb": (6, ("rough stone",))},
    "giant_rat": {G: (10, None), "climb": (5, ("rough surfaces",))},
    "lynx": {G: (14, None), "climb": (8, ("suitable surfaces",))},
    "panther": {G: (14, None), "climb": (8, None)},
    "badger": {G: (7, None), "burrow": (2, ("loose soil",))},
    "burrow_wyrm": {G: (12, None), "burrow": (6, ("loose sand", "loose soil"))},
}

# Batch C2 · innate magical abilities. "natural" derives every term from the row's own attack block (resolution
# magical_attack), which matches the prose for these six; the others transcribe a fully specified prose ability.
# Attack abilities roll INT + the authored current rank against magical resistance: the rows state that formula
# explicitly, so no affinity bonus is added (an authored term governs the R-M8-05 default).
NATURAL = ("shade_elemental", "radiant_elemental", "flame_elemental", "frost_elemental", "storm_elemental", "arcane_elemental")
# The attack block names a bite or talon (1d8 piercing, reach 2 m) but resolves it with the prose ability's
# magical terms; neither reading is safe, so the natural attack stays blocked pending an authoring revision.
CONFLICTED = ("ember_hound", "thunderhawk")

# Approved authoring A1, A3 and A5 (DECISIONS.md, 2026-12-20): reviewed revision-2 amendments over the exact pinned
# revision-1 rows. Each names the v1 digest it amends and replaces only the listed fields; the v1 row, record and
# pin are never rewritten, and sheets pinned to v1 keep validating against v1. New spawns use the head revision.
# A2 (paper familiar: flight 8 m only) already holds for v1 and needs no amendment. A3's winged ground speeds are
# approved only if needed: no consumer needs them, so none is authored. A4 stays blocked.
_PHYSICAL = dict(attribute="STR", damage_attribute="STR", mp_cost=0, resolution="physical_attack", skill="Unarmed",
                 skill_rank=3)   # A5: 1d8 piercing, 2 m reach kept from the block; the magical ability is unchanged
AMENDMENTS = {
    "creature.night_owl": dict(authority="A1", text="Flight 18 m; Umbra: sees ordinary darkness 30 m; Stealth rank 4 in flight.",
                               codes="MODE C-SENSE CHECK", modes={F: (18, None)}),
    "creature.world_turtle": dict(authority="A3", text="Amphibious: swim 12 m, ground 4 m; shell DR8 only where shell "
                                  "protects; exposed head and limbs DR2 on justified called strike; no invulnerability.",
                                  modes={S: (12, None), G: (4, None)}),
    "creature.ember_hound": dict(authority="A5", attack=_PHYSICAL),
    "creature.thunderhawk": dict(authority="A5", attack=_PHYSICAL),
}
AMENDMENT_PINS = {   # sha256 of each exact revision-2 row text (amended_row)
    "creature.ember_hound": "b376d355752e2f7fbfbcf42ff891abdb9cd5f996d8be9e897b44019e24dd17e9",
    "creature.night_owl": "206ba0d7737304772fa46e3492f47499335dd941af96c4ec0d16b40e68b5d244",
    "creature.thunderhawk": "9215a6e251090647a98b66eb15b3b540da8a7f861d806b46189700eeaf72c8bd",
    "creature.world_turtle": "b0a5350fff5d5be868208c0ed10bcc7ce94ac8d45b1f9753b3896237b5cfa548",
}


def amended_row(v1_raw, ident):
    """The exact revision-2 row text: the v1 row with only the amendment's fields replaced."""
    from .catalogue_integration import source_text
    spec = AMENDMENTS[ident]
    row = json.loads(v1_raw, parse_float=Decimal)
    require(row["revision"] == 1, "an amendment applies to the reviewed revision 1")
    row["revision"] = 2
    if "text" in spec: row["special_abilities_text"] = spec["text"]
    if "attack" in spec: row["attack"] = dict(row["attack"], **spec["attack"])
    return source_text(row)


def amendment_records(db):
    """The reviewed revision-2 creature records, derived from the imported and pinned revision-1 records."""
    from .catalogue_integration import population_record
    return [population_record(json.loads(amended_row(c.record(db, {"id": ident, "version": 1}, {"creature"})["m6_source"],
                                                     ident), parse_float=Decimal)) for ident in sorted(AMENDMENTS)]


# Batch C3 · on-hit riders of the natural attack, each triggered by HP damage actually dealt to a living target.
# resist: (attribute, DC) of the target's resistance check, or None where the row states no resistance.
#   venom: (count, sides) poison damage once at the start of the target's next turn (rolled then, typed poison).
#   slow: metres off the target's movement until the attacker's next turn starts (the spell slow channel).
#   chill: metres off the target's movement through the target's next turn.
#   numbed: disadvantage on the target's next physically demanding check.
# Same-source riders never stack: they group by creature like spell sources.
RIDERS = {
    "snake": dict(resist=("VIT", 12), venom=(1, 4)),
    "giant_centipede": dict(resist=("VIT", 14), venom=(1, 6)),
    "rime_wolf": dict(resist=None, slow=2),
    "ghoul": dict(resist=("VIT", 15), chill=2),
    "carrion_crawler": dict(resist=("VIT", 15), numbed=True),
}
# C3 · grapples through the ordinary grapple maneuver (opposed STR + Athletics, outcome restrained, normal escape),
# at the authored rank where the row states one (it governs both the grab and the hold against escape), within the
# authored reach, in the authored medium, with the frog's authored pull. A row without a rank uses the sheet rank.
GRAPPLES = {
    "bear": dict(rank=3), "crocodile": dict(rank=3, media=("water",)), "giant_eagle": dict(rank=2),
    "giant_crab": dict(rank=3), "giant_frog": dict(rank=None, reach=5, pull=3), "mire_lurker": dict(rank=3, reach=3),
    "reef_kraken": dict(rank=4), "drowned_dead": dict(rank=2), "mimic": dict(rank=3), "thorn_maw": dict(rank=3, reach=3),
    "weaver_automaton": dict(rank=2),
}
# The resistance skill R-M8-05 calls "appropriate" for a resisted effect, by the attribute the row names.
RESIST_SKILL = {"VIT": "Endurance", "AGI": "Acrobatics", "SPI": "Spiritual Attunement", "STR": "Athletics"}


def _bolt(current, rank, range_m, count, sides, kind, mp):
    return dict(form="attack", current=current, rank=rank, range_m=range_m, dice=(count, sides), type=kind, spi=True,
                mp=mp, rider=None)


ABILITIES = {
    "ember_hound": {"flame": _bolt("Flame", 3, 10, 2, 6, "fire", 4)},
    "thunderhawk": {"lightning": _bolt("Storm", 3, 15, 2, 6, "lightning", 4)},
    "crypt_oracle": {"force": _bolt("Arcane", 4, 15, 3, 6, "force", 7)},
    "crystal_sentinel": {"force": _bolt("Arcane", 4, 10, 2, 6, "force", 4)},
    "astral_colossus": {"force_blast": _bolt("Arcane", 5, 15, 5, 6, "force", 11)},
    # "SPI resistance DC16 or disadvantage next attack": the existing dread condition, resisted with SPI and the
    # resistance skill R-M8-05 names for magic resisted by a creature.
    "wight": {"fear": dict(form="resisted", current="Umbra", range_m=10, dc=16, attribute="SPI",
                           skill="Spiritual Attunement", mp=4, rider="dread", visible=True, against="fear")},
}
# C3 · restraining abilities: a resisted action that leaves each failing target restrained. escape: the authored
# (attribute, skill, DC) of an escape action, or None (the glare states none: it only expires). Concentration holds
# last up to the authored seconds and end with the creature's concentration; the web has no stated duration and
# lasts until escaped or destroyed (M8.3: HP 4 DR 0 as a persistent feature, strike_feature). scene: the existing feature the
# DM must declare present. The glare ends at the end of its target's next turn.
def _hold(current, range_m, attribute, dc, mp, escape, seconds=None, targets=1, scene=None, visible=False, until=None, hp=None):
    return dict(form="restrain", current=current, range_m=range_m, attribute=attribute, dc=dc, mp=mp, escape=escape,
                seconds=seconds, targets=targets, scene=scene, visible=visible, until=until, hp=hp)


HOLD_ABILITIES = {
    "giant_spider": {"web": _hold(None, 5, "AGI", 14, 0, ("STR", "Athletics", 14), hp=4)},
    "vinecat": {"vines": _hold("Verdance", 5, "VIT", 15, 4, ("STR", "Athletics", 15), 60, scene="existing vines")},
    "basilisk": {"glare": _hold("Stone", 10, "VIT", 17, 4, None, visible=True, until="target_turn_end")},
    "verdant_elemental": {"roots": _hold(None, 5, "VIT", 16, 4, ("STR", "Athletics", 16), 60, scene="existing roots")},
    "elder_treant": {"roots": _hold("Verdance", 10, "VIT", 22, 11, ("STR", "Athletics", 22), 60, targets=3, scene="existing roots")},
}
# C3b · defensive actions, multi-target sweeps and touch heals, each transcribed from a fully specified clause.
ACTIONS = {
    "ironback_boar": {"stone_hide": dict(form="surge", current="Stone", mp=4, dr=2)},       # once per encounter
    "cinder_tortoise": {"shell": dict(form="shell", current=None, mp=0, dr=3)},
    "marsh_hydra": {"sweep": dict(form="multi", current=None, count=2, sp=4, adjacent=True, range_m=None)},
    "reef_kraken": {"sweep": dict(form="multi", current=None, count=2, sp=4, adjacent=False, range_m=5)},
    "sunwing": {"heal": dict(form="heal", current="Radiance", range_m=0, dice=(1, 6), mp=2, willing=True)},
    "phoenix": {"heal": dict(form="heal", current="Radiance", range_m=0, dice=(4, 6), mp=11, willing=False)},
    "radiant_elemental": {"heal": dict(form="heal", current="Radiance", range_m=0, dice=(2, 6), mp=4, willing=False)},
}
# C3c · scoped check modifiers. The DM claims a scope for a check whose circumstance it covers (before RNG); the
# engine verifies the creature, skill and kind of check. rank: the stated rank stands in for a lower sheet rank;
# bonus: added. "forced" is the defender's side of a shove (forced movement). mode: the scope needs that mode.
def _scope(skills, contexts, rank=None, bonus=None, mode=None, against=None):
    return dict(skills=skills, contexts=contexts, rank=rank, bonus=bonus, mode=mode, against=against)


SCOPES = {
    "fox": {"scent tracking": _scope(("Survival",), ("active",), rank=2)},
    "stag": {"leaping obstacles": _scope(("Athletics",), ("active",), rank=2)},
    "elk": {"sustained travel": _scope(("Endurance",), ("active", "resistance"), rank=3)},
    "hound": {"scent tracking": _scope(("Survival",), ("active",), rank=3)},
    "mule": {"terrain checks on rocky paths": _scope(("any",), ("active",), bonus=2)},
    "giant_elk": {"against forced movement": _scope(("Athletics",), ("forced",), rank=3)},
    "night_owl": {"in flight": _scope(("Stealth",), ("active",), rank=4, mode="flight")},
    "orchid_mantis": {"in suitable vegetation": _scope(("Stealth",), ("active",), bonus=2)},
    "revenant": {"against fear": _scope(("any",), ("resistance",), bonus=2, against="fear")},
    "stone_golem": {"to forced movement": _scope(("any",), ("forced",), bonus=2)},
    "weaver_automaton": {"for its fixed textile task": _scope(("Artifice",), ("active",), rank=3)},
}


def scoped(db, actor, name, skill, context, against=None):
    """The claimed creature scope's (rank floor, bonus) for this check; refused unless it covers it."""
    spec = ((terms(db, actor) or {}).get("scopes") or {}).get(name)
    require(spec, "no such creature scope")
    require(spec["skills"] == ("any",) or skill in spec["skills"], "scope does not cover this skill")
    require(context in spec["contexts"] and (spec["against"] is None or against == spec["against"]),
            "scope does not cover this kind of check")
    require(spec["mode"] is None or actor["creature"]["mode"] == spec["mode"], "scope needs the creature's " + str(spec["mode"]))
    return spec["rank"] or 0, spec["bonus"] or 0


# R-M8-09(b): "next action/attack/check" riders are spent by the next qualifying act and end with the encounter.
ENCOUNTER_BOUND = ("condition:dread", "condition:hindered", "condition:numbed")
# R-M8-09(d): turn-bound riders end at the declared boundary of the named combatant ("caster" or "target").
TURN_BOUND = {"slow": "caster", "slow:through": "target", "dr:turn": "caster"}
TURN_SECONDS = 6   # the six-second turn-equivalent of R-M8-09(f), used where no turn order exists


def abilities_of(key, src):
    out = {name: dict(spec) for name, spec in ABILITIES.get(key, {}).items()}
    for name, spec in ACTIONS.get(key, {}).items():
        prose = src["special_abilities_text"].replace(" ", "")
        stated = {"surge": lambda: "onceperencounter" in prose and "DRby%d" % spec["dr"] in prose,
                  "shell": lambda: "+%dDR" % spec["dr"] in prose,
                  "multi": lambda: "two" in prose and "%dSP" % spec["sp"] in prose
                  and (spec["range_m"] is None or "within%dm" % spec["range_m"] in prose),
                  "heal": lambda: "%dd%d+SPI" % spec["dice"] in prose and "touched" in prose}[spec["form"]]()
        require(stated and (not spec.get("mp") or "%dMP" % spec["mp"] in prose), "creature source changed: " + name)
        out[name] = dict(spec)
    for name, spec in HOLD_ABILITIES.get(key, {}).items():
        prose = src["special_abilities_text"].replace(" ", "")
        resisted = ("%sresistanceDC%d" % (spec["attribute"], spec["dc"]), "%sDC%d" % (spec["attribute"], spec["dc"]))
        require(any(x in prose for x in resisted) and "%dm" % spec["range_m"] in prose
                and (not spec["mp"] or "%dMP" % spec["mp"] in prose)
                and (not spec["escape"] or "escape%s+%sDC%d" % spec["escape"] in prose)
                and (not spec["seconds"] or "1min" in prose) and (spec["targets"] == 1 or "uptothree" in prose and spec["targets"] == 3)
                and (spec["hp"] is None or "HP%d" % spec["hp"] in prose), "creature source changed: " + name)
        out[name] = dict(spec)
    if key in NATURAL:
        a = src["attack"]
        require(a["resolution"] == "magical_attack" and a["attribute"] == "INT" and a["skill"].startswith("current:")
                and a["damage_attribute"] in ("SPI", None), "unmapped natural magical attack")
        count, sides = integer(a["dice_count"], 0), integer(a["dice_sides"], 0)
        require((count == 0) == (sides == 0) == (a["type"] == "none") == (a["damage_attribute"] is None),
                "inconsistent natural attack damage")
        out["natural"] = dict(form="attack", current=a["skill"][8:], rank=integer(a["skill_rank"], 1, 6),
                              range_m=integer(a["reach_or_range_m"], 1), dice=(count, sides), type=a["type"],
                              spi=a["damage_attribute"] == "SPI", mp=integer(a["mp_cost"], 0),
                              rider="hindered" if key == "shade_elemental" else None)
    for spec in out.values():
        require(spec["current"] in CURRENTS or (spec["current"] is None and spec["form"] in ("restrain", "shell", "multi")),
                "invalid ability current")
        require(spec["form"] != "resisted" or spec["skill"] == RESIST_SKILL[spec["attribute"]], "invalid resistance skill")
    return out


EXTRAS = ("traits", "immune_conditions", "type_dr", "mundane", "no_bleeding", "no_breathing", "ranks", "partial",
          "builtin_shield", "regen", "volley")
TRAITS = ("immune", "resistant", "vulnerable")


def clauses(src):
    return [p.strip() for p in src["special_abilities_text"].split(";")]


def abilities(codes):
    out = []
    for token in codes.split():
        code, _, n = token.partition("*")
        require(code in MAPPED or code in BLOCKED, "unknown creature family")
        out.append((code, int(n or 1)))
    return out


def source(db, ref):
    data = c.record(db, ref, {"creature"})
    require("m6_source" in data, "authored creature archetype required")
    raw = data["m6_source"]
    digest = hashlib.sha256(raw.encode()).hexdigest()
    if ref["version"] == 1:
        pins = json.loads((k.ROOT / "catalogues/m6-pins.json").read_text())
        require(pins.get(ref["id"]) == digest, "unreviewed creature source")
    else:
        require(ref["version"] == 2 and AMENDMENT_PINS.get(ref["id"]) == digest, "unreviewed creature source")
    src = json.loads(raw, parse_float=Decimal)
    require(src["revision"] == ref["version"], "creature revision mismatch")
    return src


def program(ref, src):
    """Fail closed unless every clause of the pinned row is covered, in order, by the reviewed program."""
    key = ref["id"].removeprefix("creature.")
    require(ref["id"].startswith("creature.") and key in PROGRAMS, "creature not mapped")
    codes, extra = PROGRAMS[key]
    amendment = AMENDMENTS.get(ref["id"]) if ref["version"] == 2 else None
    require(ref["version"] == 1 or amendment, "creature revision not mapped")
    require(src["revision"] == ref["version"], "creature revision mismatch")
    if amendment and "codes" in amendment: codes = amendment["codes"]
    require(set(extra) <= set(EXTRAS), "invalid creature program")
    parts = abilities(codes)
    require(sum(n for _, n in parts) == len(clauses(src)), "creature source changed: clause coverage")
    attack = src["attack"]
    fields(attack, ("name", "dice_count", "dice_sides", "type", "reach_or_range_m", "resolution", "attribute", "skill",
                    "skill_rank", "damage_attribute", "action_cost", "mp_cost"))
    require(attack["action_cost"] == 1 and src["scaling"] == "none", "unmapped creature attack economy")
    for kind in extra.get("traits", {}).values():
        require(kind in TRAITS, "invalid creature trait")
    ranks = {s: integer(r, 0, 6) for s, r in src["skill_ranks"].items()}
    for skill, r in extra.get("ranks", {}).items():
        require(skill not in ranks or ranks[skill] <= r, "a stated rank cannot lower the authored rank")
        ranks[skill] = r
    text = clauses(src)
    blocked, i = {}, 0
    for code, n in parts:
        if code in BLOCKED:
            blocked["; ".join(text[i:i + n])] = code
        i += n
    blocked.update(extra.get("partial", {}))
    require((key in HOLD_ABILITIES) == any(code == "RESTRAIN" for code, _ in parts), "creature restraint unmapped")
    scopes = SCOPES.get(key, {})
    require(bool(scopes) == any(c_ == "CHECK" for c_, _ in parts), "creature scope unmapped")
    for name, spec in scopes.items():
        text = src["special_abilities_text"].replace(" ", "")
        require(name.replace(" ", "") in text.lower() and ("rank%d" % spec["rank"] in text if spec["rank"] else "+%d" % spec["bonus"] in text),
                "creature source changed: " + name)
    for code, family in (("DEFEND", ("surge", "shell")), ("MULTI", ("multi",)), ("HEAL", ("heal",))):
        has = any(s["form"] in family for s in ACTIONS.get(key, {}).values()) or (code == "DEFEND" and "builtin_shield" in extra)
        require(has == any(c_ == code for c_, _ in parts), "creature action unmapped")
    require(("regen" in extra) == any(c_ == "REGEN" for c_, _ in parts) and ("volley" in extra) == any(c_ == "VOLLEY" for c_, _ in parts),
            "creature action unmapped")
    prose = src["special_abilities_text"].replace(" ", "")
    if "builtin_shield" in extra: require("built-inshield+%d" % extra["builtin_shield"] in prose, "creature source changed: shield")
    if "regen" in extra: require("regain%dHPatturnstart" % extra["regen"] in prose, "creature source changed: recovery")
    if "volley" in extra:
        v = extra["volley"]
        require("%dm" % v["range_m"] in prose and "AGI+rank%d" % v["rank"] in prose and "%dd%dpierce" % v["dice"] in prose
                and "%dSP" % v["sp"] in prose, "creature source changed: volley")
    if key in CONFLICTED and ref["version"] == 1:
        blocked["natural attack: " + attack["name"]] = "AUTH-CONFLICT"
    else:
        require(attack["resolution"] == "physical_attack" or key in NATURAL, "unmapped natural attack")
    named = sorted({x for x in CURRENTS if x in src["special_abilities_text"].replace(":", " ").split()}
                   | ({attack["skill"][8:]} if attack["skill"].startswith("current:") else set()))
    hp_override = src["resources"]["hp_override"]
    rider = RIDERS.get(key)
    require((rider is not None) == any(code == "RIDER" for code, _ in parts), "creature rider unmapped")
    if rider:
        prose = src["special_abilities_text"]
        stated = [attack["resolution"] == "physical_attack"]
        if rider["resist"]:
            stated.append("%s resistance DC%d" % rider["resist"] in prose or "%s DC%d" % rider["resist"] in prose)
        if "venom" in rider:
            stated.append("%dd%d poison" % rider["venom"] in prose)
        for kind in ("slow", "chill"):
            if kind in rider:
                stated.append("movement -%d m" % rider[kind] in prose)
        require(all(stated), "creature source changed: rider")
    grapple = GRAPPLES.get(key)
    require((grapple is not None) == any(code == "GRAPPLE" for code, _ in parts), "creature grapple unmapped")
    if grapple:
        prose = src["special_abilities_text"].replace("rank ", "rank")
        require((grapple["rank"] is None or "rank%d" % grapple["rank"] in prose)
                and all("%d m" % grapple[x] in prose for x in ("reach", "pull") if x in grapple)
                and ("media" not in grapple or "in water" in prose), "creature source changed: grapple")
    base = integer(src["movement_m"], 0)
    modes = (amendment or {}).get("modes") or MODES.get(key, {G: (base, None)})
    require((key in MODES or "modes" in (amendment or {})) == any(code == "MODE" for code, _ in parts),
            "creature movement modes unmapped")
    require(next(iter(modes.values()))[0] == base and all(
        speed == base or "%d m" % speed in src["special_abilities_text"] for speed, _ in modes.values()),
        "creature source changed: movement modes")
    return dict(scopes={n: dict(v) for n, v in scopes.items()}, builtin_shield=extra.get("builtin_shield", 0), regen=extra.get("regen", 0),
                volley=dict(extra["volley"]) if "volley" in extra else None, grapple=dict(grapple) if grapple else None, rider=dict(rider) if rider else None, modes={m: dict(speed=v, media=list(media) if media else None) for m, (v, media) in modes.items()},
ranks=ranks, blocked=blocked, attack=attack, abilities=abilities_of(key, src), living=src["living"] is True,
                  # R-M8-10: the typed terminal state of a nonliving body at 0 HP (None for a living one)
                  remains=None if src["living"] is True else ("wreck" if src["category"] == "construct" else "destroyed"),
                affinities=named if src["resources"]["mp_max"] else [],
                traits=dict(extra.get("traits", {})), type_dr=dict(extra.get("type_dr", {})),
                mundane=tuple(extra.get("mundane", ())), immune_conditions=tuple(extra.get("immune_conditions", ())),
                no_bleeding=extra.get("no_bleeding", False), no_breathing=extra.get("no_breathing", False),
                hp_max=None if hp_override is None else integer(hp_override, 1),
                movement_m=integer(src["movement_m"], 0), natural_dr=integer(src["natural_dr"], 0),
                reward_xp=integer(src["reward_xp_reference"], 0))


def progress(rank):
    """The character progress record that yields this fixed rank, so every rank path reads creature ranks unchanged."""
    allocated = min(rank, 3)
    return {"allocated": allocated, "earned_units": (SKILL_THRESHOLDS[rank] - SKILL_THRESHOLDS[allocated]) * 3600}


def terms(db, actor):
    """The program of a creature sheet (None for a character)."""
    pin = actor.get("creature")
    return program(pin["entry"], source(db, pin["entry"])) if pin else None


def sheet(db, ref, place, name):
    src = source(db, ref)
    prog = program(ref, src)
    head = db.execute("select version from head where id=?", (ref["id"],)).fetchone()
    require(head and head[0] == ref["version"], "superseded creature revision: spawn the reviewed head")
    stats = {key: integer(v, -3, 7) for key, v in src["attributes"].items()}
    kindled = src["resources"]["mp_max"] > 0
    actor = dict(profile={"name": label(name, 200)}, place=place, relationships=[], stats=stats,
                 aptitude="Kindled" if kindled else "Unkindled", affinities=prog["affinities"], perks=[], gear=[],
                 spells=[], xp=0, bonus_points=0, copper=0, carried_g=0, modifiers={}, rest_seconds=0, rest_until=None,
                 skills={s: progress(r) for s, r in prog["ranks"].items() if r},
                 creature=dict(entry=ref, mode=next(iter(prog["modes"])), rewarded=0, resolution=None, harvested={},
                              attempts=[], work={}, spent=[], burned=False))
    actor["resources"] = dict(c.derived(db, actor)["maxima"])
    return actor, src


def validate(db, ident, actor):
    """Creature sheets: the pinned source governs stats, ranks, aptitude and maxima; no creation budgets apply."""
    pin = actor["creature"]
    fields(pin, ("entry", "mode", "rewarded", "resolution", "harvested", "attempts", "work", "spent", "burned"), ("round_used", "remains"))
    if "round_used" in pin:   # R-M8-09(g): exact share of this round's movement spent in earlier modes
        require(isinstance(pin["round_used"], list) and len(pin["round_used"]) == 2, "invalid movement share")
        num, den = integer(pin["round_used"][0], 1), integer(pin["round_used"][1], 1)
        require(num <= den and db.execute("select 1 from combatant where actor=?", (ident,)).fetchone(), "invalid movement share")
    src = source(db, pin["entry"])
    prog = program(pin["entry"], src)
    require(actor["stats"] == src["attributes"], "creature attributes differ from source")
    # R-M8-10: a nonliving body is active or in its typed terminal state; a biological dying or stable state, or an
    # untyped death from an earlier build, fails closed rather than being silently converted.
    if prog["remains"]:
        require(actor.get("life", "alive") in ("alive", "dead") and ("remains" in pin) == (actor.get("life") == "dead"),
                "nonliving zero-HP state needs adjudication")
    if "remains" in pin:
        require(pin["remains"] == prog["remains"], "invalid nonliving remains")
    require(actor["skills"] == {s: progress(r) for s, r in prog["ranks"].items() if r}, "creature ranks differ from source")
    require(actor["aptitude"] == ("Kindled" if src["resources"]["mp_max"] else "Unkindled")
            and actor["affinities"] == prog["affinities"] and not actor["spells"] and not actor["perks"], "creature magic differs from source")
    require(set(actor["profile"]) == {"name"}, "creature profile is its name")
    label(actor["profile"]["name"], 200)
    require(pin["mode"] in prog["modes"], "unavailable movement mode")
    require(isinstance(pin["spent"], list) and set(pin["spent"]) <= set(prog["abilities"]) and type(pin["burned"]) is bool,
            "invalid creature encounter state")
    integer(pin["rewarded"], 0, prog["reward_xp"])
    if pin["resolution"] is None:
        require(pin["rewarded"] == 0, "a reward needs its resolution")
    else:
        fields(pin["resolution"], ("kind", "challenge"))
        require(pin["resolution"]["kind"] in RESOLUTIONS, "invalid resolution")
        label(pin["resolution"]["challenge"])
    candidates = {h["material_id"]: h for h in src["harvest_candidates"]}
    for material, taken in pin["harvested"].items():
        require(material in candidates, "unknown harvest material")
        integer(taken, 1, _ceiling(candidates[material]))
    require(isinstance(pin["attempts"], list) and all(isinstance(x, list) and len(x) == 3 for x in pin["attempts"]),
            "invalid harvest attempts")
    for material in {x[1] for x in pin["attempts"]}:
        bases = [x[2] for x in pin["attempts"] if x[1] == material]
        require(material in candidates and bases[0] == "" and len(set(bases)) == len(bases), "invalid harvest attempts")
    for material, w in pin["work"].items():
        fields(w, ("harvester", "done", "seconds", "terms"))
        require(material in candidates and 0 < integer(w["done"], 1) < integer(w["seconds"], 2), "invalid harvest work")
    require(actor["xp"] == 0 and actor["bonus_points"] == 0 and actor["copper"] >= 0, "creatures do not progress")


def _ceiling(candidate):
    from . import quantities as q
    return q.amount(q.from_source(candidate["quantity"]))


def zero_hp(db, ident, actor):
    """R-M8-10 at 0 HP: no dying countdown, stabilization, Mend, rest revival or regeneration. A construct is an
    inert wreck, any other nonliving body is destroyed as an active being. It ceases action at once: its holds,
    self-effects and own riders' sources end. Returns the life state to record (always terminal)."""
    from . import adjudication as adj
    from .encounter import stop_effect
    actor["creature"]["remains"] = terms(db, actor)["remains"]
    for row in db.execute("select * from condition_instance where source=? and cause='creature'", (ident,)).fetchall():
        adj.remove_condition(db, row)
    for (key,) in db.execute("select id from effect where caster=? and target=?", (ident, ident)).fetchall():
        stop_effect(db, key)
    for item in actor.pop("delayed", []):   # no poison acts on a body that is no longer active
        db.execute("update scheduled set resolved=1 where id=?", (VENOM_PREFIX + item["id"],))
    return "dead"


def biological(db, actor, what):
    """R-M8-08 (c): ordinary living-target healing, stabilization and natural recovery need a living body."""
    prog = terms(db, actor)
    require(not prog or prog["living"], what + " does not repair a nonliving creature")


def derived_hp(db, actor, formula):
    """Exact authored maximum HP: the override where the archetype gives one, otherwise the shared formula."""
    pin = actor.get("creature")
    if not pin:
        return formula
    src = source(db, pin["entry"])
    override = src["resources"]["hp_override"]
    return formula if override is None else integer(override, 1)


def shelled(db, ident):
    return bool(db.execute("select 1 from effect where target=? and channel='dr:shell'", (ident,)).fetchone())


def natural_attack(db, actor, skill, stat, a, ident=None):
    """The authored natural attack, used whenever a creature attacks without a weapon. Rider terms are declared
    with the attack, before any RNG: the harm terms of delayed venom, and the target's resistance claims.
    profile "volley" selects the manticore's authored ranged attack instead."""
    prog = terms(db, actor)
    require(not (ident and shelled(db, ident)), "withdrawn into its shell: no attack until released")
    if a.get("profile") is not None:
        v = prog["volley"]
        require(a["profile"] == "volley" and v, "unknown natural attack profile")
        require((skill, stat) == ("Archery", "AGI") and not {"rider_harm", "rider_resistance"} & a.keys(), "use the authored volley")
        return {"damage": {"count": v["dice"][0], "sides": v["dice"][1]}, "properties": [], "damage_type": v["type"],
                "reach_m": v["range_m"], "rank": v["rank"], "sp": v["sp"], "profile": {"effective_range_m": v["range_m"]}}
    attack = prog["attack"]
    rider = prog["rider"] or {}
    require(("rider_harm" in a) == ("venom" in rider), "declare harm terms exactly for a venom rider")
    if "rider_harm" in a:
        from .encounter import harm_terms
        harm_terms(a["rider_harm"])
    require("rider_resistance" not in a or rider.get("resist"), "this attack has no resisted rider")
    if "rider_resistance" in a:
        claim(a["rider_resistance"])
    require(attack["resolution"] == "physical_attack", "use creature_ability for this creature's attack")
    require(skill == attack["skill"] and stat == attack["attribute"] == attack["damage_attribute"], "use the authored natural attack")
    return {"damage": {"count": integer(attack["dice_count"], 1), "sides": integer(attack["dice_sides"], 2)},
            "properties": [], "damage_type": attack["type"], "reach_m": integer(attack["reach_or_range_m"], 1)}


def claim(x, *, allow_item=False):
    """Declared resistance terms: the target's claimed check effects, a circumstantial modifier and the circumstance."""
    fields(x, (), ("effects", "modifier", "circumstances", "creature_scope", "trait_scopes"))
    if "modifier" in x: integer(x["modifier"], -20, 20)
    if "circumstances" in x: label(x["circumstances"])
    if "trait_scopes" in x:
        claims = x["trait_scopes"]
        require(isinstance(claims, list) and all(isinstance(t, dict) for t in claims), "invalid trait scope claims")
        require(allow_item or not any("lot" in t for t in claims), "scope does not cover this native cause")
    return x


def resist(db, target, attribute, dc, declared, why, rolls, against=None, *, cause=None, terms=None):
    """A creature-imposed resistance check: the row's attribute and DC, the appropriate resistance skill, and the
    shared check bridge (context "resistance"), so a resistance blessing or tonic the target holds applies."""
    t = terms if terms is not None else resistance_terms(db, target, attribute, dc, declared, why, against, cause)
    return rolls.check(why, attribute, t["attribute_modifier"], t["proficiency"], t["modifier"], dc,
                       adv=t["advantage"], dis=t["disadvantage"])


def resistance_terms(db, target, attribute, dc, declared, why, against, cause=None):
    x = claim(declared or {}, allow_item=cause is not None)
    action = dict(op="check", actor=target, attribute=attribute, skill=RESIST_SKILL[attribute],
                  modifier=x.get("modifier", 0), dc=dc, stakes=why, public=False, context="resistance",
                  circumstances=x.get("circumstances", why), effects=x.get("effects", []),
                  **({"creature_scope": x["creature_scope"]} if "creature_scope" in x else {}),
                  **({"trait_scopes": x["trait_scopes"]} if "trait_scopes" in x else {}),
                  **({"against": against} if against else {}))
    return c.check_terms(db, action, dm=True, cause=cause)


def scene_active(db):
    return bool(db.execute("select active from encounter_guard").fetchone()[0])


def rider_scene(db, ending):
    """R-M8-09(b), before any RNG or payment: an encounter-bound rider needs a declared encounter to end with."""
    require(not ending or scene_active(db), "declare the encounter first: this rider lasts only for the encounter")


def turn_mark(db, key, who, prompt):
    """R-M8-09(d): a combatant's turn-bound state carries no timer. Its expiry is an inert (resolved) anchor whose due
    is the application second, so a boundary that never comes still converts at battle end, as in 09(f). Outside a
    turn order it lasts one turn-equivalent."""
    now = k.state(db)["seconds"]
    if db.execute("select 1 from combatant where actor=?", (who,)).fetchone():
        db.execute("insert into scheduled(id,due,prompt,decision,visible,resolved) values(?,?,'Turn boundary',0,0,1)",
                   ("turn:" + key, now))
        return "turn:" + key
    db.execute("insert into scheduled(id,due,prompt,decision,visible) values(?,?,?,0,0)", (key, now + TURN_SECONDS, prompt))
    return key


def _effect(db, caster, target, entry, channel, power):
    key = __import__("uuid").uuid4().hex
    if channel in ENCOUNTER_BOUND:
        rider_scene(db, True)
        expiry = None
    else:
        expiry = turn_mark(db, key, caster if TURN_BOUND[channel] == "caster" else target, "Private effect expires")
    db.execute("insert into effect values(?,?,?,?,?,?,?,?,?)",
               (key, caster, target, entry["id"], entry["version"], channel, power, 0, expiry))
    return key


def end_turn_marks(db):
    """Battle end (09(d) with 09(f)'s conversion): a turn-bound boundary that can no longer occur becomes a
    world-time boundary one turn-equivalent after application; one already due ends now."""
    from . import adjudication as adj
    from .encounter import stop_effect
    now = k.state(db)["seconds"]
    for table in ("effect", "condition_instance"):
        for row in db.execute("select t.*,s.due from %s t join scheduled s on s.id=t.expiry where t.expiry glob 'turn:*'"
                              % table).fetchall():
            if row["due"] + TURN_SECONDS <= now:
                if table == "effect": stop_effect(db, row["id"])
                else: adj.remove_condition(db, row)
            else:
                db.execute("update scheduled set due=?,resolved=0 where id=?", (row["due"] + TURN_SECONDS, row["expiry"]))


def end_encounter(db):
    """R-M8-09(b): the encounter's termination ends every unspent encounter-bound rider, and once-per-encounter
    uses become available for the next encounter."""
    from .encounter import save, stop_effect
    for (key,) in db.execute("select id from effect where channel in (%s)" % ",".join("?" * len(ENCOUNTER_BOUND)),
                             ENCOUNTER_BOUND).fetchall():
        stop_effect(db, key)
    for (ident,) in db.execute("select id from actor where json_array_length(document,'$.creature.spent')>0").fetchall():
        beast = c.load(db, ident)
        beast["creature"]["spent"] = []
        save(db, ident, beast)


def grapple_terms(db, actor, a):
    """The authored grapple of a creature, checked before the opposed roll. Returns the rank that governs it."""
    prog = terms(db, actor)
    spec = (prog or {}).get("grapple")
    if not spec:
        require(not {"distance_m", "medium", "pull_m"} & a.keys(), "no authored grapple terms for this grappler")
        return None
    require(integer(a.get("distance_m", 1), 0) <= spec.get("reach", 1), "beyond the authored grapple reach")
    require(("medium" in a) == ("media" in spec) and a.get("medium") in spec.get("media", (None,)),
            "declare the authored grapple medium")
    require("pull_m" not in a or "pull" in spec, "this grapple pulls no one")
    if "pull_m" in a: integer(a["pull_m"], 0, spec["pull"])
    opp = a["opposition"]["attacker"]
    require((opp["attribute"], opp["skill"]) == ("STR", "Athletics"), "the authored grapple is STR + Athletics")
    from .encounter import rank
    return spec["rank"] if spec["rank"] is not None else rank(actor, "Athletics")


def grapple_rank(db, actor):
    """The grappler's Athletics rank for holding: the authored grapple rank where the row states one."""
    from .encounter import rank
    spec = (terms(db, actor) or {}).get("grapple")
    return spec["rank"] if spec and spec["rank"] is not None else rank(actor, "Athletics")


def on_hit(db, ident, beast, target, other, a, dealt, rolls):
    """C3: the natural attack's rider, after HP damage was actually dealt to a living target."""
    rider = terms(db, beast)["rider"]
    if not rider or dealt <= 0 or other.get("life", "alive") != "alive":
        return {}
    entry = beast["creature"]["entry"]
    out = {}
    if rider["resist"]:
        attribute, dc = rider["resist"]
        test = resist(db, target, attribute, dc, a.get("rider_resistance"), "Resist " + entry["id"][9:], rolls)
        out["resisted"] = test["met_dc"]
        if test["met_dc"]:
            return out
    if "venom" in rider:
        count, sides = rider["venom"]
        item = dict(id=__import__("uuid").uuid4().hex, source=entry, count=count, sides=sides, harm=a["rider_harm"],
                    applied=k.state(db)["seconds"])
        if db.execute("select 1 from battle").fetchone():
            other.setdefault("delayed", []).append(item)
            out["venom"] = "at the start of the target's next turn"
        else:   # R-M8-09(f): outside combat, six seconds after application
            world_venom(db, item, item["applied"] + TURN_SECONDS)
            other.setdefault("delayed", []).append(item)
            out["venom"] = {"due": item["due"]}
    for kind, channel in (("slow", "slow"), ("chill", "slow:through")):
        if kind in rider:
            _effect(db, ident, target, entry, channel, rider[kind])
            out["slowed_m"] = rider[kind]
    if rider.get("numbed"):
        _effect(db, ident, target, entry, "condition:numbed", 1)
        out["condition"] = "numbed"
    return out


def _venom(db, target, other, item, rolls):
    from .encounter import damage
    if other.get("life", "alive") == "dead":
        return 0
    raw = rolls.dice("Venom", item["count"], item["sides"])
    return damage(db, target, other, [dict(type="poison", raw=raw, armor=False, traits=[])], "poison", item["harm"], rolls)


VENOM_PREFIX = "venom/"


def world_venom(db, item, due):
    """R-M8-09(f): delayed venom on world time is a visible blocking event, settled through `answer` with real RNG."""
    item["due"] = due
    db.execute("insert into scheduled(id,due,prompt,decision,visible) values(?,?,'Delayed venom takes effect',1,1)",
               (VENOM_PREFIX + item["id"], due))


def _split(actor, keep):
    items = actor.pop("delayed", [])
    kept = [item for item in items if keep(item)]
    if kept: actor["delayed"] = kept
    return [item for item in items if not keep(item)]


def battle_end_venom(db, rolls):
    """R-M8-09(f): venom whose target's next turn never came converts to world time, measured from its application
    (never restarted): one already due (or recorded before application seconds were) settles now, before any
    further action; the rest wait for their six-second boundary. A truce cancels nothing."""
    from .encounter import save
    now, dealt = k.state(db)["seconds"], {}
    for (ident,) in db.execute("select id from actor where json_type(document,'$.delayed') is not null order by id").fetchall():
        actor = c.load(db, ident)
        due = _split(actor, lambda item: "due" in item or item.get("applied", now - TURN_SECONDS) + TURN_SECONDS > now)
        for item in actor.get("delayed", []):
            if "due" not in item: world_venom(db, item, item["applied"] + TURN_SECONDS)
        hits = [_venom(db, ident, actor, item, rolls) for item in due]
        save(db, ident, actor)
        if hits: dealt[ident] = hits
    return dealt


def settle_venom(db, event, rolls):
    """The answer to a due venom event: the carrier takes it now."""
    from .encounter import save
    key = event[len(VENOM_PREFIX):]
    row = db.execute("select id from actor where exists (select 1 from json_each(document,'$.delayed') where "
                     "json_extract(value,'$.id')=?)", (key,)).fetchone()
    require(row, "invalid delayed venom")
    actor = c.load(db, row[0])
    item, = _split(actor, lambda item: item["id"] != key)
    dealt = _venom(db, row[0], actor, item, rolls)
    save(db, row[0], actor)
    return {row[0]: [dealt]}


def turn_start(db, ident, rolls):
    """A turn's start: delayed venom resolves; an own-turn DR surge ends; a troll with no fire damage since its
    previous turn regains its authored HP (never vitality debt, never from 0). Venom already on world time waits."""
    from .encounter import save, stop_effect
    actor = c.load(db, ident)
    pending = _split(actor, lambda item: "due" in item)
    dealt = [_venom(db, ident, actor, item, rolls) for item in pending]
    changed = bool(pending)
    if "creature" in actor:
        for (key,) in db.execute("select id from effect where caster=? and channel='dr:turn'", (ident,)).fetchall():
            stop_effect(db, key)
        prog = terms(db, actor)
        if prog["regen"]:
            if not actor["creature"]["burned"] and actor.get("life", "alive") == "alive" and actor["resources"]["hp"] > 0:
                cap = max(0, c.derived(db, actor)["maxima"]["hp"] - actor.get("vitality", 0))
                actor["resources"]["hp"] = min(cap, actor["resources"]["hp"] + prog["regen"])
            actor["creature"]["burned"] = False
            changed = True
    if changed:
        save(db, ident, actor)
    return dealt


def validate_delayed(db, items, carrier=None):
    from .encounter import harm_terms
    require(isinstance(items, list) and items, "invalid delayed venom")
    battle = db.execute("select 1 from battle").fetchone()
    now = k.state(db)["seconds"]
    for item in items:
        fields(item, ("id", "source", "count", "sides", "harm"), ("applied", "due"))
        label(item["id"]); harm_terms(item["harm"])
        # In a battle it waits for the next turn; on world time its event is pending (R-M8-09(f)).
        if "applied" in item: integer(item["applied"], 0, now)
        if "due" in item:
            require(item.get("applied", -1) < item["due"] and db.execute(
                "select 1 from scheduled where id=? and due=? and decision=1 and resolved=0",
                (VENOM_PREFIX + item["id"], item["due"])).fetchone(), "invalid delayed venom")
        else:
            require(battle, "invalid delayed venom")
        prog = program(item["source"], source(db, item["source"]))
        require(prog["rider"] and prog["rider"].get("venom") == (item["count"], item["sides"]), "invalid delayed venom")
        if carrier is not None: injury_eligible(db, carrier, item["harm"])


def injury_eligible(db, actor, terms_):
    """R-M8-08 (c): the declared injury class must suit the target's authored anatomy. Called by every damage
    path before any RNG, action or payment, so an ineligible declaration is refused identically on hit or miss.
    A nonliving body takes HP damage and credible structural injury, never a biological wound."""
    prog = terms(db, actor)
    if not prog:
        return
    if terms_["wound"] == "hemorrhage":
        require(not prog["no_bleeding"], "no biological bleeding")
    require(prog["living"] or terms_["wound"] in NONLIVING_WOUNDS, "no biological injury for a nonliving creature")


def protect(db, actor, raw, terms_, flags, ident=None):
    """Natural DR and authored type traits for a creature target; applied in encounter.damage for every source."""
    prog = terms(db, actor)
    if not prog:
        return raw, terms_
    injury_eligible(db, actor, terms_)   # already enforced before RNG at every entry point; kept as a backstop
    out = []
    for r, supernatural in zip(raw, flags):
        traits = list(r["traits"])
        trait = prog["traits"].get(r["type"])
        if trait and trait not in traits:
            traits.append(trait)
        if r["type"] in prog["mundane"] and not supernatural and "resistant" not in traits:
            traits.append("resistant")
        out.append(dict(r, traits=traits))
    if not terms_.get("bypass_armor"):
        eligible = [r["type"] for r in out if r["armor"] and "immune" not in r["traits"]]
        typed = min((prog["type_dr"].get(t, 0) for t in eligible), default=0)
        from .encounter import protection
        surge = protection(db, ident, "dr:turn") + protection(db, ident, "dr:shell") if ident else 0
        terms_ = {**terms_, "dr": max(terms_["dr"], prog["natural_dr"]),
                  "situational_dr": terms_.get("situational_dr", 0) + typed + surge}
    return out, terms_


def movement(db, actor):
    """The round's base allowance: a creature moves at the authored speed of its current mode (R-M8-08 d)."""
    prog = terms(db, actor)
    if prog:
        return prog["modes"][actor["creature"]["mode"]]["speed"]
    return 10 + c.perk_bonuses(db, actor["perks"]).get("movement_m", 0)   # Fleetfoot: before penalties and multipliers


def declare_mode(db, actor, a, moved, limit):
    """A creature's move declares its mode (and the medium where the row restricts one). Changing mode within a
    round carries the exact unused share of the round to the new speed (R-M8-09 g): the encounter records the share
    spent so far and floors only the final legal metre. No transition cost, no penalty, no extra movement.
    Returns (moved, limit, change); on a change the caller banks the old mode's share and resets moved."""
    prog = terms(db, actor)
    if not prog:
        require("mode" not in a and "medium" not in a, "characters move on the ground")
        return moved, limit, None
    require(not shelled(db, a["actor"]), "withdrawn into its shell: no movement until released")
    mode = a.get("mode")
    spec = prog["modes"].get(mode)
    require(spec, "no authored speed for that movement mode")
    require(("medium" in a) == bool(spec["media"]) and (not spec["media"] or a["medium"] in spec["media"]),
            "declare an authored medium for this mode")
    old = prog["modes"][actor["creature"]["mode"]]["speed"]
    change = None
    if mode != actor["creature"]["mode"]:
        change = {"from": actor["creature"]["mode"], "to": mode}
        require(limit * spec["speed"] % old == 0, "inexact mode allowance")
        limit = limit * spec["speed"] // old   # the same multiple of the new mode's speed (a sprint stays doubled)
        actor["creature"]["mode"] = mode
    return moved, limit, change


def round_share(actor):
    """R-M8-09(g): the exact fraction of the round's movement already spent in earlier modes this round."""
    from fractions import Fraction
    used = (actor.get("creature") or {}).get("round_used")
    return Fraction(used[0], used[1]) if used else Fraction(0)


def ability(db, a, rolls):
    """C2: one innate magical ability as an action, paid from the creature's own mana (never vitality)."""
    from . import encounter as e
    peek = terms(db, c.load(db, a["actor"])) if isinstance(a.get("actor"), str) else None
    form = (peek["abilities"].get(a.get("ability")) or {}).get("form") if peek else None
    if peek:
        require(form == "shell" or not shelled(db, a["actor"]), "withdrawn into its shell: release it first")
    if form in FORMS:
        return FORMS[form](db, a, rolls)
    fields(a, ("op", "actor", "target", "ability", "distance_m", "reason", "public"),
           ("harm", "target_reaction", "reaction_item", "sight_dependent", "visible", "resistance"))
    label(a["reason"], 2000)
    ident, target = a["actor"], a["target"]
    require(ident != target, "an innate attack targets another creature")
    beast, other = c.load(db, ident), c.load(db, target)
    e.living(beast, True); e.living(other)
    prog = terms(db, beast)
    require(prog, "only a creature uses innate abilities")
    spec = prog["abilities"].get(a["ability"])
    require(spec, "unmapped creature ability")
    require(integer(a["distance_m"], 0) <= spec["range_m"], "beyond ability range")
    if spec.get("visible"):
        require(a.get("visible") is True and not db.execute(
            "select 1 from condition_instance where target=? and kind='unseeing'", (ident,)).fetchone(), "target must be visible")
    damaging = spec["form"] == "attack" and spec["dice"][0] > 0
    require("resistance" not in a or spec["form"] == "resisted", "no resistance check to claim against")
    require(("harm" in a) == damaging, "declare harm terms exactly for a damaging ability")
    if damaging: e.harm_for(db, other, a["harm"])
    require("reaction_item" not in a, "creature magical resistance resolution is not a physical attack")
    rider_scene(db, "condition:" + str(spec["rider"]) in ENCOUNTER_BOUND)
    require(beast["resources"]["mp"] is not None and beast["resources"]["mp"] >= spec["mp"], "insufficient creature mana")
    resistance = None
    if spec["form"] == "resisted":
        cause = "supernatural_fear" if spec.get("against") == "fear" and spec.get("current") else None
        resistance = resistance_terms(db, target, spec["attribute"], spec["dc"], a.get("resistance"),
                                      "Resist " + a["ability"], spec.get("against"), cause)
    e.consume_turn(db, ident)
    payment = e.pay(db, ident, beast, spec["mp"], False, ())
    beast["rest_until"] = None
    stat = c.derived(db, beast)["effective"]
    result = {"ability": a["ability"], "payment": payment}
    guard = None
    if "target_reaction" in a:
        require(damaging, "no incoming damage to react to")
        triggers = {"supernatural_damage", "damage"} | ({"sight_attack"} if a.get("sight_dependent") is True else set())
        guard = e.reaction_spell(db, a["target_reaction"], target, other, triggers, {spec["type"]}, rolls, ident)
        result["reaction"] = guard
    if spec["form"] == "attack":
        dc = c.derived(db, other)["magical_resistance"] + e.protection(db, target, "resistance") + (guard or {}).get("defense", 0)
        pain, dreaded = e.afflictions(db, ident)
        dis = dreaded or bool((guard or {}).get("disadvantage")) or e.impaired(db, ident, a.get("sight_dependent") is True)
        if a.get("sight_dependent") is True and not dis: dis = e.sight_guard(db, target, other)
        roll = rolls.check("Creature magical attack", "INT", stat["INT"], spec["rank"], -pain, dc, "attack", dis=dis)
        landed, crit = roll["hit"], roll["double_base_dice"]
    else:
        test = resist(db, target, spec["attribute"], spec["dc"], a.get("resistance"), "Resist " + a["ability"], rolls,
                      spec.get("against"), terms=resistance)
        landed, crit = not test["met_dc"], False
    e.save(db, ident, beast)
    result["applied"] = landed
    if landed and other.get("life", "alive") != "dead":
        other = c.load(db, target)
        if damaging:
            count, sides = spec["dice"]
            raw = max(0, rolls.dice("Ability damage", count * (1 + crit), sides, stat["SPI"] if spec["spi"] else 0))
            pools = [guard["pool"]] if guard and "pool" in guard else []
            result["damage"] = e.damage(db, target, other, raw, spec["type"], a["harm"], rolls, pools=pools, supernatural=True)
            if pools: guard["absorbed"] = pools[0].get("absorbed", 0)
        if spec["rider"] and other.get("life", "alive") == "alive":
            _effect(db, ident, target, beast["creature"]["entry"], "condition:" + spec["rider"], 1)
            result["condition"] = spec["rider"]
        e.save(db, target, other)
    return result


def upgrade_m80(db):
    """Issue #17: M8.0 saves written before C3b (3a0e9bb) lack creature.spent and creature.burned. That runtime
    could not record either, so for a creature with neither field the true state is spent=[] and burned=False, but
    only outside an encounter: inside one, an ability used under the old runtime would be lost. Then fail closed.
    Only absent fields are filled; a present field, of any value, is left for strict validation. Used only by the
    M8.0 archive reader before validation; records of the current build are never upgraded."""
    rows = [(r["id"], json.loads(r["document"])) for r in db.execute("SELECT id, document FROM actor")]
    old = [(i, d) for i, d in rows if "creature" in d and not {"spent", "burned"} & d["creature"].keys()]
    if not old:
        return 0
    require(not db.execute("SELECT active FROM encounter_guard").fetchone()[0]
            and not db.execute("SELECT 1 FROM battle").fetchone(),
            "early M8.0 creature records inside an encounter need adjudication")
    for ident, doc in old:
        doc["creature"].update(spent=[], burned=False)
        db.execute("UPDATE actor SET document=? WHERE id=?", (k.encode(doc), ident))
    return len(old)


def dispatch(db, a, rolls):
    op = a["op"]
    if op == "spawn_creature":
        fields(a, ("op", "actor", "creature", "place", "name"), ("public",))
        ident = identifier(a["actor"])
        require(not db.execute("select 1 from actor where id=?", (ident,)).fetchone()
                and not db.execute("select 1 from creator_draft where id=?", (ident,)).fetchone(), "identifier in use")
        c.record(db, a["place"], {"place"})
        actor, _ = sheet(db, a["creature"], a["place"], a["name"])
        c.validate_actor(db, ident, actor)
        db.execute("insert into actor values(?,?)", (ident, k.encode(actor)))
        return {"spawned": ident, "resources": actor["resources"]}
    if op == "creature_reward":
        # R-M8-08 (a): the reward ceiling is a total per creature instance, distributed across recipients, each at
        # most once, under the single resolution identity the first award records. A flight, recovery, reappearance
        # or second defeat is not a fresh challenge: it would need separately authored challenges, which no row has.
        fields(a, ("op", "actor", "creature", "amount", "resolution", "challenge", "basis"), ("public",))
        label(a["basis"]); label(a["challenge"])
        beast = c.load(db, a["creature"])
        require("creature" in beast and "creature" not in c.load(db, a["actor"]), "a character earns from a creature")
        require(a["resolution"] in RESOLUTIONS, "declare the resolution")
        if a["resolution"] == "defeated":
            require(beast["resources"]["hp"] == 0 or beast.get("life", "alive") != "alive", "challenge not resolved")
        resolution = {"kind": a["resolution"], "challenge": a["challenge"]}
        recorded = beast["creature"]["resolution"]
        require(recorded in (None, resolution), "this creature's challenge is already resolved")
        prog = terms(db, beast)
        amount = integer(a["amount"], 1)
        require(beast["creature"]["rewarded"] + amount <= prog["reward_xp"], "exceeds the creature's reward ceiling")
        c.unique_award(db, a["actor"], "creature:" + a["creature"], "xp")
        hero = c.load(db, a["actor"])
        hero["xp"] += amount
        beast["creature"]["rewarded"] += amount
        beast["creature"]["resolution"] = resolution
        from .encounter import save
        save(db, a["actor"], hero)
        save(db, a["creature"], beast)
        return {"awarded": amount, "level": c.derived(db, hero)["level"], "resolution": resolution,
                "remaining_ceiling": prog["reward_xp"] - beast["creature"]["rewarded"]}
    if op == "harvest":
        return harvest(db, a, rolls)
    raise ValueError("unknown creature action")


HARVEST_TERMS = ("material", "quantity", "check", "tools", "feasibility", "risk", "seconds", "spoilage", "retry")


def harvest(db, a, rolls):
    """R-M8-08 (b). The DM declares, before any RNG, the check (attribute, skill, DC), the tools used (carried lots),
    the anatomical or material feasibility, the requested quantity, the work duration, the known risk and, only where
    credible, an exact spoilage quantity on failure. The work runs as a timed activity: an interruption keeps the
    elapsed work for the same harvester and identical terms, and the check is rolled when the work is complete.
    Each material on the remains gets one genuine attempt across all harvesters; a further attempt needs a recorded
    retry basis (a distinct unworked portion or a changed method), never repeated. Harvested and spoiled quantity
    both consume the authored ceiling. Default failure yields nothing; assistance has no general check rule yet."""
    fields(a, ("op", "actor", "creature", "material", "quantity", "check", "tools", "feasibility", "risk", "seconds",
               "safe", "basis"), ("spoilage", "retry", "public"))
    label(a["basis"]); label(a["feasibility"]); label(a["risk"])
    from . import atlas, equipment as eq, quantities as q
    from .encounter import rank, save, timed_activity
    beast = c.load(db, a["creature"])
    require("creature" in beast and beast.get("life") == "dead", "harvest needs the creature's remains")
    atlas.together(db, [a["actor"], a["creature"]])
    hero = c.load(db, a["actor"])
    require("creature" not in hero and hero["resources"]["hp"] > 0, "harvester unable")
    src = source(db, beast["creature"]["entry"])
    candidate = next((h for h in src["harvest_candidates"] if h["material_id"] == a["material"]["id"]), None)
    require(candidate and a["material"] == {"id": candidate["material_id"], "version": 1}, "not a harvest candidate")
    material = candidate["material_id"]
    pin = beast["creature"]
    retry = label(a["retry"]) if "retry" in a else ""
    tried = [x[2] for x in pin["attempts"] if x[1] == material]
    require(bool(tried) == bool(retry), "harvest already attempted: a further attempt needs a recorded basis" if tried
            else "the first attempt needs no retry basis")
    require(retry not in tried, "that retry basis was already used")
    require(isinstance(a["tools"], list) and len(set(a["tools"])) == len(a["tools"]), "declare the tools used")
    tools = [eq.lot(hero, t) for t in a["tools"]]
    require(all(eq.where(g) in eq.ON_BODY and g.get("condition", 1) > 0 for g in tools), "tools must be at hand")
    line = dict(entry=a["material"], **a["quantity"])
    total = q.validate(line, k.lookup(db, **a["material"]))
    spoiled = 0
    if "spoilage" in a:
        spoiled = q.validate(dict(entry=a["material"], **a["spoilage"]), k.lookup(db, **a["material"]))
        require(0 < spoiled <= total, "spoilage is part of the requested quantity")
    taken = pin["harvested"].get(material, 0)
    require(taken + total <= _ceiling(candidate), "exceeds the harvest ceiling")
    check = a["check"]
    fields(check, ("attribute", "skill", "dc"))
    c.known_skill(db, check["skill"], hero["aptitude"])
    integer(check["dc"], 1)
    seconds = integer(a["seconds"], 1)
    declared = hashlib.sha256(k.encode({x: a.get(x) for x in HARVEST_TERMS}).encode()).hexdigest()
    work = pin["work"].get(material)
    if work:
        require(work["harvester"] == a["actor"] and work["terms"] == declared, "harvest of this material is in progress")
    done = work["done"] if work else 0
    out, elapsed = timed_activity(db, a["actor"], hero, seconds - done, a["safe"])
    done += elapsed
    result = {"elapsed_seconds": elapsed, "tools": a["tools"]}
    if done < seconds:
        pin["work"][material] = dict(harvester=a["actor"], done=done, seconds=seconds, terms=declared)
        save(db, a["actor"], hero); save(db, a["creature"], beast)
        return {**result, "harvested": None, "remaining_seconds": seconds - done, **out}
    pin["work"].pop(material, None)
    roll = rolls.check("Harvest", check["attribute"], c.derived(db, hero)["effective"][check["attribute"]],
                       rank(hero, check["skill"]), 0, check["dc"])
    pin["attempts"].append([a["actor"], material, retry])
    if roll["met_dc"]:
        pin["harvested"][material] = taken + total
        lot = "harvest:%s:%s:%d" % (a["creature"], material, len(tried) + 1)
        require(not any(eq.identity(g) == lot for g in hero["gear"]), "duplicate inventory lot")
        hero["gear"].append(q.put(dict(entry=a["material"], lot=lot), total))
        hero["carried_g"] = eq.mass(db, hero)
        result["lot"] = lot
    elif spoiled:
        pin["harvested"][material] = taken + spoiled
        result["spoiled"] = spoiled
    save(db, a["actor"], hero)
    save(db, a["creature"], beast)
    return {**result, "harvested": roll["met_dc"], "roll": roll, **out}


def restrain(db, a, rolls):
    """C3: a restraining ability. Each declared target within range resists separately (the check bridge applies);
    a failure leaves it restrained, held by concentration where authored, with the authored escape terms."""
    from . import encounter as e
    fields(a, ("op", "actor", "ability", "targets", "reason", "public"), ("scene",))
    label(a["reason"], 2000)
    ident = a["actor"]
    beast = c.load(db, ident)
    e.living(beast, True)
    prog = terms(db, beast)
    spec = prog["abilities"][a["ability"]]
    require(a.get("scene") == spec["scene"], "declare the authored scene feature" if spec["scene"] else "no scene feature")
    group = a["targets"]
    require(isinstance(group, list) and 1 <= len(group) <= spec["targets"], "too many or no targets")
    for t in group:
        fields(t, ("target", "distance_m"), ("resistance", "visible"))
        require(t["target"] != ident, "an innate attack targets another creature")
        require(integer(t["distance_m"], 0) <= spec["range_m"], "beyond ability range")
        if spec["visible"]:
            require(t.get("visible") is True, "target must be visible")
        if "resistance" in t: claim(t["resistance"])
        e.living(c.load(db, t["target"]))
    require(len({t["target"] for t in group}) == len(group), "targets must be distinct")
    if spec["visible"]:
        require(not db.execute("select 1 from condition_instance where target=? and kind='unseeing'", (ident,)).fetchone(),
                "target must be visible")
    if spec["seconds"]:
        require(not e.maintained(db, ident), "already concentrating")
    require(not spec["mp"] or (beast["resources"]["mp"] or 0) >= spec["mp"], "insufficient creature mana")
    e.consume_turn(db, ident)
    payment = e.pay(db, ident, beast, spec["mp"], False, ()) if spec["mp"] else {"mp": 0, "hp": 0}
    beast["rest_until"] = None
    e.save(db, ident, beast)
    entry = beast["creature"]["entry"]
    results = {}
    for t in group:
        target = t["target"]
        test = resist(db, target, spec["attribute"], spec["dc"], t.get("resistance"), "Resist " + a["ability"], rolls)
        held = not test["met_dc"]
        results[target] = {"restrained": held}
        if not held:
            continue
        require(not db.execute("select 1 from condition_instance where target=? and source=? and kind='restrained'",
                               (target, ident)).fetchone(), "condition already applied by source")
        key = __import__("uuid").uuid4().hex
        if spec["seconds"]:
            db.execute("insert into scheduled(id,due,prompt,decision,visible) values(?,?,?,0,0)",
                       (key, k.state(db)["seconds"] + spec["seconds"], "Private effect expires"))
            db.execute("insert into effect values(?,?,?,?,?,?,?,?,?)",
                       (key, ident, target, entry["id"], entry["version"], "hold:restrained", 0, 1, key))
            db.execute("insert into condition_instance values(?,?,?,?,?,null)", (key, target, ident, "restrained", "spell"))
        else:
            expiry = None
            if spec["until"]:   # 09(d): through the target's next turn end, at that exact boundary
                expiry = turn_mark(db, "condition/" + key, target, "Condition expires")
            db.execute("insert into condition_instance values(?,?,?,?,?,?)", (key, target, ident, "restrained", "creature", expiry))
        e.hold_journey(db, target)
        if spec["hp"]:   # M8.3: the web's authored HP 4 DR 0 is a persistent feature (R-M8-03)
            require(not spec["seconds"], "a destructible hold is a creature hold")
            from .features import create_hold
            create_hold(db, key, "creature", entry, ident, target, spec["hp"], 0, "restrained")
            results[target]["hold_hp"] = spec["hp"]
    return {"ability": a["ability"], "payment": payment, "targets": results}


def hold_spec(db, source, kind):
    """The restraining ability a creature's hold came from (one per creature)."""
    prog = terms(db, c.load(db, source))
    specs = [s for s in (prog or {}).get("abilities", {}).values() if s["form"] == "restrain"]
    require(kind == "restrained" and len(specs) == 1, "not a creature hold")
    return specs[0]


def escape(db, a, row, actor, rolls):
    """C3: an escape action against a creature's hold: the authored attribute + skill against the authored DC."""
    from . import adjudication as adj, encounter as e
    spec = hold_spec(db, row["source"], row["kind"])
    require(spec["escape"], "this restraint does not allow an escape")
    ability = a.get("ability")
    fields(ability, ("attribute", "skill"))
    attribute, skill, dc = spec["escape"]
    require((ability["attribute"], ability["skill"]) == (attribute, skill), "this restraint does not allow that escape")
    # Escape Artist: +3 against a mundane hold only (an authored hold with no current).
    bonus = c.perk_effect(db, actor, "escape_mundane") if spec["current"] is None and a["actor"] == a["target"] else 0
    roll = rolls.check("Escape", attribute, c.derived(db, actor)["effective"][attribute], e.rank(actor, skill), bonus, dc)
    if not roll["met_dc"]:
        return {"released": False}
    if row["cause"] == "spell":
        e.stop_effect(db, row["id"])
    else:
        adj.remove_condition(db, row)
    return {"released": True}


def _pay_action(db, ident, beast, spec):
    from . import encounter as e
    require(not spec.get("mp") or (beast["resources"]["mp"] or 0) >= spec["mp"], "insufficient creature mana")
    require(not spec.get("sp") or beast["resources"]["sp"] >= spec["sp"], "insufficient creature stamina")
    e.consume_turn(db, ident)
    payment = e.pay(db, ident, beast, spec["mp"], False, ()) if spec.get("mp") else {"mp": 0, "hp": 0}
    if spec.get("sp"):
        beast["resources"]["sp"] -= spec["sp"]
        payment["sp"] = spec["sp"]
    beast["rest_until"] = None
    e.save(db, ident, beast)
    return payment


def surge(db, a, rolls):
    """Ironback boar: once per encounter, an action and 4 MP for +2 DR until its next turn starts."""
    fields(a, ("op", "actor", "ability", "reason", "public"))
    label(a["reason"], 2000)
    ident = a["actor"]
    beast = c.load(db, ident)
    spec = terms(db, beast)["abilities"][a["ability"]]
    require(db.execute("select 1 from combatant where actor=?", (ident,)).fetchone(), "once per encounter: in a battle")
    require(a["ability"] not in beast["creature"]["spent"], "already used this encounter")
    beast["creature"]["spent"].append(a["ability"])
    payment = _pay_action(db, ident, beast, spec)
    key = _effect(db, ident, ident, beast["creature"]["entry"], "dr:turn", spec["dr"])
    return {"ability": a["ability"], "payment": payment, "dr_bonus": spec["dr"], "effect_id": key}


def shell(db, a, rolls):
    """Cinder tortoise: an action to withdraw (+3 DR, no movement or attack) and the next action to release."""
    from . import encounter as e
    fields(a, ("op", "actor", "ability", "reason", "public"))
    label(a["reason"], 2000)
    ident = a["actor"]
    beast = c.load(db, ident)
    spec = terms(db, beast)["abilities"][a["ability"]]
    require(db.execute("select 1 from combatant where actor=?", (ident,)).fetchone(), "the shell is a battle action")
    payment = _pay_action(db, ident, beast, spec)
    row = db.execute("select id from effect where target=? and channel='dr:shell'", (ident,)).fetchone()
    if row:
        e.stop_effect(db, row[0])
        return {"ability": a["ability"], "payment": payment, "withdrawn": False}
    entry = beast["creature"]["entry"]
    key = __import__("uuid").uuid4().hex   # no stated duration: until released, or the battle ends
    db.execute("insert into effect values(?,?,?,?,?,?,?,?,?)",
               (key, ident, ident, entry["id"], entry["version"], "dr:shell", spec["dr"], 0, None))
    return {"ability": a["ability"], "payment": payment, "withdrawn": True, "dr_bonus": spec["dr"]}


def multi(db, a, rolls):
    """Marsh hydra and reef kraken: one action and 4 SP for two natural attacks on distinct targets."""
    from . import encounter as e
    fields(a, ("op", "actor", "ability", "attacks", "reason", "public"), ("adjacent",))
    label(a["reason"], 2000)
    ident = a["actor"]
    beast = c.load(db, ident)
    spec = terms(db, beast)["abilities"][a["ability"]]
    hits = a["attacks"]
    require(isinstance(hits, list) and len(hits) == spec["count"] and all(isinstance(h, dict) for h in hits),
            "wrong number of sweep attacks")
    require(len({h.get("target") for h in hits}) == len(hits), "sweep targets must be distinct")
    if spec["adjacent"]:
        require(a.get("adjacent") is True, "the sweep needs adjacent targets")
    else:
        require("adjacent" not in a and all(integer(h.get("distance_m"), 0) <= spec["range_m"] for h in hits),
                "beyond the sweep's range")
    require(not {"weapon", "skill", "attribute", "profile", "op", "actor"} & set().union(*hits), "a sweep uses the natural attack")
    from .encounter import harm_for
    for h in hits:   # every head's injury terms are checked before the action is paid or any die is rolled
        other = c.load(db, h["target"]) if isinstance(h.get("target"), str) else None
        require(other is not None and isinstance(h.get("harm"), dict), "declare each sweep target's harm terms")
        harm_for(db, other, h["harm"])
    payment = _pay_action(db, ident, beast, spec)
    attack = terms(db, beast)["attack"]
    out = [e.physical(db, {**h, "op": "attack", "actor": ident, "public": a["public"], "reason": a["reason"],
                           "weapon": None, "skill": attack["skill"], "attribute": attack["attribute"]}, rolls, consume=False)
           for h in hits]
    return {"ability": a["ability"], "payment": payment, "attacks": out}


def heal(db, a, rolls):
    """Sunwing, phoenix and radiant elemental: a touch heal of a living target within its recoverable ceiling.
    No resurrection: a dead target cannot be healed."""
    from . import encounter as e
    fields(a, ("op", "actor", "target", "ability", "distance_m", "reason", "public"), ("willing",))
    label(a["reason"], 2000)
    ident = a["actor"]
    beast = c.load(db, ident)
    e.living(beast, True)
    spec = terms(db, beast)["abilities"][a["ability"]]
    require(integer(a["distance_m"], 0) <= spec["range_m"], "a touch heal: out of range")
    require(not spec["willing"] or a.get("willing") is True, "the recipient must be willing")
    other = beast if a["target"] == ident else c.load(db, a["target"])
    require(other.get("life", "alive") != "dead", "no resurrection")
    biological(db, other, "a living-target heal")
    payment = _pay_action(db, ident, beast, spec)
    beast = c.load(db, ident)
    if a["target"] == ident: other = beast
    stat = c.derived(db, beast)["effective"]
    raw = max(0, rolls.dice("Creature heal", spec["dice"][0], spec["dice"][1], stat["SPI"]))
    healed = e.restore(db, a["target"], other, {"op": "heal"}, raw, False)
    e.save(db, a["target"], other)
    return {"ability": a["ability"], "payment": payment, "healed": healed}


def builtin_shield(db, actor):
    prog = terms(db, actor)
    return prog["builtin_shield"] if prog else 0


FORMS = {"restrain": restrain, "surge": surge, "shell": shell, "multi": multi, "heal": heal}
