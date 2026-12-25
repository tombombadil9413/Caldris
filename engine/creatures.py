"""M8E batch C1: creature archetypes as pinned, typed sheets.

The authored archive row (pinned at import by catalogue_integration.population_record) supplies every number:
attributes, skill ranks, resources, defenses, natural DR, movement, life and the natural attack. The program table
below adds only what the row states in prose, clause by clause: each ';'-separated clause of special_abilities_text
belongs to exactly one ability, and each ability carries one family code. A changed row changes the clause count
or the digest and fails closed.

M8 finish, section 4, adds what the prose leaves to the scene: breath areas, teleports, charges, pack attacks, senses,
passage, concealment and placed effects. The DM states the circumstance; the engine owns every authored number. FACT marks
a clause that carries no number and changes nothing by itself: the DM reads it in dm-creature and adjudicates it.

Mapped families in C1: TRAIT (typed susceptibility, condition immunity, type-specific DR), LIFE (nonliving, plant,
no bleeding, no breathing), RANK (an unscoped skill rank), NOTE (a restatement of an ordinary rule or a purely
narrative fact that changes no mechanic). Every other family is blocked with its code and stays visible in the
ledger until its batch maps it.
"""
import hashlib
import json
from decimal import Decimal

from . import characters as c, kernel as k, people
from .resolution import CURRENTS, SKILL_THRESHOLDS, fields, identifier, integer, label, require

PHYSICAL = ("bludgeoning", "piercing", "slashing")
DM_ACTIONS = {"spawn_creature", "creature_reward", "harvest", "creature_sense", "see_through", "loot", "award_coin"}
MAPPED = {"TRAIT", "LIFE", "RANK", "NOTE", "MAGIC", "MODE", "RIDER", "GRAPPLE", "RESTRAIN", "DEFEND", "REGEN", "MULTI", "VOLLEY", "HEAL", "CHECK",
          "AREA", "TELEPORT", "CONCEAL", "PLACE", "SOOTHE", "SENSE", "PASS", "CHARGE", "PACK", "REACH", "CARRY", "LOCATION", "FACT"}
BLOCKED = {   # revision 2 of each row resolves this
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
    "rat": ("RANK PASS", dict(ranks={"Stealth": 2})),
    "fox": ("CHECK*2", {}),
    "wolf": ("PACK", {}),
    "bear": ("GRAPPLE*2", {}),
    "boar": ("CHARGE", {}),
    "stag": ("CHECK", {}),
    "lynx": ("RANK MODE", dict(ranks={"Stealth": 3})),
    "eagle": ("MODE*2 CHECK", {}),
    "crocodile": ("MODE GRAPPLE", {}),
    "snake": ("RIDER", {}),
    "shark": ("MODE SENSE", {}),
    "horse": ("FACT*2", {}),
    "hound": ("CHECK NOTE", {}),
    "raven": ("MODE*2 NOTE", {}),
    "otter": ("MODE NOTE", {}),
    "badger": ("MODE", {}),
    "elk": ("CHECK", {}),
    "panther": ("RANK MODE NOTE", dict(ranks={"Stealth": 3})),
    "mule": ("CARRY CHECK", {}),
    "bison": ("CHARGE", {}),
    "giant_rat": ("RANK MODE", dict(ranks={"Stealth": 2})),
    "giant_spider": ("RESTRAIN*4", {}),   # M8.3: "web HP4 DR0" is the hold's persistent feature
    "giant_boar": ("CHARGE", {}),
    "giant_eagle": ("MODE*2 GRAPPLE", {}),
    "giant_crab": ("MODE GRAPPLE", {}),
    "giant_centipede": ("RIDER", {}),
    "giant_frog": ("GRAPPLE*2", {}),
    "giant_lizard": ("MODE FACT", {}),
    "giant_bat": ("MODE SENSE", {}),
    "giant_elk": ("REACH CHECK", {}),
    "shade_fox": ("CONCEAL*3", {}),
    "lantern_moth": ("PLACE*3", {}),
    "ember_hound": ("TRAIT MAGIC*2", T(("fire", "resistant"))),
    "rime_wolf": ("TRAIT RIDER", T(("cold", "resistant"))),
    "ironback_boar": ("DEFEND", {}),
    "thunderhawk": ("MODE MAGIC", {}),
    "vinecat": ("RESTRAIN", {}),
    "prism_gecko": ("TELEPORT*2", {}),
    "mist_stag": ("PLACE*2", {}),
    "sunwing": ("MODE HEAL*2", {}),
    "glass_serpent": ("TRAIT TRAIT", T(("bludgeoning", "vulnerable"), type_dr={"slashing": 2})),
    "night_owl": ("SENSE CHECK", {}),
    "cinder_tortoise": ("TRAIT DEFEND", T(("fire", "resistant"))),
    "frost_hare": ("TRAIT PLACE*2", T(("cold", "resistant"))),
    "stone_ram": ("RANK CHARGE*2", dict(ranks={"Athletics": 3})),
    "whisper_ray": ("MODE SENSE", {}),
    "orchid_mantis": ("CHECK", {}),
    "folding_hound": ("TELEPORT*2", {}),
    "sable_moth_swarm": ("MODE PLACE NOTE", {}),
    "mercy_serpent": ("SOOTHE*2", {}),
    "skeleton": ("TRAIT LIFE TRAIT", T(POISON, ("bludgeoning", "vulnerable"), no_bleeding=True, **PD)),
    "armored_skeleton": ("TRAIT LIFE NOTE", T(POISON, no_bleeding=True, **PD)),
    "zombie": ("TRAIT LIFE NOTE", T(POISON, no_bleeding=True, **PD)),
    "ghoul": ("RIDER*2", {}),
    "wight": ("TRAIT MAGIC", T(POISON, **PD)),
    "wraith": ("LIFE MODE TRAIT PASS", T(mundane=PHYSICAL)),
    "revenant": ("LIFE TRAIT CHECK NOTE", T(POISON, **PD)),
    "bone_colossus": ("TRAIT TRAIT NOTE", T(POISON, ("bludgeoning", "vulnerable"), **PD)),
    "drowned_dead": ("MODE LIFE GRAPPLE", T(no_bleeding=True, no_breathing=True)),
    "crypt_oracle": ("LIFE MAGIC", {}),
    "clay_servant": ("TRAIT TRAIT", T(POISON, ("bludgeoning", "vulnerable"), no_breathing=True, **PD)),
    "bronze_guard": ("LIFE LIFE DEFEND", T(no_bleeding=True, builtin_shield=2)),
    "stone_golem": ("LIFE TRAIT CHECK", T(POISON, **PD)),
    "iron_golem": ("LIFE TRAIT TRAIT TRAIT", T(POISON, ("slashing", "resistant"), ("lightning", "vulnerable"), **PD)),
    "wood_sentinel": ("LIFE TRAIT NOTE", T(("fire", "vulnerable"))),
    "clockwork_hound": ("LIFE SENSE TRAIT", T(("lightning", "vulnerable"))),
    "crystal_sentinel": ("LIFE TRAIT MAGIC", T(("bludgeoning", "vulnerable"))),
    "paper_familiar": ("LIFE MODE TRAIT NOTE", T(("fire", "vulnerable"), ("water", "vulnerable"))),
    "obsidian_sentinel": ("LIFE TRAIT TRAIT LIFE", T(("fire", "resistant"), ("bludgeoning", "vulnerable"), no_bleeding=True)),
    "weaver_automaton": ("LIFE CHECK GRAPPLE", {}),
    "shade_elemental": ("MAGIC*3 TRAIT", T(incorporeal=True)),
    "radiant_elemental": ("LIFE MAGIC HEAL", {}),
    "flame_elemental": ("LIFE TRAIT MAGIC PLACE", T(("fire", "immune"), ("cold", "vulnerable"))),
    "frost_elemental": ("LIFE TRAIT PASS MAGIC", T(("cold", "immune"), ("fire", "vulnerable"))),
    "stone_elemental": ("LIFE TRAIT PASS*2", T(POISON, **PD)),
    "storm_elemental": ("LIFE MODE TRAIT MAGIC", T(("lightning", "immune"))),
    "verdant_elemental": ("LIFE TRAIT RESTRAIN", T(("fire", "vulnerable"))),
    "arcane_elemental": ("LIFE MAGIC TELEPORT*2", {}),
    "cave_troll": ("REGEN*2", T(regen=2)),
    "marsh_hydra": ("MULTI*2", {}),
    "basilisk": ("RESTRAIN NOTE", {}),
    "manticore": ("MODE VOLLEY*2", T(volley=dict(range_m=20, rank=4, dice=(2, 6), type="piercing", sp=3))),
    "mire_lurker": ("MODE GRAPPLE*2", {}),
    "carrion_crawler": ("RIDER*2", {}),
    "mimic": ("CONCEAL*2 GRAPPLE", {}),
    "burrow_wyrm": ("MODE SENSE", {}),
    "thorn_maw": ("LIFE TRAIT GRAPPLE PASS", T(("fire", "vulnerable"))),
    "mirror_beast": ("PLACE*2", {}),
    "salt_horror": ("LIFE TRAIT FACT", T(POISON, ("water", "vulnerable"), **PD)),
    "reef_kraken": ("MODE MULTI GRAPPLE NOTE", {}),
    "ash_dragon": ("MODE TRAIT AREA*2", T(("fire", "immune"), ("cold", "vulnerable"))),
    "white_dragon": ("MODE TRAIT AREA", T(("cold", "immune"), ("fire", "vulnerable"))),
    "storm_dragon": ("MODE TRAIT AREA*2", T(("lightning", "immune"))),
    "elder_treant": ("LIFE TRAIT RESTRAIN", T(("fire", "vulnerable"))),
    "phoenix": ("MODE TRAIT HEAL*2", T(("fire", "resistant"))),
    "world_turtle": ("MODE LOCATION*3", {}),
    "mirror_sphinx": ("MODE PLACE*2", {}),
    "astral_colossus": ("LIFE MAGIC TELEPORT", {}),
    "abyssal_leviathan": ("MODE AREA", {}),
    "night_court_stag": ("CONCEAL*2 CHECK", {}),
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
# approved only if needed: no consumer needs them, so none is authored. A4 is authored by S4-00.
_PHYSICAL = dict(attribute="STR", damage_attribute="STR", mp_cost=0, resolution="physical_attack", skill="Unarmed",
                 skill_rank=3)   # A5: 1d8 piercing, 2 m reach kept from the block; the magical ability is unchanged
AMENDMENTS = {
    "creature.night_owl": dict(authority="A1", text="Flight 18 m; Umbra: sees ordinary darkness 30 m; Stealth rank 4 in flight.",
                               codes="MODE SENSE CHECK", modes={F: (18, None)}),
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
# advantage: a sense the row calls sharp or excellent without a number (S4-01), on a search or tracking check that uses it.
def _scope(skills, contexts, rank=None, bonus=None, mode=None, against=None, advantage=False):
    return dict(skills=skills, contexts=contexts, rank=rank, bonus=bonus, mode=mode, against=against, advantage=advantage)


SCOPES = {
    "fox": {"scent tracking": _scope(("Survival",), ("active",), rank=2),
            "excellent hearing": _scope(("Investigation", "Survival"), ("active",), advantage=True)},
    "eagle": {"distance vision": _scope(("Investigation", "Survival"), ("active",), advantage=True)},
    "night_court_stag": {"vs fear": _scope(("any",), ("resistance",), bonus=2, against="fear")},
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
    """The claimed creature scope's (rank floor, bonus, advantage) for this check; refused unless it covers it."""
    spec = ((terms(db, actor) or {}).get("scopes") or {}).get(name)
    require(spec, "no such creature scope")
    require(spec["skills"] == ("any",) or skill in spec["skills"], "scope does not cover this skill")
    require(context in spec["contexts"] and (spec["against"] is None or against == spec["against"]),
            "scope does not cover this kind of check")
    require(spec["mode"] is None or actor["creature"]["mode"] == spec["mode"], "scope needs the creature's " + str(spec["mode"]))
    return spec["rank"] or 0, spec["bonus"] or 0, spec["advantage"]


def fear_guard(actor):
    """The night court stag's "magical resistance +2 vs fear", against a fear spell that rolls against that defense."""
    return 2 if (actor.get("creature") or {}).get("entry", {}).get("id") == "creature.night_court_stag" else 0


# --- M8 finish, section 4: what depends on the scene -------------------------------------------------------------
# Every program names fragments (states) that the pinned row must contain, so a changed row fails closed. `needs` are the
# authored conditions, which the DM confirms word for word.
WARD = "no anti-teleport ward bars it"


def _use(form, current, mp, states, needs=(), **terms):
    return dict(form=form, current=current, mp=mp, states=states, needs=list(needs), **terms)


def _breath(current, shape, size_m, dice, kind, attribute, dc, states, spi=True, push=0):
    return _use("area", current, 11, states + ("11 MP", "%s DC%d" % (attribute, dc), "%dd%d" % dice), shape=shape, size_m=size_m,
                dice=dice, type=kind, spi=spi, attribute=attribute, dc=dc, push=push)


def _teleport(range_m, mp, states, where="the landing point is visible and empty"):
    return _use("teleport", "Arcane", mp, states + ("%d m" % range_m, "%d MP" % mp), (where, WARD), range_m=range_m)


SCENE_ABILITIES = {
    "ash_dragon": {"breath": _breath("Flame", "cone", 15, (5, 6), "fire", "AGI", 22, ("15 m cone 5d6+SPI fire",))},
    "white_dragon": {"breath": _breath("Frost", "cone", 15, (5, 6), "cold", "VIT", 22, ("15 m cone 5d6+SPI cold",))},
    "storm_dragon": {"breath": _breath("Storm", "line", 20, (5, 6), "lightning", "AGI", 22, ("20 m line 5d6+SPI lightning",))},
    "abyssal_leviathan": {"pressure_wave": _breath("Storm", "radius", 8, (3, 6), "bludgeoning", "VIT", 22,
                                                   ("within 8 m", "displaced 5 m", "3d6 blunt", "no displacement"), spi=False, push=5)},
    "arcane_elemental": {"teleport": _teleport(10, 4, ("teleport visible",))},
    "astral_colossus": {"teleport": _teleport(10, 7, ("may teleport",))},
    "folding_hound": {"teleport": _teleport(10, 4, ("visible empty space",))},
    "prism_gecko": {"teleport": _teleport(5, 4, ("visible clear surface",), "the landing surface is visible and clear")},
    "shade_fox": {"conceal": _use("conceal", "Umbra", 2, ("in dim light for 1 min", "until attack"), ("the light is dim",),
                                  seconds=60, companions=0, concentration=False)},
    "night_court_stag": {"conceal": _use("conceal", "Umbra", 11, ("two willing nearby", "1 min, 11 MP concentration", "ends on hostile action"),
                                         seconds=60, companions=2, concentration=True)},
    "mist_stag": {"mist": _use("place", "Frost", 4, ("3 m mist sphere", "1 min concentration"), ("ambient moisture is present",),
                               seconds=60, concentration=True, place=dict(radius_m=3, obscures=True))},
    "sable_moth_swarm": {"veil": _use("place", "Umbra", 2, ("adjacent area visually obscured", "2 MP per round"),
                                      seconds=None, concentration=False, place=dict(adjacent=True, obscures=True))},
    "mirror_beast": {"duplicate": _use("place", "Umbra", 4, ("one visual duplicate for 1 min", "interaction exposes"),
                                       seconds=60, concentration=False, place=dict(illusion=True))},
    "mirror_sphinx": {"illusion": _use("place", "Umbra", 11, ("complex illusion 10 m radius", "up to 1 min", "INT+Umbra rank5"),
                                       seconds=60, concentration=True, place=dict(illusion=True, radius_m=10))},
    "frost_hare": {"freeze": _use("place", "Frost", 2, ("freeze existing puddle behind it", "1 min", "AGI+Acrobatics DC12"),
                                  ("an existing puddle lies behind it",), seconds=60, concentration=False, place=dict(dc=12))},
    "flame_elemental": {"ignite": _use("ignite", "Flame", 0, ("ignite suitable matter",), ("the matter is flammable and within reach",))},
    "lantern_moth": {"light": _use("light", "Radiance", 0, ("gentle light within 3 m", "voluntary dismissal"), radius_m=3)},
    "mercy_serpent": {"soothe": _use("soothe", "Radiance", 4, ("suppress one identified mundane poison for 1 min",),
                                     ("the poison is identified and mundane",), seconds=60)},
}
UNLIT = "state:unlit"   # the lantern moth's light while it is voluntarily dismissed: no expiry, ended by relighting
# A sense finds a creature that sight cannot, inside its authored range and conditions. It never costs an action.
SENSES = {
    "giant_bat": dict(sense="echolocation", range_m=20, needs=["no sound suppression lies between them"], states="echolocation within 20 m"),
    "burrow_wyrm": dict(sense="ground vibration", range_m=15, needs=["the wyrm and the target touch the same ground"], states="ground vibrations 15 m"),
    "whisper_ray": dict(sense="water vibration", range_m=10, needs=["the target moves in the same water", "no barrier lies between them"],
                        states="water vibrations within 10 m"),
    "shark": dict(sense="blood in water", range_m=None, needs=["blood is in nearby water", "the current carries it here"], states="detects blood"),
    "clockwork_hound": dict(sense="signal tracking", range_m=None, needs=["the target gives a distinctive sound or visible signal"],
                            states="distinctive audible/visual signals"),
    "night_owl": dict(sense="dark sight", range_m=30, needs=["the darkness is ordinary"], states="ordinary darkness 30 m"),
}
# Passage: what a body may move through. cost 2: half movement. action: it also takes the creature's action.
PASSAGES = {
    "rat": dict(through="a rat-sized opening", cost=1, states="rat-sized openings"),
    "wraith": dict(through="a thin nonwarded wall", cost=2, clear=True, states="thin nonwarded walls at half move, cannot end inside"),
    "stone_elemental": dict(through="loose gravel", cost=2, action=True, states="action shift through loose gravel at half movement"),
    "frost_elemental": dict(ice=True, states="ordinary movement on ice unimpeded"),
    "thorn_maw": dict(roots=True, states="beyond root range unless uprooted"),
}
CHARGES = {"boar": dict(damage=2), "bison": dict(damage=2), "stone_ram": dict(damage=2), "giant_boar": dict(damage=0, shove=True)}
CHARGE_M = 6
PACK = {"wolf": 1}
PACK_KG = {"mule": 100}          # an authored capacity; every other body carries by the ordinary STR formula
CARRIES = ("giant_eagle",)       # may move with the creature it holds, within its carrying capacity
EXPOSED = {"world_turtle": 2}    # natural DR on a justified called strike at the exposed head or limbs


# R-M8-09(b): "next action/attack/check" riders are spent by the next qualifying act and end with the encounter.
ENCOUNTER_BOUND = ("condition:dread", "condition:hindered", "condition:numbed")
# R-M8-09(d): turn-bound riders end at the declared boundary of the named combatant ("caster" or "target").
VEIL = "place:sable_moth_swarm.veil"   # kept up one round at a time
SOLID = "state:solid"   # S4-00: struck by radiant damage, an incorporeal creature takes physical harm normally for a round
TURN_BOUND = {SOLID: "caster", "slow": "caster", "slow:through": "target", "dr:turn": "caster", VEIL: "caster"}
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
    for name, spec in SCENE_ABILITIES.get(key, {}).items():
        require(all(x in src["special_abilities_text"] for x in spec["states"]), "creature source changed: " + name)
        out[name] = {x: v for x, v in spec.items() if x != "states"}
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


EXTRAS = ("traits", "immune_conditions", "type_dr", "mundane", "incorporeal", "no_bleeding", "no_breathing", "ranks", "partial",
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
    if people.key_of(ref):
        require(ref["version"] == 1 and raw == people.raw(people.key_of(ref)), "unreviewed creature source")
        return json.loads(raw)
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
    if people.key_of(ref): return people.program(src)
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
    text = text_ = clauses(src)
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
        require(name.replace(" ", "") in text.lower() and (spec["advantage"] or ("rank%d" % spec["rank"] in text if spec["rank"] else "+%d" % spec["bonus"] in text)),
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
    raw = src["special_abilities_text"]
    forms = {s["form"] for s in SCENE_ABILITIES.get(key, {}).values()}
    for code, held in (("AREA", "area" in forms), ("TELEPORT", "teleport" in forms), ("SOOTHE", "soothe" in forms),
                       ("CONCEAL", "conceal" in forms or key == "mimic"), ("PLACE", bool(forms & {"place", "ignite", "light"})),
                       ("SENSE", key in SENSES), ("PASS", key in PASSAGES), ("CHARGE", key in CHARGES), ("PACK", key in PACK),
                       ("REACH", key == "giant_elk"), ("CARRY", key in PACK_KG), ("LOCATION", key in EXPOSED)):
        require(held == any(c_ == code for c_, _ in parts), "creature program unmapped: " + code)
    for table in (SENSES, PASSAGES):
        require(key not in table or table[key]["states"] in raw, "creature source changed")
    if key in CHARGES: require("6 m" in raw and ("resists shove STR+Athletics" if CHARGES[key].get("shove") else "+2 damage") in raw, "creature source changed: charge")
    if key in PACK: require("ally is adjacent to target, +%d attack" % PACK[key] in raw, "creature source changed: pack")
    if key == "giant_elk": require("Reach %d m" % attack["reach_or_range_m"] in raw, "creature source changed: reach")
    if key in PACK_KG: require("Pack capacity %d kg" % PACK_KG[key] in raw, "creature source changed: pack capacity")
    if key in CARRIES: require("movement while carrying subject to weight" in raw, "creature source changed: carrying")
    if key in EXPOSED: require("exposed head and limbs DR%d on justified called strike" % EXPOSED[key] in raw, "creature source changed: exposed parts")
    facts, i = [], 0
    for code, n in parts:
        if code == "FACT": facts.append("; ".join(text_[i:i + n]))
        i += n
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
    return dict(facts=facts, charge=CHARGES.get(key), pack=PACK.get(key, 0), sense=SENSES.get(key), passage=PASSAGES.get(key),
                exposed_dr=EXPOSED.get(key), scopes={n: dict(v) for n, v in scopes.items()}, builtin_shield=extra.get("builtin_shield", 0), regen=extra.get("regen", 0),
                volley=dict(extra["volley"]) if "volley" in extra else None, grapple=dict(grapple) if grapple else None, rider=dict(rider) if rider else None, modes={m: dict(speed=v, media=list(media) if media else None) for m, (v, media) in modes.items()},
                ranks=ranks, blocked=blocked, attack=attack, abilities=abilities_of(key, src), living=src["living"] is True,
                # R-M8-10: the typed terminal state of a nonliving body at 0 HP (None for a living one)
                remains=None if src["living"] is True else ("wreck" if src["category"] == "construct" else "destroyed"),
                affinities=named if src["resources"]["mp_max"] else [],
                traits=dict(extra.get("traits", {})), type_dr=dict(extra.get("type_dr", {})),
                mundane=tuple(extra.get("mundane", ())), incorporeal=extra.get("incorporeal", False), immune_conditions=tuple(extra.get("immune_conditions", ())),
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
    if people.key_of(ref):
        from . import equipment as eq
        actor.update(gear=people.dress(src), spells=[dict(x) for x in src["spells"]], copper=src["copper"])
        actor["carried_g"] = eq.mass(db, actor)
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
            and actor["affinities"] == prog["affinities"] and actor["spells"] == src.get("spells", []) and not actor["perks"], "creature magic differs from source")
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
        # QA-P2-15: done == seconds is completed work awaiting settlement of a stop at its final second; the roll
        # follows on the next request with no further time.
        require(material in candidates and 0 < integer(w["done"], 1) <= integer(w["seconds"], 1), "invalid harvest work")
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
                       adv=t["advantage"], dis=t["disadvantage"], lucky=t.get("lucky", False))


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
        for (key,) in db.execute("select id from effect where caster=? and channel in ('dr:turn',?)", (ident, VEIL)).fetchall():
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


def made_solid(db, ident, actor):
    """S4-00: one round, until the turn on which the radiant damage landed comes round again (six seconds outside a battle)."""
    from .encounter import stop_effect
    if not terms(db, actor)["incorporeal"]:
        return
    for (key,) in db.execute("select id from effect where target=? and channel=?", (ident, SOLID)).fetchall():
        stop_effect(db, key)
    turn = db.execute("select actor from combatant where position=(select turn from battle)").fetchone()
    _effect(db, turn[0] if turn else ident, ident, actor["creature"]["entry"], SOLID, 0)


def protect(db, actor, raw, terms_, flags, ident=None, natural=None):
    """Natural DR and authored type traits for a creature target; applied in encounter.damage for every source."""
    prog = terms(db, actor)
    if not prog:
        return raw, terms_
    injury_eligible(db, actor, terms_)   # already enforced before RNG at every entry point; kept as a backstop
    out = []
    # S4-00: incorporeal except in bright light (declared by the DM) or for a round after radiant damage
    ghostly = prog["incorporeal"] and not terms_.get("bright_light") and not (
        ident and db.execute("select 1 from effect where target=? and channel=?", (ident, SOLID)).fetchone())
    for r, supernatural in zip(raw, flags):
        traits = list(r["traits"])
        trait = prog["traits"].get(r["type"])
        if trait and trait not in traits:
            traits.append(trait)
        if r["type"] in prog["mundane"] and not supernatural and "resistant" not in traits:
            traits.append("resistant")
        if ghostly and r["type"] in PHYSICAL and "resistant" not in traits:
            traits.append("resistant")
        out.append(dict(r, traits=traits))
    if not terms_.get("bypass_armor"):
        eligible = [r["type"] for r in out if r["armor"] and "immune" not in r["traits"]]
        typed = min((prog["type_dr"].get(t, 0) for t in eligible), default=0)
        from .encounter import protection
        surge = protection(db, ident, "dr:turn") + protection(db, ident, "dr:shell") if ident else 0
        terms_ = {**terms_, "dr": max(terms_["dr"], prog["natural_dr"] if natural is None else natural),
                  "situational_dr": terms_.get("situational_dr", 0) + typed + surge}
    return out, terms_


def movement(db, actor):
    """The round's base allowance: a creature moves at the authored speed of its current mode (R-M8-08 d)."""
    prog = terms(db, actor)
    if prog:
        return prog["modes"][actor["creature"]["mode"]]["speed"]
    from .ancestry import held   # Fleetfoot and an elf's fleet of foot: before penalties and multipliers
    return 10 + c.perk_bonuses(db, actor["perks"]).get("movement_m", 0) + held(actor).get("movement_m", 0)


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
        result = FORMS[form](db, a, rolls)
        if form in ("restrain", "multi", "area"): e.reveal(db, a["actor"])
        return result
    fields(a, ("op", "actor", "target", "ability", "distance_m", "reason", "public"),
           ("harm", "target_reaction", "reaction_item", "sight_dependent", "visible", "resistance", "resistance_reaction"))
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
    prepared = None
    if "resistance_reaction" in a:
        # Clear Thought: a charged reaction, prepared and validated before any payment or RNG, spent exactly once.
        require(spec["form"] == "resisted" and spec.get("against") == "fear", "no magical fear to resist")
        from . import bindings
        prepared = bindings.resistance_reaction(db, target, other, a["resistance_reaction"], cause="magical_fear")
    resistance = None
    if spec["form"] == "resisted":
        cause = "supernatural_fear" if spec.get("against") == "fear" and spec.get("current") else None
        resistance = resistance_terms(db, target, spec["attribute"], spec["dc"], a.get("resistance"),
                                      "Resist " + a["ability"], spec.get("against"), cause)
        if prepared:
            resistance = dict(resistance, modifier=resistance["modifier"] + prepared[0]["modifier"])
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
    e.reveal(db, ident)
    result["applied"] = landed
    if prepared:
        result["resistance_reaction"] = e.spend_item_reaction(db, target, other, prepared)
        e.save(db, target, other)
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


def dispatch(db, a, rolls, aid=None, slot=0):
    op = a["op"]
    if op == "loot": return people.loot(db, a)
    if op == "award_coin": return people.award_coin(db, a)
    if op == "spawn_creature":
        fields(a, ("op", "actor", "creature", "place", "name"), ("public",))
        ident = identifier(a["actor"])
        require(not db.execute("select 1 from actor where id=?", (ident,)).fetchone()
                and not db.execute("select 1 from creator_draft where id=?", (ident,)).fetchone(), "identifier in use")
        c.record(db, a["place"], {"place"})
        actor, _ = sheet(db, a["creature"], a["place"], a["name"])
        person = db.execute("select 1 from canon where id=? and kind='npc'", (ident,)).fetchone()
        if person:   # an authored NPC takes this sheet: one identity, under the authored name
            from . import world
            require(people.key_of(a["creature"]) and a["name"] == world.item(db, ident, "npc")["name"], "a named NPC takes a person's sheet under the authored name")
        c.validate_actor(db, ident, actor)
        db.execute("insert into actor values(?,?)", (ident, k.encode(actor)))
        if person:
            from . import stories
            stories.dispatch(db, dict(op="introduce", id=ident, sheet=ident), aid, slot)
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
    if op == "creature_sense":
        return sense(db, a)
    if op == "see_through":
        return see_through(db, a, rolls)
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
    if seconds > done:
        out, elapsed = timed_activity(db, a["actor"], hero, seconds - done, a["safe"], also=[(a["creature"], beast)])
    else:   # resuming after a settlement at the exact completion second: the work is already done
        out, elapsed = {"decision_required": False}, 0
    pin = beast["creature"]   # QA-P2-09: the refreshed remains
    taken = pin["harvested"].get(material, 0)
    done += elapsed
    result = {"elapsed_seconds": elapsed, "tools": a["tools"]}
    if done < seconds or out.get("stop"):   # QA-P2-13: settle any interruption before the harvest roll
        if done: pin["work"][material] = dict(harvester=a["actor"], done=done, seconds=seconds, terms=declared)   # BB-09: no work, no record
        save(db, a["actor"], hero); save(db, a["creature"], beast)
        return {**result, "harvested": None, "remaining_seconds": seconds - done, **out}
    pin["work"].pop(material, None)
    from .ancestry import skill_bonus
    roll = rolls.check("Harvest", check["attribute"], c.derived(db, hero)["effective"][check["attribute"]],
                       rank(hero, check["skill"]), skill_bonus(hero, check["skill"]), check["dc"], who=hero)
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
    from .ancestry import skill_bonus
    roll = rolls.check("Escape", attribute, c.derived(db, actor)["effective"][attribute], e.rank(actor, skill), bonus + skill_bonus(actor, skill), dc, who=actor)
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


def _begin(db, a):
    """The creature, its program and the authored conditions of one scene ability, checked before payment or dice."""
    from . import encounter as e
    label(a["reason"], 2000)
    beast = c.load(db, a["actor"])
    e.living(beast, True)
    spec = terms(db, beast)["abilities"][a["ability"]]
    require(a.get("confirmed", []) == spec["needs"], "the DM confirms exactly: " + ("; ".join(spec["needs"]) or "nothing"))
    return beast, spec


def _timed(db, ident, target, entry, channel, seconds, concentration=False):
    key = __import__("uuid").uuid4().hex
    db.execute("insert into scheduled(id,due,prompt,decision,visible) values(?,?,'Private effect expires',0,0)",
               (key, k.state(db)["seconds"] + seconds))
    db.execute("insert into effect values(?,?,?,?,?,?,?,?,?)",
               (key, ident, target, entry["id"], entry["version"], channel, 0 if channel.startswith("place:") else 1, int(concentration), key))
    return key


def area(db, a, rolls):
    """A breath or pressure wave under R-M8-01: the DM declares who is exposed; each resists and takes its own dice."""
    from . import encounter as e
    from .atlas import colocated
    fields(a, ("op", "actor", "ability", "exposed", "reason", "public"), ("excluded", "confirmed"))
    ident = a["actor"]
    beast, spec = _begin(db, a)
    exposed = a["exposed"]
    require(isinstance(exposed, list) and 1 <= len(exposed) <= 64, "declare the exposed creatures")
    triggers = {"supernatural_damage", "damage"}
    for t in exposed:
        fields(t, ("target", "basis", "distance_m", "harm"), ("resistance", "target_reaction") + (("displacement_feasible",) if spec["push"] else ()))
        label(t["basis"])
        require(t["target"] != ident, "the area cannot include its source")
        require(integer(t["distance_m"], 0) <= spec["size_m"], "beyond the authored area")
        require(not spec["push"] or type(t.get("displacement_feasible")) is bool, "declare displacement feasibility before rolling")
        if "resistance" in t: claim(t["resistance"])
        other = c.load(db, t["target"])
        e.living(other)
        e.harm_for(db, other, t["harm"])
        require(t["harm"]["penetration"] == 0, "this ability does not penetrate armor")
    ids = [t["target"] for t in exposed]
    require(len(set(ids)) == len(ids), "a creature is exposed only once")
    for x in a.get("excluded", []):
        fields(x, ("target", "reason")); label(x["reason"])
        require(x["target"] not in ids, "a creature cannot be both exposed and excluded")
    require(colocated(db, [ident] + ids), "exposed creature is not present")
    payment = _pay_action(db, ident, beast, spec)
    spi = c.derived(db, beast)["effective"]["SPI"] if spec["spi"] else 0
    results = {}
    for t in exposed:
        who = t["target"]
        other = c.load(db, who)   # fresh: an earlier target's reaction may have spent this one's mana
        if other.get("life") == "dead":
            results[who] = {"dead": True}
            continue
        guard = e.reaction_spell(db, t["target_reaction"], who, other, triggers, {spec["type"]}, rolls, ident) if "target_reaction" in t else None
        test = resist(db, who, spec["attribute"], spec["dc"], t.get("resistance"), "Resist " + a["ability"], rolls)
        raw = max(0, rolls.dice("Area ability damage", *spec["dice"], spi))
        pools = [guard["pool"]] if guard and "pool" in guard else []
        dealt = e.damage(db, who, other, raw // (2 if test["met_dc"] else 1), spec["type"], t["harm"], rolls, pools=pools, supernatural=True)
        if pools: guard["absorbed"] = pools[0].get("absorbed", 0)
        e.save(db, who, other)
        results[who] = {"resisted": test["met_dc"], "damage": dealt, **({"reaction": guard} if guard else {})}
        if spec["push"]:
            results[who]["displaced_m"] = spec["push"] if t["displacement_feasible"] and not test["met_dc"] else 0
    return {"ability": a["ability"], "payment": payment, "area": {"shape": spec["shape"], "size_m": spec["size_m"]}, "targets": results}


def teleport(db, a, rolls):
    """A short step to a point the DM confirms. A creature that is held cannot teleport out of the hold (S4-03)."""
    from . import encounter as e
    fields(a, ("op", "actor", "ability", "distance_m", "at", "confirmed", "reason", "public"))
    beast, spec = _begin(db, a)
    label(a["at"], 120)
    require(integer(a["distance_m"], 1) <= spec["range_m"], "beyond ability range")
    require("restrained" not in e.movement_held(db, a["actor"]), "release the hold first")
    payment = _pay_action(db, a["actor"], beast, spec)
    return {"ability": a["ability"], "payment": payment, "teleported_m": a["distance_m"], "at": a["at"]}


def conceal(db, a, rolls):
    """Visual concealment, on the invisibility every sight-dependent attack already reads; a hostile act ends the actor's own."""
    from . import encounter as e
    from .atlas import colocated
    fields(a, ("op", "actor", "ability", "reason", "public"), ("companions", "confirmed"))
    ident = a["actor"]
    beast, spec = _begin(db, a)
    group = a.get("companions", [])
    require(isinstance(group, list) and len(group) <= spec["companions"], "too many companions")
    for t in group:
        fields(t, ("target", "willing"))
        require(t["willing"] is True and t["target"] != ident, "each companion must be another, willing creature")
        e.living(c.load(db, t["target"]))
    everyone = [ident] + [t["target"] for t in group]
    require(len(set(everyone)) == len(everyone), "companions must be distinct")
    require(colocated(db, everyone), "companion is not present")
    require(not db.execute("select 1 from effect where caster=? and channel='state:invisible'", (ident,)).fetchone(), "already concealed")
    require(not spec["concentration"] or not e.maintained(db, ident), "already concentrating")
    payment = _pay_action(db, ident, beast, spec)
    made = {who: _timed(db, ident, who, beast["creature"]["entry"], "state:invisible", spec["seconds"], spec["concentration"]) for who in everyone}
    return {"ability": a["ability"], "payment": payment, "concealed": made, "seconds": spec["seconds"]}


def place(db, a, rolls):
    """An effect fixed in the scene (mist, ice, a duplicate, an illusion), recorded like a placed dose with its own lifetime."""
    from . import encounter as e, features
    fields(a, ("op", "actor", "ability", "at", "reason", "public"), ("confirmed",))
    ident = a["actor"]
    beast, spec = _begin(db, a)
    label(a["at"], 120)
    entry = beast["creature"]["entry"]
    channel = "place:%s.%s" % (entry["id"][9:], a["ability"])
    require(not db.execute("select 1 from effect where caster=? and channel=?", (ident, channel)).fetchone(), "that effect is still active")
    require(not spec["concentration"] or not e.maintained(db, ident), "already concentrating")
    payment = _pay_action(db, ident, beast, spec)
    if spec["seconds"]:
        key = _timed(db, ident, ident, entry, channel, spec["seconds"], spec["concentration"])
    else:   # the moth swarm pays for its veil each round
        key = _effect(db, ident, ident, entry, channel, 0)
    features.create_dose(db, key, entry, ident, a["at"], None, spec["place"], None, origin="creature")
    return {"ability": a["ability"], "payment": payment, "feature": key, "effect_id": key, **spec["place"],
            **({"seconds": spec["seconds"]} if spec["seconds"] else {"until": "its next turn"})}


def ignite(db, a, rolls):
    """The flame elemental sets suitable matter alight. The row gives no damage, so the fire's consequences are the DM's."""
    fields(a, ("op", "actor", "ability", "at", "confirmed", "reason", "public"))
    beast, spec = _begin(db, a)
    label(a["at"], 120)
    return {"ability": a["ability"], "payment": _pay_action(db, a["actor"], beast, spec), "ignited": a["at"]}


def light(db, a, rolls):
    """The lantern moth dismisses or renews its light at will: no action, mana or damage."""
    from . import encounter as e
    fields(a, ("op", "actor", "ability", "lit", "reason", "public"))
    ident = a["actor"]
    beast, spec = _begin(db, a)
    row = db.execute("select id from effect where target=? and channel=?", (ident, UNLIT)).fetchone()
    require(type(a["lit"]) is bool and a["lit"] == bool(row), "the light is already in that state")
    if row:
        e.stop_effect(db, row[0])
    else:
        entry = beast["creature"]["entry"]
        db.execute("insert into effect values(?,?,?,?,?,?,?,?,?)",
                   (__import__("uuid").uuid4().hex, ident, ident, entry["id"], entry["version"], UNLIT, 0, 0, None))
    return {"ability": a["ability"], "lit": a["lit"], "radius_m": spec["radius_m"] if a["lit"] else 0}


def soothe(db, a, rolls):
    """The mercy serpent holds one identified mundane poison back for a minute. Recorded venom waits; it is not cured."""
    from . import encounter as e
    fields(a, ("op", "actor", "target", "ability", "distance_m", "toxin", "confirmed", "reason", "public"), ("venom",))
    ident, target = a["actor"], a["target"]
    beast, spec = _begin(db, a)
    label(a["toxin"], 120)
    require(integer(a["distance_m"], 0) == 0, "a touch: out of range")
    other = c.load(db, target)
    e.living(other)
    biological(db, other, "soothing a poison")
    item = next((x for x in other.get("delayed", []) if x["id"] == a.get("venom")), None)
    require("venom" not in a or item, "that venom is not in this body")
    require(not db.execute("select 1 from effect where target=? and channel='state:poison_held'", (target,)).fetchone(), "a poison is already held back")
    payment = _pay_action(db, ident, beast, spec)
    other = c.load(db, target)
    now = k.state(db)["seconds"]
    if item:
        item = next(x for x in other["delayed"] if x["id"] == a["venom"])
        if "due" in item:
            item["due"] += spec["seconds"]
            db.execute("update scheduled set due=? where id=?", (item["due"], VENOM_PREFIX + item["id"]))
        else:
            item.setdefault("applied", now)
            world_venom(db, item, now + spec["seconds"])
        e.save(db, target, other)
        return {"ability": a["ability"], "payment": payment, "held": a["toxin"], "venom_due": item["due"]}
    key = _timed(db, ident, target, beast["creature"]["entry"], "state:poison_held", spec["seconds"])
    return {"ability": a["ability"], "payment": payment, "held": a["toxin"], "effect_id": key, "seconds": spec["seconds"]}


def sees_dark(actor, light_, distance_m):
    """The night owl's sight in ordinary dim light and ordinary darkness."""
    entry = (actor.get("creature") or {}).get("entry", {}).get("id", "")
    return entry == "creature.night_owl" and light_ in ("ordinary_dim", "ordinary_darkness") and distance_m <= SENSES["night_owl"]["range_m"]


def sense(db, a):
    """Whether an authored sense finds a creature: no roll, no action. An attack guided by it is not sight-dependent."""
    from . import encounter as e
    from .atlas import colocated
    fields(a, ("op", "actor", "target", "confirmed", "reason", "public"), ("distance_m",))
    label(a["reason"], 2000)
    beast = c.load(db, a["actor"])
    e.living(beast, True)
    spec = (terms(db, beast) or {}).get("sense")
    require(spec, "no authored special sense")
    require(a["target"] != a["actor"] and colocated(db, [a["actor"], a["target"]]), "the target is not present")
    c.load(db, a["target"])
    require(("distance_m" in a) == bool(spec["range_m"]), "declare the distance exactly for a ranged sense")
    require(not spec["range_m"] or integer(a["distance_m"], 0) <= spec["range_m"], "beyond the authored sense")
    require(a["confirmed"] == spec["needs"], "the DM confirms exactly: " + "; ".join(spec["needs"]))
    return {"sense": spec["sense"], "located": a["target"]}


def see_through(db, a, rolls):
    """Investigation against a mirror sphinx's illusion or a still mimic, each side rolling. A tie keeps the deception (D01)."""
    from . import adjudication as adj, encounter as e, features
    from .ancestry import skill_bonus
    from .atlas import together
    fields(a, ("op", "actor", "reason", "public"), ("feature", "target", "stationary"))
    label(a["reason"], 2000)
    who = a["actor"]
    actor = c.load(db, who)
    e.living(actor, True)
    require(("feature" in a) != ("target" in a) and ("stationary" in a) == ("target" in a), "name one illusion or one still creature")
    if "feature" in a:
        f = features.row(db, a["feature"])
        require(json.loads(f["terms"]).get("illusion") and (f["source"] == "creature.mirror_sphinx" or f["origin"] == "spell"), "nothing here is revealed by investigation")
        require(features.where(db, who) == f["place"], "the feature is not here")
        owner = c.load(db, f["owner"])
        attribute, standing = "INT", 5
        if f["origin"] == "spell":   # the magic's own pinned strength
            basis = db.execute("select * from effect_basis where effect=?", (f["effect"].partition(":")[0],)).fetchone()
            attribute, standing = None, sum(basis[n] for n in ("attribute", "proficiency", "affinity", "modifier"))
    else:
        owner = c.load(db, a["target"])
        together(db, [who, a["target"]])
        require((owner.get("creature") or {}).get("entry", {}).get("id") == "creature.mimic" and owner["resources"]["hp"] > 0, "that creature does not mimic objects")
        require(a["stationary"] is True, "a moving mimic is not disguised")
        attribute, standing = "AGI", e.rank(owner, "Stealth")
    e.consume_turn(db, who)
    mine = rolls.dice("See through: Investigation", 1, 20, c.derived(db, actor)["effective"]["INT"] + e.rank(actor, "Investigation") + skill_bonus(actor, "Investigation"))
    theirs = rolls.dice("See through: deception", 1, 20, (c.derived(db, owner)["effective"][attribute] if attribute else 0) + standing)
    return {"revealed": mine > theirs, **({"rolls": adj.projection(rolls.records, {"1": "concealed"})} if a["public"] else {})}


def attack_scene(db, a, ident, actor, target, other):
    """The scene terms of one physical attack: a charge, a pack ally, or exposed parts. Checked before payment and dice."""
    from . import encounter as e
    from .atlas import colocated
    claimed = {"charge", "pack_ally", "exposed"} & a.keys()
    if not claimed:
        return {}
    out = {}
    prog = terms(db, actor) if claimed & {"charge", "pack_ally"} else None
    require(prog or claimed == {"exposed"}, "only a creature's natural attack has these terms")
    require(claimed == {"exposed"} or a.get("weapon") is None and a.get("profile") is None, "only a creature's natural attack has these terms")
    if "charge" in a:
        spec = prog["charge"]
        require(spec, "this creature has no charge")
        fields(a["charge"], ("approach_m",), ("outcome", "creature_scope") if spec.get("shove") else ())
        require(not spec.get("shove") or a["charge"].get("outcome") in ("displaced", "prone"), "declare what the shove would do")
        row = db.execute("select moved from combatant where actor=?", (ident,)).fetchone()
        run = integer(a["charge"]["approach_m"], 0)
        require(row and CHARGE_M <= run <= row["moved"], "a charge needs 6 m of straight movement this turn, in battle")
        out["damage"] = spec["damage"]
        if spec.get("shove"):
            level, extra = e.rank(other, "Athletics"), 0
            if "creature_scope" in a["charge"]:
                floor, extra, _ = scoped(db, other, a["charge"]["creature_scope"], "Athletics", "forced")
                level = max(level, floor)
            out["shove"] = dict(outcome=a["charge"]["outcome"], rank=level, extra=extra)
    if "pack_ally" in a:
        require(prog["pack"], "this creature has no pack attack")
        ally = a["pack_ally"]
        require(ally not in (ident, target), "the ally is a third creature")
        e.living(c.load(db, ally), True)
        require(colocated(db, [ident, ally]), "the ally is not present")
        out["accuracy"] = prog["pack"]
    if "exposed" in a:
        spec = terms(db, other)
        require(a["exposed"] is True and spec and spec["exposed_dr"] is not None and a.get("maneuver") == "called",
                "a called strike at a creature's authored exposed parts")
        out["natural"] = spec["exposed_dr"]
    return out


def charge_shove(db, ident, target, other, spec, total, rolls):
    """The giant boar's hit: the target resists with STR + Athletics against the attack total, or is moved or felled."""
    from . import adjudication as adj
    from .ancestry import skill_bonus
    if other.get("life", "alive") == "dead":
        return {"applied": False}
    mine = c.perk_effects(db, other)
    keys = ("resist_grapple_shove",) + (("resist_prone",) if spec["outcome"] == "prone" else ())
    extra = spec["extra"] + skill_bonus(other, "Athletics") + sum(sum(mine.get(x, [])) for x in keys)
    test = rolls.check("Resist the charge", "STR", c.derived(db, other)["effective"]["STR"], spec["rank"], extra, total, who=other)
    if test["met_dc"]:
        return {"applied": False}
    if not db.execute("select 1 from condition_instance where target=? and source=? and kind=?", (target, ident, spec["outcome"])).fetchone():
        adj.condition(db, target, ident, spec["outcome"], "shove")
    return {"applied": True, "outcome": spec["outcome"]}


def move_scene(db, ident, mover, a, meters):
    """The scene terms of one battle move. Returns the extra metres spent and what to report."""
    from . import encounter as e
    prog = terms(db, mover) or {}
    spec, out, extra = prog.get("passage") or {}, {}, 0
    require(("roots" in a) == bool(spec.get("roots")), "declare whether the thorn maw stays in root range" if spec.get("roots") else "no root range applies")
    if "roots" in a:
        require(a["roots"] in ("within_range", "uprooted"), "it cannot pursue beyond root range unless uprooted")
    if "passage" in a:
        p = a["passage"]
        require("through" in spec, "no authored passage for this creature")
        fields(p, ("through", "meters") + (("clear_end",) if spec.get("clear") else ()))
        require(p["through"] == spec["through"], "this creature passes only through " + spec["through"])
        require(not spec.get("clear") or p["clear_end"] is True, "it cannot end inside")
        extra = integer(p["meters"], 0, meters) * (spec["cost"] - 1)
        if spec.get("action"): e.consume_turn(db, ident)
        out["passed"] = spec["through"]
    if "carrying" in a:
        held = a["carrying"]
        fields(held, ("target", "weight_kg"))
        require(prog and mover["creature"]["entry"]["id"][9:] in CARRIES, "this creature does not carry what it holds")
        require(db.execute("select 1 from condition_instance where target=? and source=? and kind='restrained'", (held["target"], ident)).fetchone(),
                "it carries only a creature it is grappling")
        load = integer(held["weight_kg"], 1) * 1000 + c.load(db, held["target"])["carried_g"] + mover["carried_g"]
        require(load <= c.derived(db, mover)["carry_kg"] * 1000, "too heavy to carry")
        out["carried"] = held["target"]
    return extra, out


def dm_view(db, actor):
    """DM scope: a creature's authored prose and every term the engine applies for it, with what is left to the DM."""
    beast = c.load(db, actor)
    prog = terms(db, beast)
    require(prog, "not a creature")
    src = source(db, beast["creature"]["entry"])
    view = {x: prog[x] for x in ("modes", "abilities", "scopes", "rider", "grapple", "volley", "charge", "pack", "sense", "passage", "exposed_dr",
                                 "traits", "type_dr", "incorporeal", "facts", "blocked")}
    attack = {x: str(v) if isinstance(v, Decimal) else v for x, v in prog["attack"].items()}
    return dict(actor=actor, name=beast["profile"]["name"], entry=beast["creature"]["entry"], authored=src["special_abilities_text"],
                behavior=src["behavior"], resources=beast["resources"], mode=beast["creature"]["mode"], attack=attack,
                natural_dr=prog["natural_dr"], **{x: v for x, v in view.items() if v},
                **(dict(carries=[g["entry"]["id"] for g in beast["gear"]], attacks=people.strikes(db, beast), spells=[x["id"] for x in beast["spells"]], copper=beast["copper"]) if people.key_of(beast["creature"]["entry"]) else {}))


FORMS = {"restrain": restrain, "surge": surge, "shell": shell, "multi": multi, "heal": heal, "area": area, "teleport": teleport,
         "conceal": conceal, "place": place, "ignite": ignite, "light": light, "soothe": soothe}


# BEGIN GENERATED ANIMAL ELIGIBILITY
# Round two A6 (Q-M83-03): a reviewed, derived per-creature classification pinned to the exact source row digest of
# each revision; the source rows are never mutated. "ordinary" implies animal. "animal": an animal, not an ordinary
# one. "review": marginal (magical beasts, monstrosities); refused as ambiguous before payment until reviewed row by
# row. "no": sapient, nonliving or elemental. Controls: wolf ordinary, Elder Treant no.
ANIMAL_ELIGIBILITY = {
    "creature.abyssal_leviathan": ("no", "sapient", {1: "6b48330e7e609d6f8a9e31667bee680ed46d5cd4e041299b3ef204499d962a41"}),
    "creature.arcane_elemental": ("no", "sapient", {1: "56a410802b4f69075b8f042817f42285ada9097ad5bdd87ee21ac243cbcc8926"}),
    "creature.armored_skeleton": ("no", "nonliving", {1: "c2df18db9ba94d3c8cea27c8109159e319e188275ff5903d5311d555554f483b"}),
    "creature.ash_dragon": ("no", "sapient", {1: "30a2355ac14b50ba541e3beaea8597c6f87157927e86cab8e9c0b521323d33a0"}),
    "creature.astral_colossus": ("no", "sapient", {1: "c821b0f90ac8588fac1b8d85564f7c851f5cf2fc726f112126822e603b2f65be"}),
    "creature.badger": ("ordinary", "mundane living wildlife", {1: "4d3365d36abed52e2be219998bb1ca1b537938958154b8deaa604b7e973c82a9"}),
    "creature.basilisk": ("review", "monstrosity: marginal, awaits per-row review", {1: "d65161fdb11499840cd225a22efb70805742d03707225a5101b060f363cd3d38"}),
    "creature.bear": ("ordinary", "mundane living wildlife", {1: "288a9b626af77210cba50c70bbf67657dc3a1b6d6c426841c3e2963b929a6507"}),
    "creature.bison": ("ordinary", "mundane living wildlife", {1: "c06934962a326fea25ab25d1a1ead0f0a6ca11981f2404990bd083c1303248ef"}),
    "creature.boar": ("ordinary", "mundane living wildlife", {1: "61a1c7fc3c6f009d121080980c8607ebda1a19b2f0e59a4907c9f65627e10e00"}),
    "creature.bone_colossus": ("no", "nonliving", {1: "e509ce17ed87ebc2717d01c4bece790440153e75ae1e401302bf82fb0d0e9a53"}),
    "creature.bronze_guard": ("no", "nonliving", {1: "950b9198c894f6a5ecef13ce2ef95ee88e482bad407676081f159ebf383b580b"}),
    "creature.burrow_wyrm": ("review", "monstrosity: marginal, awaits per-row review", {1: "6a54281f719fd1a2eadb45b93cf4114581b62b55f69275e6e9f721082d29bef2"}),
    "creature.carrion_crawler": ("review", "monstrosity: marginal, awaits per-row review", {1: "afd5cbb63dbe608a6723816bf9c3d563a6e7bebfd38da6edb014d17f324a034b"}),
    "creature.cave_troll": ("review", "monstrosity: marginal, awaits per-row review", {1: "2121b454eb029d87a8e16b02c0ee792502c3d312ddd8c0f1f7974b062cbbb6f1"}),
    "creature.cinder_tortoise": ("review", "magical beast: marginal, awaits per-row review", {1: "ca83b6f798c52354a1f4d3d9ac78da74314e38e40d2891ea4f86ad28866295a6"}),
    "creature.clay_servant": ("no", "nonliving", {1: "b1e42ac896ae668bc77f0be2d51f163441cf0168c4feec3f1d41428ea5757afa"}),
    "creature.clockwork_hound": ("no", "nonliving", {1: "6bcb74060c244d7d6f6bf5a8a19ed1230dc13bb5b73b2ab0269c340643aded50"}),
    "creature.crocodile": ("ordinary", "mundane living wildlife", {1: "e4789347caee7da40b4c1e0d52e149e5d9efda0535301455cbe69f9895d9f00a"}),
    "creature.crypt_oracle": ("no", "sapient", {1: "fec381ac096fc40489a72ee5384d938aa708e350bbf310fea5f724588f4efeed"}),
    "creature.crystal_sentinel": ("no", "nonliving", {1: "673a396252ff52fe5e890da89c4ace9a1c4911957113918aee5a3bd4ca1c448a"}),
    "creature.drowned_dead": ("no", "nonliving", {1: "51bcaf465432a5593b8d274079784a2b484235122e53aa8f13651b06d3daf8f4"}),
    "creature.eagle": ("ordinary", "mundane living wildlife", {1: "fde4131f668371753590e8a50373d88de858adb3b14ab443408798baac413a95"}),
    "creature.elder_treant": ("no", "sapient", {1: "63e149cc7bc3e46dfa4ccb5f4ae406c6cdbb4cd15ff26d3f46d788f35cf78418"}),
    "creature.elk": ("ordinary", "mundane living wildlife", {1: "efe4bd8458b71d07cedaf3c8a8318ebf1816eb59459e8e88db534ad6825aee9b"}),
    "creature.ember_hound": ("review", "magical beast: marginal, awaits per-row review", {1: "25ce8a508be45be4a1bb92f29b63ba4d7f7f67027b786d9134320d07d8c083d8", 2: "b376d355752e2f7fbfbcf42ff891abdb9cd5f996d8be9e897b44019e24dd17e9"}),
    "creature.flame_elemental": ("no", "nonliving", {1: "0322a99e12df390403825dbb428cc26560aa2e204184ee7431a7d754ddf5096a"}),
    "creature.folding_hound": ("review", "magical beast: marginal, awaits per-row review", {1: "2e827617e157e75e46a6cf5592dcd524ba7374212ad9e41fcf02e5104a2fda29"}),
    "creature.fox": ("ordinary", "mundane living wildlife", {1: "05abd6322bb63542a8ec84b123a7ec513e4af9cb33bf28063f9a4cd886786bc2"}),
    "creature.frost_elemental": ("no", "nonliving", {1: "c75a6ac5604675870e4e4ce755538113ce9e137acbdec286e7ef4f716eefd5c4"}),
    "creature.frost_hare": ("review", "magical beast: marginal, awaits per-row review", {1: "c8f99acdc67604912926cfbe5bda7305ec80ae9d78ad158317f390d95091b3ad"}),
    "creature.ghoul": ("no", "nonliving", {1: "72002bd7ef7291dfc54809a0e3dff7e1a705ddc148fdbf79ea5e55e193bc11af"}),
    "creature.giant_bat": ("animal", "living nonmagical giant fauna; not ordinary in scale", {1: "1882df71b95654bd680dcbd15b609646d0af81bd8ebce4f030dc4ace6bb6974e"}),
    "creature.giant_boar": ("animal", "living nonmagical giant fauna; not ordinary in scale", {1: "149503ce9617ccbca3e95f6b1fe00e5847d5badc13958a52a19ca00a4c5d0393"}),
    "creature.giant_centipede": ("animal", "living nonmagical giant fauna; not ordinary in scale", {1: "f66e3ce2dd3f5b4673784a7090c197486e69b18a8eb64ffb3a284314e0e86a8d"}),
    "creature.giant_crab": ("animal", "living nonmagical giant fauna; not ordinary in scale", {1: "17135992b7e7436582460976ee25765cffd9e9439c12161079a277d1a13b06ae"}),
    "creature.giant_eagle": ("animal", "living nonmagical giant fauna; not ordinary in scale", {1: "66dbd9e8b5d4434149a9fe13b9ff089680387cae09fa8aea87760b83e3951271"}),
    "creature.giant_elk": ("animal", "living nonmagical giant fauna; not ordinary in scale", {1: "cf74a6ab48d5e1ca1ca95dec21226283c0d9404f48050d693dc72abb8e36bfa9"}),
    "creature.giant_frog": ("animal", "living nonmagical giant fauna; not ordinary in scale", {1: "da30af4114a078a4ec4581083ee1c943718bd36daa44e97b418bdd49e79a6b2d"}),
    "creature.giant_lizard": ("animal", "living nonmagical giant fauna; not ordinary in scale", {1: "8f9d77c309b93fe71f2289af5bb2b79af396582e4edb3a90da9a6a173d8c4bd8"}),
    "creature.giant_rat": ("animal", "living nonmagical giant fauna; not ordinary in scale", {1: "2eed55498bb3de0eaa12a8260855a5165700a1a9804d0c2383a4ab1e63211444"}),
    "creature.giant_spider": ("animal", "living nonmagical giant fauna; not ordinary in scale", {1: "1d915e8ab2d2bf576139d1c20c6854243eb990c2c1133d6f79ced6a9e1008db9"}),
    "creature.glass_serpent": ("review", "magical beast: marginal, awaits per-row review", {1: "922fee91e3f504063aca9555c04050e732919c97292514ac0abcd29b64944639"}),
    "creature.horse": ("ordinary", "mundane living wildlife", {1: "155f3608001c45132392154466a7dc6f4cf24d2f7edcdfc688fb50439571ca3b"}),
    "creature.hound": ("ordinary", "mundane living wildlife", {1: "178c2994e829bef1996ae22eb2aae510220d67d49e88e593baec1941a8218d61"}),
    "creature.iron_golem": ("no", "nonliving", {1: "5b384ef1eac5590daed662863474d6949062a41e05487a1bb9a5e0182615f47f"}),
    "creature.ironback_boar": ("review", "magical beast: marginal, awaits per-row review", {1: "5a71c33c780f2c2d81c8d17e7efb54402cfc5c16982cbcbbcc8e46702278f441"}),
    "creature.lantern_moth": ("review", "magical beast: marginal, awaits per-row review", {1: "c1847feb6187be310591e53051664549f7fb2c31d517ebce1717ebc7ad12a94b"}),
    "creature.lynx": ("ordinary", "mundane living wildlife", {1: "77b73a5174855bae036715c27ee4b25ba891ce525abfbfd312e2825916561395"}),
    "creature.manticore": ("no", "sapient", {1: "fb2ef78394518948807e4ba9398c4b4451a6eb6dd1d88a74b16bc867eac26dcd"}),
    "creature.marsh_hydra": ("review", "monstrosity: marginal, awaits per-row review", {1: "3aca2bdfcd7b41ef0e9aaae4fa9e781148432d9c94d5c91f827de45d0ab157fb"}),
    "creature.mercy_serpent": ("review", "magical beast: marginal, awaits per-row review", {1: "30327035107689b2e2c1b4168999266c0f3b22a460a3d43030f1a3a8c1aec621"}),
    "creature.mimic": ("review", "monstrosity: marginal, awaits per-row review", {1: "6488ada773cf96107e9a048a1e191584cb49e5294d6030d40aefb4a8c4a09edd"}),
    "creature.mire_lurker": ("review", "monstrosity: marginal, awaits per-row review", {1: "277fada98f232d5b0037c8a7c06f3e8a1271087d9e90b66063685692f077b987"}),
    "creature.mirror_beast": ("review", "monstrosity: marginal, awaits per-row review", {1: "ff9743db7af6d455dfa0dee7bfa1c590ceb7e65441e35825d2fbd49a72a2d5c1"}),
    "creature.mirror_sphinx": ("no", "sapient", {1: "8e4889a8a497258255e3c246b2e0169d5cbc8f01232bf20d8e84fda4e5cd4ae1"}),
    "creature.mist_stag": ("review", "magical beast: marginal, awaits per-row review", {1: "b40b08c48f92ae8e2e27531a49b965f1c8e80d9cd6d790e02b28f74fad2442f8"}),
    "creature.mule": ("ordinary", "mundane living wildlife", {1: "8035953407e56962d0e625bd7b8ff58336ae7f2627b39602f1098b55d4adf621"}),
    "creature.night_court_stag": ("no", "sapient", {1: "4b9209dcd2c19b540a698563e1eb24c82451ea2d9a1266aee9376e0e192c0f1d"}),
    "creature.night_owl": ("review", "magical beast: marginal, awaits per-row review", {1: "a00ba1c599b3140c253fd2e356aa465ef1c7b6d1b1010d6681c89da46a58dc3a", 2: "206ba0d7737304772fa46e3492f47499335dd941af96c4ec0d16b40e68b5d244"}),
    "creature.obsidian_sentinel": ("no", "nonliving", {1: "aa503c707343b0b8b74b2dee4708892d198ac018fb829c884ec21b15a99ed4c6"}),
    "creature.orchid_mantis": ("review", "magical beast: marginal, awaits per-row review", {1: "e64bd384c31f06f72302466bea7d1ef2d139ca7e68d22b61f1b0d78fd98557b4"}),
    "creature.otter": ("ordinary", "mundane living wildlife", {1: "acdce6029c0e924467da64ba40f848ea161b88c9112111326bf8f88affe69800"}),
    "creature.panther": ("ordinary", "mundane living wildlife", {1: "2ec20653915d0f669dd56cd3024854ba5536e90b85c63142b38dcc17a1f33751"}),
    "creature.paper_familiar": ("no", "nonliving", {1: "a2c094736e6e5d5862c2f42120d89a66b27431ffc9708a6bdea0971c61b29727"}),
    "creature.phoenix": ("no", "sapient", {1: "c3f270e06bdab912c7eb124e25b56829a5b67706a2a9628d5534779c5b0277ec"}),
    "creature.prism_gecko": ("review", "magical beast: marginal, awaits per-row review", {1: "89eaaf69925b291fd97fe7e1fd64115382d70c7a18c8fafba4e763c14bcedcc9"}),
    "creature.radiant_elemental": ("no", "nonliving", {1: "230325232b0f5265d6c5230abda41d905c6bda378707496ff4a182f598b8a1b7"}),
    "creature.rat": ("ordinary", "mundane living wildlife", {1: "eb2a107db60b5ca54153e5be25aea33198f22e34a0cbcce72db11cbc22dffb5d"}),
    "creature.raven": ("ordinary", "mundane living wildlife", {1: "8f031240650631853dd45e761f7a9696444840b27cf420992938a98a9b34362b"}),
    "creature.reef_kraken": ("review", "monstrosity: marginal, awaits per-row review", {1: "9c00ad7c9a6d8262dc21129b94345297cebeb04172a56129d2a36ac963f7f844"}),
    "creature.revenant": ("no", "sapient", {1: "86784c38609a2edbbf8e225e07f0fef452898bde9a487f5dbb399adc6d0c8682"}),
    "creature.rime_wolf": ("review", "magical beast: marginal, awaits per-row review", {1: "9770827dfbbb8f59e3c735e8bf344ca5470399a3b2c98881e03c3530b7723cd0"}),
    "creature.sable_moth_swarm": ("review", "magical beast: marginal, awaits per-row review", {1: "efcb71d7eb73c911c825f47e444c30397de1bb99bce5d1845782562fe7dd099f"}),
    "creature.salt_horror": ("no", "nonliving", {1: "ad6da11d3821a482c94163745b83d5fd27db7d38b95d0c0f14dc2f27403b6d14"}),
    "creature.shade_elemental": ("no", "elemental nature", {1: "8e7307946299dfc09abf138ae549b591e7fa53d08d815f506e9a2e4b56e4236f"}),
    "creature.shade_fox": ("review", "magical beast: marginal, awaits per-row review", {1: "b21e77702c55c8998a250214e337f6f1fca431a57ba8303d4718afe496aa7ff4"}),
    "creature.shark": ("ordinary", "mundane living wildlife", {1: "a8c89330afc71507e42e6177fc39240b60705844139a9abdffe3786372e35424"}),
    "creature.skeleton": ("no", "nonliving", {1: "43887699c28eef08bcbc3ed0e91e740cd5b82affe901af65a490fd717a1af26e"}),
    "creature.snake": ("ordinary", "mundane living wildlife", {1: "d34e66a3236fe24d591d0163d9b0bd1d7e9784195e92dd9171f3c96f41fe4b8c"}),
    "creature.stag": ("ordinary", "mundane living wildlife", {1: "4dc9a50c1102aad83eb0e66f4b5eecb21157c43878d1ea92bcd797ed6d9d9c97"}),
    "creature.stone_elemental": ("no", "nonliving", {1: "4dfbb308f3b2cf818b8c869d22fadc3962aae5669ede0454d00a7daf54b81a9a"}),
    "creature.stone_golem": ("no", "nonliving", {1: "43faceed84aa882d37c10957e3b07b5431870ce90eaab5980ab748f51f8ba3c3"}),
    "creature.stone_ram": ("review", "magical beast: marginal, awaits per-row review", {1: "d9217396746f9d38d50cade68a3fbb3b6112f787d7fc3d6fb3d7f7da24a35a79"}),
    "creature.storm_dragon": ("no", "sapient", {1: "bedaade372b1d630e95d75fbe188432fdef384125a701f2144324aca0e721057"}),
    "creature.storm_elemental": ("no", "nonliving", {1: "fb20747d034c141b768621f0c9a454185814106bee6dc0dc279b034e833c10c3"}),
    "creature.sunwing": ("review", "magical beast: marginal, awaits per-row review", {1: "bad7c3ef1168bc95d97b8b6873b21fc1e66f9503861fb052b391db7d9789b79c"}),
    "creature.thorn_maw": ("review", "monstrosity: marginal, awaits per-row review", {1: "426e41e9e8a8851d2101ce8e18c1e8892597bb54ffb9d8007166ba7907562ca5"}),
    "creature.thunderhawk": ("review", "magical beast: marginal, awaits per-row review", {1: "a95ad2cbc3210a494cc0dbef7b7575b3f4837ece89d4c6cb3b2e38367a5d6621", 2: "9215a6e251090647a98b66eb15b3b540da8a7f861d806b46189700eeaf72c8bd"}),
    "creature.verdant_elemental": ("no", "elemental nature", {1: "1dc24b2bcb776a03e729e4cc9b5cfd2856d6323a7f2d52db4a384d8358730bd7"}),
    "creature.vinecat": ("review", "magical beast: marginal, awaits per-row review", {1: "15e37663ab54077423ba0c3ea68511d580947edc86b208c3fcb18cc465c9b4d2"}),
    "creature.weaver_automaton": ("no", "nonliving", {1: "a0e03bc4ca8f0c8859f28df5aa7e4c1479e094e5e889cdfdfe2846ada58482f0"}),
    "creature.whisper_ray": ("review", "magical beast: marginal, awaits per-row review", {1: "711ef9dbc2e19122f7defcad3b536ccd0f2af0a8107bcae139ef01c26c638b24"}),
    "creature.white_dragon": ("no", "sapient", {1: "972a18481641b9daba16e7160c868f12023e30719073040bd9bb3d1e4dfa5705"}),
    "creature.wight": ("no", "sapient", {1: "cbcf8defbb908ed6d54158f807182ea88c82e4e434e88b104090dd5e55988eeb"}),
    "creature.wolf": ("ordinary", "mundane living wildlife", {1: "3b806b5d7830fac45fc4d23b705616266c5e4f6caf9bacc82ad846d4e2d15419"}),
    "creature.wood_sentinel": ("no", "nonliving", {1: "577cf171ced85e34ffede2cedea34d174951280f32d46e3ee5c6288b7426b51f"}),
    "creature.world_turtle": ("no", "sapient", {1: "550aa400d2135e35ad686d61f6ea694b0370417673d78fd59d1a082ab359932d", 2: "b0a5350fff5d5be868208c0ed10bcc7ce94ac8d45b1f9753b3896237b5cfa548"}),
    "creature.wraith": ("no", "sapient", {1: "a51520680b8d0aa8ca665a7461a4fce071b6e3a903e98db4986ee143e0489457"}),
    "creature.zombie": ("no", "nonliving", {1: "ef214e6647d47be07a7c97607706694c325b8bc9708d022ebff92f4a975afd4e"}),
}
# END GENERATED ANIMAL ELIGIBILITY


def animal_eligible(db, actor, ordinary, what="this spell"):
    """A6: the target is a reviewed animal (or ordinary animal) creature sheet whose pinned source still matches."""
    require("creature" in actor and actor.get("life", "alive") != "dead", what + " needs a living animal target")
    entry = actor["creature"]["entry"]
    review = ANIMAL_ELIGIBILITY.get(entry["id"])
    require(review, "no reviewed animal eligibility for this creature")
    data = c.record(db, entry, {"creature"})
    digest = hashlib.sha256(data["m6_source"].encode()).hexdigest()
    require(review[2].get(entry["version"]) == digest, "unreviewed animal eligibility for this creature revision")
    require(review[0] != "review", "ambiguous animal eligibility: refused until reviewed")
    require(review[0] == "ordinary" if ordinary else review[0] in ("ordinary", "animal"),
            what + " needs " + ("an ordinary animal" if ordinary else "an animal") + " target")
    require(terms(db, actor)["living"], what + " needs a living animal target")
