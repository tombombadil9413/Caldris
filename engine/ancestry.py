"""M8C ancestry runtime: authored ancestry selection, persistence, projection and check scopes.

Adapted from Codex's isolated adapter (authoring/ancestry_program.py at 3a47dca): the same source pins, lineage
options and check purposes. This module adds what the native runtime needs:
  * trait-level executability: a package is selectable only if every authored trait is executable (like perks,
    whole packages only); the blocked trait is named in the refusal;
  * R-M8-11 mixed heritage: two or more distinct established heritages and exactly one full package from them;
  * a normalized persisted selection, revalidated on every save path;
  * creator options, player projection and the scopes consumed by characters.trait_checks.
The authored check scopes never compute a final check total: the shared resolver does, from a DM-scoped claim.
The player's ruling of 2026-12-24 adds always-on bonuses modelled on D&D (BONUSES below): an attribute, a skill and a
signature ability for each heritage. They replace the authored limits that ruled such bonuses out. The pinned sources
stay unaltered. An attribute bonus is effective, not natural: it counts in every roll and pool, never as a purchased
point, a natural perk minimum or a spell's natural INT gate.
"""
from dataclasses import dataclass
from hashlib import sha256
import json

from .resolution import ATTRIBUTES, CURRENTS, boolean, fields, identifier, integer, label, require

PINS = {
    "ancestry.beastkin": "de4949b2ff7724c6d76c7ff922a49a1a8253a96b7982661fbd9ef0877195e1e8",
    "ancestry.draconic": "92af6328d37efd3df11273a053c79e4161393c4a44fcd60a4379c0fb52c4533a",
    "ancestry.dwarf": "2fc33e82821c2f7ae118b21252a46b7b806ff04ff7598e21064e802a3942bba3",
    "ancestry.elf": "8f65e4b9a5b40dbd886b1c08b3a345c22b1ee1fb30ee98ee95aca550594120a4",
    "ancestry.fae_blooded": "07b408bb22f3aa5e76f2055a592fac869344eb1f99479bf4d33335b8e64264fc",
    "ancestry.halfling": "abf2397731e647230ad122af59f9a7bb53db3fd12c5d37072bc8825e4c94ddb6",
    "ancestry.human": "6b4e8ad0bfb6bb86adf1882b52805cd4c75ac9cdef7e2e89c8c81c1215d87401",
    "ancestry.mixed_heritage": "e3f47d1a28f19fe7d1e4530520772313292a9260cbb45eaae921cf10dc3beec1",
    "ancestry.orc": "8bb9d723f6525662b439fc7ff081295c82b35ef572b510844732dab42b77b57e",
    "ancestry.riverborn": "f1d266ced22e88a521bd432444879e8a20157aba43ebb4501a61a8ea682d0bdb",
}
MIXED = "ancestry.mixed_heritage"
HERITAGES = tuple(key for key in PINS if key != MIXED)
OPTIONS = {
    "ancestry.beastkin": {"sense": ("scent", "hearing"), "locomotion": ("climbing", "surefooted")},
    "ancestry.draconic": {"thermal": ("warm", "cold")},
    "ancestry.elf": {"attribute": ("AGI", "INT")},
    "ancestry.human": {"attribute": ATTRIBUTES},      # and one ordinary non-current skill
}
SKILL_BONUS = 2
# Always-on bonuses: attribute (None: the "attribute" choice), skill (None: the human's chosen skill), and native keys.
BONUSES = {
    "ancestry.beastkin": dict(attribute="AGI", skill="Survival", claws=6),
    "ancestry.draconic": dict(attribute="STR", breath=True),
    "ancestry.dwarf": dict(attribute="VIT", skill="Smithing", hp_per_level=1, resist="poison"),
    "ancestry.elf": dict(attribute=None, skill="Investigation", movement_m=2, magic_resistance=1),
    "ancestry.fae_blooded": dict(attribute="CHA", skill="Persuasion", magic_resistance=2),
    "ancestry.halfling": dict(attribute="AGI", skill="Stealth", lucky=True),
    "ancestry.human": dict(attribute=None, skill=None, perk_points=1),
    "ancestry.orc": dict(attribute="STR", skill="Intimidation", relentless=True, savage_dice=1),
    "ancestry.riverborn": dict(attribute="SPI", skill="Athletics", resist="cold"),
}
SIGNATURES = {
    "ancestry.beastkin": ("Claws: unarmed strikes deal 1d6 slashing instead of 1d4 bludgeoning.",),
    "ancestry.draconic": ("Draconic resistance: half damage from fire (warm lineage) or cold (cold lineage).",
                          "Breath weapon: once per eight-hour rest, an action that deals 2d6 fire or cold (by lineage) to creatures "
                          "within 5 m in front of you; 3d6 from level 6, 4d6 from 11, 5d6 from 16. An AGI check against 12 + your "
                          "VIT halves it."),
    "ancestry.dwarf": ("Dwarven toughness: +1 maximum HP for each level.", "Dwarven resilience: half damage from poison."),
    "ancestry.elf": ("Fleet of foot: +2 m movement each round.", "Fey ancestry: +1 magical resistance."),
    "ancestry.fae_blooded": ("Fey ward: +2 magical resistance.",),
    "ancestry.halfling": ("Lucky: a natural 1 on your d20 attacks, checks and resistances is rerolled once, automatically.",),
    "ancestry.human": ("Versatile: one additional perk point.",),
    "ancestry.orc": ("Relentless endurance: once per eight-hour rest, a blow that would drop you to 0 HP leaves you at 1 HP.",
                     "Savage attacks: one additional weapon die on a critical melee hit made with STR."),
    "ancestry.riverborn": ("Deepwater blood: half damage from cold.",),
}
# What remains of each authored limit once the ruling's bonuses apply.
LIMITS = {
    "ancestry.beastkin": "No automatic flight, supernatural senses or hybrid lineage stacking.",
    "ancestry.draconic": "No armor DR or automatic magical affinity.",
    "ancestry.dwarf": "No inherent armor DR or underground knowledge not learned.",
    "ancestry.halfling": "Actual dimensions and carried equipment still govern access.",
    "ancestry.human": "No affinity or extra attribute allocation points.",
    "ancestry.orc": "No rage requirement, alignment or presumed occupation.",
    "ancestry.riverborn": "No underwater respiration or pressure immunity.",
}
USES = {"ancestry.orc": "relentless", "ancestry.draconic": "breath"}     # one use per completed eight-hour rest
# Authored traits that need a native consumer (review/m8/ancestry/FACETS.md). A package holding any of them is
# selectable only while characters.ANCESTRY_NATIVE_TRAITS advertises that consumer; nothing is simulated in its place.
BLOCKED = {
    "ancestry.draconic": {"scaled-extremities": "typed incidental noncombat abrasion HP path"},
    "ancestry.elf": {"twilight-sight": "ordinary versus total or magical darkness, distance and sight consumer"},
    "ancestry.halfling": {"small-passage": "passage clearance and actor/equipment dimensions"},
    "ancestry.human": {"acclimation": "environment-residency interval and one-use acclimation record"},
    "ancestry.riverborn": {"breath-control": "native voluntary breath baseline and duration consumer"},
}


def blockers(package):
    from . import characters
    live = getattr(characters, "ANCESTRY_NATIVE_TRAITS", frozenset())
    unavailable = BLOCKED.get(package, {})
    return {trait: reason for trait, reason in unavailable.items() if (package, trait) not in live}


@dataclass(frozen=True)
class Check:
    trait: str
    purpose: str
    amount: int = 2
    skill: str | None = None
    choice: tuple[str, str] | None = None
    context: str = "active"


@dataclass(frozen=True)
class Selection:
    ancestry: str
    heritages: tuple[str, ...]
    package: str
    choices: tuple[tuple[str, str], ...]


CHECKS = {
    "ancestry.beastkin": (
        Check("scent-lineage", "scent_based_tracking", choice=("sense", "scent")),
        Check("hearing-lineage", "hearing_based_detection", choice=("sense", "hearing")),
        Check("climbing-lineage", "ordinary_climbing", choice=("locomotion", "climbing")),
        Check("surefooted-lineage", "footing_on_uneven_natural_ground", choice=("locomotion", "surefooted")),
    ),
    "ancestry.draconic": (
        Check("warm-lineage", "resist_ordinary_heat_exposure", choice=("thermal", "warm"), context="resistance"),
        Check("cold-lineage", "resist_ordinary_cold_exposure", choice=("thermal", "cold"), context="resistance"),
    ),
    "ancestry.dwarf": (
        Check("grounded-stance", "resist_forced_displacement_on_solid_ground", context="resistance"),
        Check("mineral-familiarity", "identify_natural_stone_or_ore_by_examination", skill="Lore"),
    ),
    "ancestry.elf": (
        Check("attentive-hearing", "investigate_faint_audible_details", skill="Investigation"),
    ),
    "ancestry.fae_blooded": (
        Check("glamour-awareness", "compare_observable_visual_illusion_contradiction"),
        Check("unfettered-sleep", "resist_external_supernatural_sleep", context="resistance"),
    ),
    "ancestry.halfling": (
        Check("careful-footing", "balance_on_narrow_stable_surface"),
    ),
    "ancestry.human": (
        Check("adaptable-practice", "consequential_unfamiliar_tools_or_local_methods", amount=1),
    ),
    "ancestry.orc": (
        Check("steady-under-strain", "resist_grip_loss_from_ordinary_impact", context="resistance"),
        Check("hardy-constitution", "resist_ordinary_foodborne_illness", context="resistance"),
    ),
    "ancestry.riverborn": (
        Check("water-adaptation", "swim_in_ordinary_current", skill="Swimming"),
    ),
}


def ref(key):
    return {"id": key, "version": 1}


def authored(record):
    """True for an imported authored ancestry (it carries its pinned M6 source); legacy fixture ancestries do not."""
    return "m6_source" in record


def source(db, reference):
    """The original imported source body, refusing unexpected revisions and data."""
    from .characters import record
    fields(reference, ("id", "version"))
    key = reference["id"]
    require(isinstance(key, str) and key in PINS and type(reference["version"]) is int
            and reference["version"] == 1, "unmapped ancestry revision")
    data = record(db, reference, {"ancestry"})
    raw = data.get("m6_source")
    require(isinstance(raw, str) and sha256(raw.encode()).hexdigest() == PINS[key], "unreviewed ancestry source")
    row = json.loads(raw)
    require(row["id"] == key and row["revision"] == 1 and row["visibility"] == "player",
            "unexpected ancestry source identity")
    return row


def executable(db, reference):
    """AW-01: launch readiness for an authored starting ancestry. The pinned source must be the reviewed one (key,
    version, digest and identity, as at creation) and at least one complete selection must be executable: the
    package itself has no unresolved trait, or, for mixed heritage, two or more reviewed heritages are present of
    which one can supply the mechanical package. Nothing is selected or written."""
    source(db, reference)
    if reference["id"] != MIXED:
        blocked = blockers(reference["id"])
        require(not blocked, "starting ancestry not yet executable: " + ", ".join(sorted(blocked)))
        return
    present = []
    for key in HERITAGES:
        try:
            source(db, ref(key))
        except ValueError:
            continue
        present.append(key)
    require(len(present) >= 2 and any(not blockers(key) for key in present),
            "starting ancestry not yet executable: no complete mixed-heritage selection")


def select(db, reference, choices, *, origin_ancestries):
    """Validate a complete selection without spending or writing. Refuses ineligible, incomplete, duplicate,
    unselected or invalid packages and lineage choices (R-M8-11 for mixed heritage)."""
    from .characters import known_skill
    source(db, reference)
    require(reference in origin_ancestries, "ineligible starting ancestry")
    require(isinstance(choices, dict), "ancestry choices required")
    key = reference["id"]
    heritages = ()
    package = key
    if key == MIXED:
        fields(choices, ("heritages", "package", "package_choices"))
        members = choices["heritages"]
        require(isinstance(members, list) and all(isinstance(k, str) and k in HERITAGES for k in members),
                "select established ancestral heritages")
        require(len(members) >= 2 and len(members) == len(set(members)), "select two or more distinct heritages")
        package = choices["package"]
        require(package in members, "select one full mechanical package from the chosen heritages")
        for member in members:
            source(db, ref(member))
        heritages = tuple(members)
        choices = choices["package_choices"]
        require(isinstance(choices, dict), "package choices required")
    if package == "ancestry.human":
        fields(choices, ("attribute", "skill"))
        require(choices["attribute"] in OPTIONS[package]["attribute"], "choose one attribute")
        skill = label(choices["skill"])
        require(skill not in CURRENTS and not skill.startswith("current:"), "choose an ordinary non-current skill")
        known_skill(db, skill, "Unkindled")
    else:
        options = OPTIONS.get(package, {})
        fields(choices, tuple(options))
        require(all(choices[k] in values for k, values in options.items()), "invalid ancestry lineage")
    return Selection(key, heritages, package, tuple(sorted(choices.items())))


def confirm(db, reference, choices, *, origin_ancestries):
    """A selection the creator may confirm: valid and executable as a whole. Returns the persisted form."""
    fields(reference, ("id", "version"))
    require(isinstance(reference["id"], str), "unmapped ancestry revision")
    require(reference in origin_ancestries, "ineligible starting ancestry")
    def refuse(package):
        blocked = blockers(package)
        require(not blocked, "ancestry trait not yet executable: " + ", ".join(sorted(blocked or ())))
    if blockers(reference["id"]):
        source(db, reference)
        refuse(reference["id"])  # named before any choice is asked for
    selection = select(db, reference, choices, origin_ancestries=origin_ancestries)
    refuse(selection.package)
    return saved(selection)


def held(actor):
    """The always-on bonuses of a confirmed selection, with its choices resolved; empty for anyone else. The selection
    itself is revalidated against its pinned sources on every save path (restored)."""
    chosen = actor.get("ancestry_selection")
    if not chosen:
        return {}
    choices = chosen["choices"]
    out = dict(BONUSES[chosen["package"]])
    out["attribute"] = out["attribute"] or choices["attribute"]
    if chosen["package"] == "ancestry.human":
        out["skill"] = choices["skill"]
    if "thermal" in choices:
        out["resist"] = {"warm": "fire", "cold": "cold"}[choices["thermal"]]
    return out


def bonus_text(package, choices=None):
    row, choices = BONUSES[package], choices or {}
    attribute = row["attribute"] or choices.get("attribute") or "your choice of " + ", ".join(OPTIONS[package]["attribute"])
    lines = [f"+1 {attribute}."]
    if "skill" in row:
        lines.append(f"+{SKILL_BONUS} to {row['skill'] or choices.get('skill') or 'your chosen skill'} checks.")
    return lines + list(SIGNATURES[package])


def skill_bonus(actor, skill):
    return SKILL_BONUS if held(actor).get("skill") == skill else 0


def lucky(actor):
    return bool(held(actor).get("lucky"))


def use_ready(db, ident, actor):
    """Whether this package's one use per completed eight-hour rest is unspent (the native rest-cycle identity)."""
    from .limited import cycles
    return actor.get("ancestry_used") != cycles(db, ident)


def spend_use(db, ident, actor):
    from .limited import cycles
    actor["ancestry_used"] = cycles(db, ident)


def relentless_endurance(db, ident, actor):
    """Orc: the caller has just reduced a living actor to 0 HP by damage. Leaves 1 HP once per eight-hour rest."""
    if held(actor).get("relentless") and use_ready(db, ident, actor):
        spend_use(db, ident, actor)
        actor["resources"]["hp"] = 1
        return True
    return False


def validate_used(db, ident, actor):
    from .limited import cycles
    require(actor.get("ancestry_selection", {}).get("package") in USES
            and integer(actor["ancestry_used"]) <= cycles(db, ident), "invalid ancestry use record")


def saved(selection):
    return dict(package=selection.package, heritages=list(selection.heritages), choices=dict(selection.choices))


def restored(db, actor):
    """Revalidate a persisted selection against its pinned sources; the stored form must be the normalized one."""
    fields(actor["ancestry_selection"], ("package", "heritages", "choices"))
    stored = actor["ancestry_selection"]
    reference = actor["ancestry"]
    if reference["id"] == MIXED:
        choices = dict(heritages=stored["heritages"], package=stored["package"], package_choices=stored["choices"])
    else:
        choices = stored["choices"]
    from .characters import record
    origin = record(db, actor["origin"], {"origin"})
    out = confirm(db, reference, choices, origin_ancestries=origin["ancestries"])
    require(out == stored, "ancestry selection mismatch")
    return Selection(reference["id"], tuple(out["heritages"]), out["package"], tuple(sorted(out["choices"].items())))


def options(db, origin_ancestries):
    """Creator projection: for each allowed ancestry, whether it is selectable, what must be chosen, and why not."""
    from .characters import record
    out = []
    for reference in origin_ancestries:
        data = record(db, reference, {"ancestry"})
        if not authored(data):
            out.append(dict(entry=reference, kind="legacy synthetic", choices={}, selectable=True))
            continue
        key = reference["id"]
        row = dict(entry=reference, kind="authored", name=source(db, reference)["name"])
        if key == MIXED:
            row.update(choices=dict(heritages="two or more distinct of " + ", ".join(HERITAGES),
                                    package="one of the chosen heritages", package_choices="that package's choices"),
                       selectable_packages=sorted(k for k in HERITAGES if not blockers(k)), selectable=True)
        else:
            row.update(choices={k: list(v) for k, v in OPTIONS.get(key, {}).items()}
                       | (dict(skill="one ordinary non-current skill") if key == "ancestry.human" else {}),
                       bonuses=bonus_text(key), selectable=not blockers(key))
            if pending := blockers(key):
                row["not_executable"] = pending
        out.append(row)
    return out


def player_view(db, selection):
    """Authored public descriptions and confirmed choices only."""
    ancestry = source(db, ref(selection.ancestry))
    package = source(db, ref(selection.package)) if selection.package != selection.ancestry else ancestry
    limits = [LIMITS.get(r["id"], r["limitations"]) for r in (ancestry, package)]
    return dict(name=ancestry["name"], appearance=ancestry["appearance"],
                heritages=[source(db, ref(key))["name"] for key in selection.heritages],
                package=package["name"], typical_lifespan=package["typical_lifespan"],
                choices=dict(selection.choices),
                bonuses=bonus_text(selection.package, dict(selection.choices)), traits=package["traits"],
                limitations=list(dict.fromkeys(limits)))


def player_text(view):
    lines = [view["name"], view["appearance"]]
    if view["heritages"]:
        lines.append("Heritages — " + ", ".join(view["heritages"]))
        lines.append("Mechanical package — " + view["package"])
    lines.append("Typical lifespan — " + view["typical_lifespan"])
    lines.extend(f"{key.capitalize()} — {value}" for key, value in view["choices"].items())
    lines.extend(f"{use.capitalize()} — {state} (once per eight-hour rest)" for use, state in view.get("once_per_rest", {}).items())
    return "\n".join(lines + view["bonuses"] + view["traits"] + view["limitations"])


def scopes(selection):
    """Check scopes of the one selected package and its lineage choices. "any" skill scopes are circumstance
    purposes: they are claimable only in DM-adjudicated checks (kernel.transact refuses player trait claims)."""
    choices = dict(selection.choices)
    result = {}
    for effect in CHECKS[selection.package]:
        if effect.choice and choices.get(effect.choice[0]) != effect.choice[1]:
            continue
        skill = choices["skill"] if effect.trait == "adaptable-practice" else effect.skill
        result[effect.purpose] = dict(
            purpose=effect.purpose, skills=(skill if skill is not None else "any",),
            contexts=(effect.context,), attributes=None, grant="bonus", amount=effect.amount,
            against=None, excludes=(), group=None,
        )
    return result

def opposition(db, actor, claim, skill, attribute, *, cause):
    """Stream B adapter for a trusted pre-roll opposition cause supplied by a shared consumer."""
    from .characters import trait_checks

    allowed = {
        "solid_ground_displacement": ("grounded_stance", "resist_forced_displacement_on_solid_ground"),
        "ordinary_impact_grip_loss": ("steady_under_strain", "resist_grip_loss_from_ordinary_impact"),
    }
    require(cause in allowed, "ancestry scope does not cover this opposition")
    trait, purpose = allowed[cause]
    if isinstance(claim, str):
        require(claim == trait, "ancestry scope does not cover this opposition")
        claim = {"source": actor.get("ancestry"), "purpose": purpose}
    fields(claim, ("source", "purpose"))
    require(claim["purpose"] == purpose,
            "ancestry scope does not cover this opposition")
    require(claim["source"] == actor.get("ancestry") and "ancestry_selection" in actor, "ancestry scope not held")
    return trait_checks(db, actor, [claim], skill, attribute, "resistance")

def native_trait_owner(db, actor, package):
    """Resolve one confirmed package and its source, with no benefit for unchosen mixed heritage."""
    if "ancestry_selection" not in actor:
        return False
    return restored(db, actor).package == package


def incidental_abrasion(db, actor, loss, *, cause):
    """Adapter for a native incidental, noncombat wound. Never use on a combat component."""
    loss = integer(loss)
    if (cause in ("incidental_noncombat_abrasion", "noncombat_rough_surface")
            and not db.execute("SELECT active FROM encounter_guard").fetchone()[0]):
        if native_trait_owner(db, actor, "ancestry.draconic"):
            return max(0, loss - 1)
    return loss


def twilight_illumination(db, actor, lighting, distance_m):
    """The caller establishes effective light and actual sight distance before asking for adaptation."""
    integer(distance_m)
    if lighting == "ordinary_dim" and distance_m <= 30 and native_trait_owner(db, actor, "ancestry.elf"):
        return "ordinary_daylight"
    return lighting


def voluntary_breath_seconds(db, actor, seconds, *, cause):
    """The caller owns the physiological baseline and the timer; this trait doubles that baseline only."""
    seconds = integer(seconds)
    if cause == "ordinary_voluntary_breath_holding" and native_trait_owner(db, actor, "ancestry.riverborn"):
        return integer(seconds * 2)
    return seconds


# ---- Native consumers of the five traits above -------------------------------------------------------------------
DM_ACTIONS = {"incidental_harm", "hold_breath", "breath_weapon"}
LIGHT = ("ordinary_dim", "ordinary_darkness", "total_darkness", "magical_darkness")


def residence_days(db):
    """"At least a week" in the installed world's own calendar; seven days where none names its weekdays."""
    for (body,) in db.execute("SELECT body FROM canon WHERE kind='calendar' ORDER BY id"):
        week = json.loads(body).get("weekdays")
        if week:
            return len(week)
    return 7


def surroundings(db, ident, actor, terms, sighted):
    """The DM's typed circumstances of one check, as a signed modifier. The DM states each penalty; the engine decides
    only whether this character's ancestry removes it, or grants the authored acclimation bonus.
      passage: a tight space the body and carried gear physically fit, with its squeezing penalty (Small passage).
      lighting: the effective light on a sight-reliant check, with its penalty (Twilight sight).
      acclimation: one ordinary environmental check after a week's residence, once for each environment (Acclimation)."""
    fields(terms, (), ("passage", "lighting", "acclimation"))
    require(terms, "declare a surrounding")
    change = 0
    if "passage" in terms:
        p = terms["passage"]
        fields(p, ("squeezing", "fits"))
        require(p["fits"] is True, "the body and carried gear must physically fit")
        penalty = integer(p["squeezing"], 1, 20)
        change -= 0 if native_trait_owner(db, actor, "ancestry.halfling") else penalty
    if "lighting" in terms:
        p = terms["lighting"]
        fields(p, ("light", "distance_m", "penalty"))
        require(sighted, "lighting affects a sight-reliant check")
        require(p["light"] in LIGHT, "unknown lighting")
        penalty = integer(p["penalty"], 1, 20)
        from .creatures import sees_dark
        from .professions import sees_by_item
        change -= 0 if (twilight_illumination(db, actor, p["light"], p["distance_m"]) == "ordinary_daylight"
                        or sees_by_item(db, ident, p["light"], p["distance_m"])
                        or sees_dark(actor, p["light"], p["distance_m"])) else penalty
    if "acclimation" in terms:
        p = terms["acclimation"]
        fields(p, ("environment", "resided_days", "basis"))
        label(p["basis"])
        environment = identifier(p["environment"])
        require(native_trait_owner(db, actor, "ancestry.human"), "acclimation not held")
        require(integer(p["resided_days"]) >= residence_days(db), "acclimation needs a week of residence")
        used = actor.get("acclimated", [])
        require(environment not in used, "acclimation already used for this environment")
        actor["acclimated"] = sorted([*used, environment])
        from .encounter import save
        save(db, ident, actor)
        change += 2
    return change


def validate_acclimated(db, actor):
    used = actor["acclimated"]
    require(isinstance(used, list) and used and used == sorted(set(map(identifier, used)))
            and native_trait_owner(db, actor, "ancestry.human"), "invalid acclimation record")


def dispatch(db, a, rolls):
    from . import characters as c, encounter as e
    who = identifier(a["actor"])
    actor = c.load(db, who)
    fighting = bool(db.execute("SELECT active FROM encounter_guard").fetchone()[0])
    if a["op"] == "breath_weapon":
        # Draconic: the DM declares who stands in the breath, as for a thrown area dose; the engine owns every number.
        fields(a, ("op", "actor", "area", "public"))
        e.living(actor, True)
        mine = held(actor)
        require(mine.get("breath"), "breath weapon not held")
        require(use_ready(db, who, actor), "breath weapon already used since the last eight-hour rest")
        require(isinstance(a["area"], dict) and all(isinstance(t, dict) and t.get("target") != who for t in a["area"].get("exposed", [])),
                "the breath cannot include its source")
        view = c.derived(db, actor)
        terms = dict(channel=mine["resist"], count=2 + sum(view["level"] >= n for n in (6, 11, 16)), stat="AGI",
                     dc=12 + view["effective"]["VIT"], radius=5, distance=5)
        spend_use(db, who, actor)
        from .professions import area_dose
        out = area_dose(db, actor, who, a["area"], terms, 100, rolls, what="breath weapon")
        e.save(db, who, actor)
        from .adjudication import projection
        out["rolls"] = projection(rolls.records, {})
    elif a["op"] == "incidental_harm":
        # A scrape or rough surface outside combat. Anything large enough to threaten an injury or 0 HP is not incidental.
        fields(a, ("op", "actor", "cause", "loss", "reason", "public"))
        label(a["reason"])
        e.living(actor, True)
        require(not fighting, "incidental harm belongs outside combat")
        require(a["cause"] in ("incidental_noncombat_abrasion", "noncombat_rough_surface"), "unknown incidental cause")
        declared = integer(a["loss"], 1)
        require(2 * declared < c.derived(db, actor)["maxima"]["hp"] and declared < actor["resources"]["hp"],
                "too severe for incidental harm")
        loss = incidental_abrasion(db, actor, declared, cause=a["cause"])
        dealt = e.damage(db, who, actor, [dict(type="abrasion", raw=loss, armor=False, traits=[])], "abrasion",
                         dict(dr=0, penetration=0, susceptibility="ordinary", wound="acute", lethal=False, injury_dc=1,
                              binary="threshold"), rolls) if loss else 0
        e.save(db, who, actor)
        out = dict(damage=dealt, reduced=declared - loss, resources=actor["resources"])
        if rolls.records:
            from .adjudication import projection
            out["rolls"] = projection(rolls.records, {})
    else:
        # The DM supplies the ordinary limit for this person and situation; the engine owns the doubling and the clock.
        fields(a, ("op", "actor", "baseline_seconds", "seconds", "basis", "public"))
        label(a["basis"])
        e.living(actor, True)
        limit = voluntary_breath_seconds(db, actor, integer(a["baseline_seconds"], 1), cause="ordinary_voluntary_breath_holding") \
            + e.protection(db, who, "state:breath")   # lung tonic: five minutes, never doubled
        seconds = integer(a["seconds"], 1)
        require(seconds <= limit, f"beyond the voluntary limit of {limit} seconds")
        out = dict(limit_seconds=limit)
        if fighting:   # rounds own the clock: the DM compares elapsed rounds with this limit
            out["held_seconds"] = 0
        else:
            interval, kept = e.timed_activity(db, who, actor, seconds, True)
            e.save(db, who, actor)
            out.update(interval, held_seconds=kept)
    return out if boolean(a["public"]) else {"concealed": True}
