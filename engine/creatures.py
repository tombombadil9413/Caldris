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
MAPPED = {"TRAIT", "LIFE", "RANK", "NOTE", "MAGIC", "MODE"}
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
    "C-LIFE": "typed life state at 0 HP for a nonliving body (destroyed, dormant, reconstituting): no source rule",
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
    "fox": ("C-CHECK C-SENSE", {}),
    "wolf": ("C-PACK", {}),
    "bear": ("C-GRAPPLE*2", {}),
    "boar": ("C-CHARGE", {}),
    "stag": ("C-CHECK", {}),
    "lynx": ("RANK MODE", dict(ranks={"Stealth": 3})),
    "eagle": ("MODE*2 C-SENSE", {}),
    "crocodile": ("MODE C-GRAPPLE", {}),
    "snake": ("C-RIDER", {}),
    "shark": ("MODE C-SENSE", {}),
    "horse": ("C-CARRY*2", {}),
    "hound": ("C-CHECK NOTE", {}),
    "raven": ("MODE*2 NOTE", {}),
    "otter": ("MODE NOTE", {}),
    "badger": ("MODE", {}),
    "elk": ("C-CHECK", {}),
    "panther": ("RANK MODE NOTE", dict(ranks={"Stealth": 3})),
    "mule": ("C-CARRY C-CHECK", {}),
    "bison": ("C-CHARGE", {}),
    "giant_rat": ("RANK MODE", dict(ranks={"Stealth": 2})),
    "giant_spider": ("C-RESTRAIN*4", {}),
    "giant_boar": ("C-CHARGE", {}),
    "giant_eagle": ("MODE*2 C-GRAPPLE", {}),
    "giant_crab": ("MODE C-GRAPPLE", {}),
    "giant_centipede": ("C-RIDER", {}),
    "giant_frog": ("C-GRAPPLE*2", {}),
    "giant_lizard": ("MODE C-DM", {}),
    "giant_bat": ("MODE C-SENSE", {}),
    "giant_elk": ("C-REACH C-CHECK", {}),
    "shade_fox": ("C-CONCEAL*3", {}),
    "lantern_moth": ("C-OBJECT*3", {}),
    "ember_hound": ("TRAIT MAGIC*2", T(("fire", "resistant"))),
    "rime_wolf": ("TRAIT C-RIDER", T(("cold", "resistant"))),
    "ironback_boar": ("C-DEFEND", {}),
    "thunderhawk": ("MODE MAGIC", {}),
    "vinecat": ("C-RESTRAIN", {}),
    "prism_gecko": ("C-TELEPORT*2", {}),
    "mist_stag": ("C-CONCEAL*2", {}),
    "sunwing": ("MODE C-HEAL*2", {}),
    "glass_serpent": ("TRAIT TRAIT", T(("bludgeoning", "vulnerable"), type_dr={"slashing": 2})),
    "night_owl": ("C-SENSE C-CHECK", {}),
    "cinder_tortoise": ("TRAIT C-DEFEND", T(("fire", "resistant"))),
    "frost_hare": ("TRAIT C-OBJECT*2", T(("cold", "resistant"))),
    "stone_ram": ("RANK C-CHARGE*2", dict(ranks={"Athletics": 3})),
    "whisper_ray": ("MODE C-SENSE", {}),
    "orchid_mantis": ("C-CHECK", {}),
    "folding_hound": ("C-TELEPORT*2", {}),
    "sable_moth_swarm": ("MODE C-CONCEAL NOTE", {}),
    "mercy_serpent": ("C-HEAL*2", {}),
    "skeleton": ("TRAIT LIFE TRAIT", T(POISON, ("bludgeoning", "vulnerable"), no_bleeding=True, **PD)),
    "armored_skeleton": ("TRAIT LIFE NOTE", T(POISON, no_bleeding=True, **PD)),
    "zombie": ("TRAIT LIFE NOTE", T(POISON, no_bleeding=True, **PD)),
    "ghoul": ("C-RIDER*2", {}),
    "wight": ("TRAIT MAGIC", T(POISON, **PD)),
    "wraith": ("LIFE MODE TRAIT C-MOVE", T(mundane=PHYSICAL)),
    "revenant": ("LIFE TRAIT C-CHECK C-REGEN", T(POISON, **PD)),
    "bone_colossus": ("TRAIT TRAIT NOTE", T(POISON, ("bludgeoning", "vulnerable"), **PD)),
    "drowned_dead": ("MODE LIFE C-GRAPPLE", T(no_bleeding=True, no_breathing=True)),
    "crypt_oracle": ("LIFE MAGIC", {}),
    "clay_servant": ("TRAIT TRAIT", T(POISON, ("bludgeoning", "vulnerable"), no_breathing=True, **PD)),
    "bronze_guard": ("LIFE LIFE C-DEFEND", T(no_bleeding=True)),
    "stone_golem": ("LIFE TRAIT C-CHECK", T(POISON, **PD)),
    "iron_golem": ("LIFE TRAIT TRAIT TRAIT", T(POISON, ("slashing", "resistant"), ("lightning", "vulnerable"), **PD)),
    "wood_sentinel": ("LIFE TRAIT NOTE", T(("fire", "vulnerable"))),
    "clockwork_hound": ("LIFE C-SENSE TRAIT", T(("lightning", "vulnerable"))),
    "crystal_sentinel": ("LIFE TRAIT MAGIC", T(("bludgeoning", "vulnerable"))),
    "paper_familiar": ("LIFE MODE TRAIT NOTE", T(("fire", "vulnerable"), partial={"water damage": "C-DM"})),
    "obsidian_sentinel": ("LIFE TRAIT TRAIT LIFE", T(("fire", "resistant"), ("bludgeoning", "vulnerable"), no_bleeding=True)),
    "weaver_automaton": ("LIFE C-CHECK C-GRAPPLE", {}),
    "shade_elemental": ("MAGIC*3 C-STATE", {}),
    "radiant_elemental": ("LIFE MAGIC C-HEAL", {}),
    "flame_elemental": ("LIFE TRAIT MAGIC C-OBJECT", T(("fire", "immune"), ("cold", "vulnerable"))),
    "frost_elemental": ("LIFE TRAIT C-MOVE MAGIC", T(("cold", "immune"), ("fire", "vulnerable"))),
    "stone_elemental": ("LIFE TRAIT C-MOVE*2", T(POISON, **PD)),
    "storm_elemental": ("LIFE MODE TRAIT MAGIC", T(("lightning", "immune"))),
    "verdant_elemental": ("LIFE TRAIT C-RESTRAIN", T(("fire", "vulnerable"))),
    "arcane_elemental": ("LIFE MAGIC C-TELEPORT*2", {}),
    "cave_troll": ("C-REGEN*2", {}),
    "marsh_hydra": ("C-MULTI*2", {}),
    "basilisk": ("C-RESTRAIN*2", {}),
    "manticore": ("MODE C-ATTACK*2", {}),
    "mire_lurker": ("MODE C-GRAPPLE*2", {}),
    "carrion_crawler": ("C-RIDER*2", {}),
    "mimic": ("C-CONCEAL*2 C-GRAPPLE", {}),
    "burrow_wyrm": ("MODE C-SENSE", {}),
    "thorn_maw": ("LIFE TRAIT C-GRAPPLE C-MOVE", T(("fire", "vulnerable"))),
    "mirror_beast": ("C-CONCEAL*2", {}),
    "salt_horror": ("LIFE TRAIT C-DM", T(POISON, partial={"water erosion": "C-DM"}, **PD)),
    "reef_kraken": ("MODE C-MULTI C-GRAPPLE NOTE", {}),
    "ash_dragon": ("MODE TRAIT C-AREA*2", T(("fire", "immune"), ("cold", "vulnerable"))),
    "white_dragon": ("MODE TRAIT C-AREA", T(("cold", "immune"), ("fire", "vulnerable"))),
    "storm_dragon": ("MODE TRAIT C-AREA*2", T(("lightning", "immune"))),
    "elder_treant": ("LIFE TRAIT C-RESTRAIN", T(("fire", "vulnerable"))),
    "phoenix": ("MODE TRAIT C-HEAL*2", T(("fire", "resistant"))),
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
                           skill="Spiritual Attunement", mp=4, rider="dread", visible=True)},
}
RIDER_SECONDS = 12   # "next attack"/"next action" has no stated window: through the target's next turn in any order


def abilities_of(key, src):
    out = {name: dict(spec) for name, spec in ABILITIES.get(key, {}).items()}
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
        require(spec["current"] in CURRENTS, "invalid ability current")
    return out


EXTRAS = ("traits", "immune_conditions", "type_dr", "mundane", "no_bleeding", "no_breathing", "ranks", "partial")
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
    pins = json.loads((k.ROOT / "catalogues/m6-pins.json").read_text())
    require(pins.get(ref["id"]) == hashlib.sha256(raw.encode()).hexdigest(), "unreviewed creature source")
    return json.loads(raw, parse_float=Decimal)


def program(ref, src):
    """Fail closed unless every clause of the pinned row is covered, in order, by the reviewed program."""
    key = ref["id"].removeprefix("creature.")
    require(ref["id"].startswith("creature.") and key in PROGRAMS, "creature not mapped")
    codes, extra = PROGRAMS[key]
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
    if src["living"] is not True:
        blocked["zero-HP life state of a nonliving body"] = "C-LIFE"
    if key in CONFLICTED:
        blocked["natural attack: " + attack["name"]] = "AUTH-CONFLICT"
    else:
        require(attack["resolution"] == "physical_attack" or key in NATURAL, "unmapped natural attack")
    named = sorted({x for x in CURRENTS if x in src["special_abilities_text"].replace(":", " ").split()}
                   | ({attack["skill"][8:]} if attack["skill"].startswith("current:") else set()))
    hp_override = src["resources"]["hp_override"]
    base = integer(src["movement_m"], 0)
    modes = MODES.get(key, {G: (base, None)})
    require((key in MODES) == any(code == "MODE" for code, _ in parts), "creature movement modes unmapped")
    require(next(iter(modes.values()))[0] == base and all(
        speed == base or "%d m" % speed in src["special_abilities_text"] for speed, _ in modes.values()),
        "creature source changed: movement modes")
    return dict(modes={m: dict(speed=v, media=list(media) if media else None) for m, (v, media) in modes.items()},
ranks=ranks, blocked=blocked, attack=attack, abilities=abilities_of(key, src), living=src["living"] is True,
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
    stats = {key: integer(v, -3, 7) for key, v in src["attributes"].items()}
    kindled = src["resources"]["mp_max"] > 0
    actor = dict(profile={"name": label(name, 200)}, place=place, relationships=[], stats=stats,
                 aptitude="Kindled" if kindled else "Unkindled", affinities=prog["affinities"], perks=[], gear=[],
                 spells=[], xp=0, bonus_points=0, copper=0, carried_g=0, modifiers={}, rest_seconds=0, rest_until=None,
                 skills={s: progress(r) for s, r in prog["ranks"].items() if r},
                 creature=dict(entry=ref, mode=next(iter(prog["modes"])), rewarded=0, resolution=None, harvested={},
                              attempts=[], work={}))
    actor["resources"] = dict(c.derived(db, actor)["maxima"])
    return actor, src


def validate(db, ident, actor):
    """Creature sheets: the pinned source governs stats, ranks, aptitude and maxima; no creation budgets apply."""
    pin = actor["creature"]
    fields(pin, ("entry", "mode", "rewarded", "resolution", "harvested", "attempts", "work"))
    src = source(db, pin["entry"])
    prog = program(pin["entry"], src)
    require(actor["stats"] == src["attributes"], "creature attributes differ from source")
    require(actor["skills"] == {s: progress(r) for s, r in prog["ranks"].items() if r}, "creature ranks differ from source")
    require(actor["aptitude"] == ("Kindled" if src["resources"]["mp_max"] else "Unkindled")
            and actor["affinities"] == prog["affinities"] and not actor["spells"] and not actor["perks"], "creature magic differs from source")
    require(set(actor["profile"]) == {"name"}, "creature profile is its name")
    label(actor["profile"]["name"], 200)
    require(pin["mode"] in prog["modes"], "unavailable movement mode")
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


def natural_attack(db, actor, skill, stat):
    """The authored natural attack, used whenever a creature attacks without a weapon."""
    prog = terms(db, actor)
    attack = prog["attack"]
    require(attack["resolution"] == "physical_attack", "use creature_ability for this creature's attack")
    require(skill == attack["skill"] and stat == attack["attribute"] == attack["damage_attribute"], "use the authored natural attack")
    return {"damage": {"count": integer(attack["dice_count"], 1), "sides": integer(attack["dice_sides"], 2)},
            "properties": [], "damage_type": attack["type"], "reach_m": integer(attack["reach_or_range_m"], 1)}


def protect(db, actor, raw, terms_, flags):
    """Natural DR and authored type traits for a creature target; applied in encounter.damage for every source."""
    prog = terms(db, actor)
    if not prog:
        return raw, terms_
    if terms_["wound"] == "hemorrhage":
        require(not prog["no_bleeding"], "no biological bleeding")
    # R-M8-08 (c): a nonliving body takes HP damage and credible structural injury, never a biological wound.
    require(prog["living"] or terms_["wound"] in NONLIVING_WOUNDS, "no biological injury for a nonliving creature")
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
        terms_ = {**terms_, "dr": max(terms_["dr"], prog["natural_dr"]),
                  "situational_dr": terms_.get("situational_dr", 0) + typed}
    return out, terms_


def movement(db, actor):
    """The round's base allowance: a creature moves at the authored speed of its current mode (R-M8-08 d)."""
    prog = terms(db, actor)
    return prog["modes"][actor["creature"]["mode"]]["speed"] if prog else 10


def declare_mode(db, actor, a, moved, limit):
    """A creature's move declares its mode (and the medium where the row restricts one). Changing mode within a
    round converts the unused share of the allowance at the new speed: no authored transition cost, no new penalty,
    and rounding never grants movement. Returns the converted (moved, limit)."""
    prog = terms(db, actor)
    if not prog:
        require("mode" not in a and "medium" not in a, "characters move on the ground")
        return moved, limit, None
    mode = a.get("mode")
    spec = prog["modes"].get(mode)
    require(spec, "no authored speed for that movement mode")
    require(("medium" in a) == bool(spec["media"]) and (not spec["media"] or a["medium"] in spec["media"]),
            "declare an authored medium for this mode")
    old = prog["modes"][actor["creature"]["mode"]]["speed"]
    change = None
    if mode != actor["creature"]["mode"]:
        change = {"from": actor["creature"]["mode"], "to": mode}
        moved, limit = -(-moved * spec["speed"] // old), limit * spec["speed"] // old
        actor["creature"]["mode"] = mode
    return moved, limit, change


def ability(db, a, rolls):
    """C2: one innate magical ability as an action, paid from the creature's own mana (never vitality)."""
    from . import encounter as e
    fields(a, ("op", "actor", "target", "ability", "distance_m", "reason", "public"),
           ("harm", "target_reaction", "sight_dependent", "visible"))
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
    require(("harm" in a) == damaging, "declare harm terms exactly for a damaging ability")
    if damaging: e.harm_terms(a["harm"])
    require(beast["resources"]["mp"] is not None and beast["resources"]["mp"] >= spec["mp"], "insufficient creature mana")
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
        test = rolls.check("Resist " + a["ability"], spec["attribute"], c.derived(db, other)["effective"][spec["attribute"]],
                           e.rank(other, spec["skill"]), 0, spec["dc"])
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
            key = __import__("uuid").uuid4().hex
            db.execute("insert into scheduled(id,due,prompt,decision,visible) values(?,?,?,0,0)",
                       (key, k.state(db)["seconds"] + RIDER_SECONDS, "Private effect expires"))
            db.execute("insert into effect values(?,?,?,?,?,?,?,?,?)", (key, ident, target, beast["creature"]["entry"]["id"],
                       beast["creature"]["entry"]["version"], "condition:" + spec["rider"], 1, 0, key))
            result["condition"] = spec["rider"]
        e.save(db, target, other)
    return result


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
