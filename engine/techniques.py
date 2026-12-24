"""M8 section 5: perk techniques. Prepared and once-only claims, orders to allies, defensive techniques, extended work.

Every number comes from a held perk's reviewed effect facet (catalogue_map.PERK_EFFECTS). A caller declares only that a
technique is used and the circumstances the engine cannot know; ownership, cost, the use limit and the reaction are
checked here before any die. Three stores are used, none of them new tables:
  perk_marks    on the actor: a prepared or once-only subject {perk: {subject: {since, until, used}}}
  undertakings  on the actor: a timed task the DM sized {task: {kind, base, required, credit}}
  effect rows   'aid:*' (an order or a momentary edge, ended by its use, a turn or its expiry) and 'limb:*' (a held limb)"""
import uuid
from . import characters as c, kernel as k
from .resolution import ATTRIBUTES, CURRENTS, boolean, check, fields, integer, label, require

ACTIONS = {"command_allies", "vanish", "choose_relic"}
DM_ACTIONS = {"prepare_perk", "undertake", "rally"}
DAY = 86400
MARKS = 64
TASKS = 32
LIMBS = ("left arm", "right arm", "left leg", "right leg")
PHYSICAL_CHECKS = ("STR", "AGI", "VIT")
# The kinds of extended work and the perk facet that quickens each.
WORK = {"labor": "labor_pct", "records": "records_pct", "rumors": "rumors_pct", "planning": "planning_pct",
        "reform": "reform_pct", "camp": "camp_pct", "procedure": None, "other": None}
EXTRA_WORK = {"severe failure": 50, "failure": 25, "near success": 10}   # the learning schedule (master VII.6)
MAGICAL_SKILLS = frozenset(CURRENTS) | {"Spellcraft", "Enchanting", "Spiritual Attunement"}


def ref_of(db, actor, key):
    """The held perk that carries this effect facet."""
    from .limited import held
    found = held(db, actor, key)
    require(found, "technique not held")
    return found[0]


def now(db):
    return k.state(db)["seconds"]


# --- prepared and once-only claims ----------------------------------------------------------------------------

def mark(db, actor, perk, subject, until):
    marks = actor.setdefault("perk_marks", {}).setdefault(perk, {})
    clock = now(db)
    for name in [n for n, m in marks.items() if m["until"] is not None and m["until"] <= clock and n != subject]:
        del marks[name]
    if subject not in marks and len(marks) >= MARKS:
        del marks[min(marks, key=lambda n: (marks[n]["since"], n))]
    marks[subject] = dict(since=clock, until=until, used=marks.get(subject, {}).get("used", []))
    return marks[subject]


def claim_ready(db, actor, claim, scope):
    """A claim on a prepared or once-only scope names its subject; an ordinary scope names none."""
    if not (scope.get("prepared") or scope.get("once")):
        require("subject" not in claim and "person" not in claim, "this scope has no subject")
        return
    subject = label(claim.get("subject"))
    require(("person" in claim) == bool(scope.get("person")), "name the audience member" if scope.get("person") else "no person applies")
    found = actor.get("perk_marks", {}).get(claim["source"]["id"], {}).get(subject)
    if scope.get("prepared"):
        require(found and (found["until"] is None or found["until"] > now(db)), "this has not been prepared")
    if scope.get("once") and found:
        require((label(claim["person"]) if scope.get("person") else "") not in found["used"], "already used for this subject")


def spend_claims(db, ident, actor, applied):
    """After the claims are accepted: a once-only claim is used up."""
    from .catalogue_map import PERKS
    from .encounter import save
    changed = False
    for claim in applied:
        if "subject" not in claim:
            continue
        perk = claim["source"]["id"]
        if not PERKS[perk]["checks"][claim["purpose"]].get("once"):
            continue
        found = actor.get("perk_marks", {}).get(perk, {}).get(claim["subject"])
        if not found:
            found = mark(db, actor, perk, claim["subject"], None)
        found["used"] = sorted({*found["used"], claim.get("person", "")})
        changed = True
    if changed:
        save(db, ident, actor)


def prepare(db, a):
    """The authored preparation, spent in real uninterrupted time, for one subject the DM names."""
    from . import encounter as e
    fields(a, ("op", "actor", "perk", "subject", "reason", "public"), ("beneficiary", "lasts_seconds"))
    ident, subject = a["actor"], label(a["subject"])
    label(a["reason"], 2000)
    actor = c.load(db, ident)
    e.living(actor, True)
    from .catalogue_map import perk_program
    require(a["perk"] in actor.get("perks", []), "perk not held")
    prog = perk_program(a["perk"], c.record(db, a["perk"], {"perk"}))
    scope = next((s for s in (prog or {}).get("checks", {}).values() if (s.get("prepared") or {}).get("seconds")), None)
    require(scope, "this perk needs no preparation")
    spec, key = scope["prepared"], a["perk"]["id"]
    require("" not in actor.get("perk_marks", {}).get(key, {}).get(subject, {}).get("used", []), "already used for this subject")
    convener = "ritual_coordination" in prog["effects"]
    require(("beneficiary" in a) == convener and ("lasts_seconds" in a) == convener, "a ritual names its beneficiary and remaining time")
    if convener:
        fields(a["beneficiary"], ("target", "willing"))
        friend = a["beneficiary"]["target"]
        require(friend != ident and a["beneficiary"]["willing"] is True, "another willing participant")
        together(db, ident, [friend])
        integer(a["lasts_seconds"], 1, 30 * DAY)
    out, elapsed = e.timed_activity(db, ident, actor, spec["seconds"], True)
    done = elapsed == spec["seconds"] and not out.get("stop")
    if done:
        mark(db, actor, key, subject, None if spec["lasts"] is None else out["seconds"] + spec["lasts"])
    e.save(db, ident, actor)
    if done and convener:
        out["aid"] = aid(db, ident, friend, a["perk"], "aid:ritual", prog["effects"]["ritual_coordination"], a["lasts_seconds"])
    return {**out, "prepared": done, "subject": subject}


def together(db, ident, others):
    from .atlas import colocated
    require(colocated(db, [ident, *others]), "they are not present")


# --- aids: orders and momentary edges -------------------------------------------------------------------------

def aid(db, source, target, ref, channel, power, seconds=12):
    """One of a kind per creature: a new one replaces the old. Ended by use, a turn boundary or this expiry."""
    from .encounter import stop_effect
    for (old,) in db.execute("select id from effect where target=? and channel=?", (target, channel)).fetchall():
        stop_effect(db, old)
    key = uuid.uuid4().hex
    db.execute("insert into scheduled(id,due,prompt,decision,visible) values(?,?,?,0,0)", (key, now(db) + seconds, "Private effect expires"))
    db.execute("insert into effect values(?,?,?,?,?,?,?,?,?)", (key, source, target, ref["id"], ref["version"], channel, power, 0, key))
    return key


def use_aid(db, target, channel):
    from .encounter import stop_effect
    row = db.execute("select id,power from effect where target=? and channel=?", (target, channel)).fetchone()
    if not row:
        return 0
    stop_effect(db, row["id"])
    return row["power"]


def attack_aid(db, ident, target, weapon, melee):
    """The strongest order that covers this attack. Warlord and Commanding Voice never add on one attack; both end."""
    found = [use_aid(db, ident, "aid:command:attack")] if weapon else []
    if melee:
        found.append(use_aid(db, ident, "aid:warlord:" + target))
    return max(found, default=0)


def end_turn(db, ident):
    """'Before the end of their next turn', and one turn's own footing."""
    from .encounter import stop_effect
    for (key,) in db.execute("select id from effect where target=? and (channel like 'aid:command:%' or channel like 'aid:warlord:%' "
                             "or channel='aid:footing')", (ident,)).fetchall():
        stop_effect(db, key)


def listeners(db, ident, allies, maximum, reach, keys):
    require(isinstance(allies, list) and 1 <= len(allies) <= maximum, "too many allies for this technique")
    ids = [x.get("target") if isinstance(x, dict) else None for x in allies]
    require(len(set(ids)) == len(ids) and ident not in ids, "name distinct allies")
    for x in allies:
        fields(x, ("target", "distance_m", "willing", *keys[0]), keys[1])
        require(x["willing"] is True and all(x[key] is True for key in keys[0] if key in ("understands", "sees")), "a willing ally who can follow you")
        integer(x["distance_m"], 0, reach)
    from .encounter import living
    for who in ids:
        living(c.load(db, who), True)
    together(db, ident, ids)
    return ids


def pay_sp(actor, cost):
    require(actor["resources"]["sp"] >= cost, "insufficient stamina")
    actor["resources"]["sp"] -= cost
    actor["rest_until"] = None


def command(db, a):
    """Commanding Voice: an action and 2 SP. Born Leader reaches three allies at 20 m."""
    from . import encounter as e
    fields(a, ("op", "actor", "allies", "task", "public"))
    ident = a["actor"]
    actor = c.load(db, ident)
    e.living(actor, True)
    label(a["task"], 2000)
    ref = ref_of(db, actor, "command_bonus")
    wide = c.perk_effect(db, actor, "command_allies")
    ids = listeners(db, ident, a["allies"], wide or 1, 20 if wide else 10, (("understands", "toward"), ()))
    require(all(x["toward"] in ("attack", "check") for x in a["allies"]), "the ally chooses an attack or a physical check")
    e.consume_turn(db, ident)
    pay_sp(actor, 2)
    e.save(db, ident, actor)
    from .encounter import stop_effect
    given = {}
    for x in a["allies"]:
        for (old,) in db.execute("select id from effect where target=? and channel like 'aid:command:%'", (x["target"],)).fetchall():
            stop_effect(db, old)
        given[x["target"]] = aid(db, ident, x["target"], ref, "aid:command:" + x["toward"], c.perk_effect(db, actor, "command_bonus"))
    return {"commanded": ids, "aids": given, "bonus": c.perk_effect(db, actor, "command_bonus")}


def warlord_terms(db, ident, actor, spec, extra_cost):
    """Warlord, declared with the shove and paid only when it succeeds. Vanguard Captain names two allies."""
    from . import limited
    fields(spec, ("allies",))
    use = limited.require_available(db, ident, actor, "warlord_bonus", "Warlord")
    listeners(db, ident, spec["allies"], c.perk_effect(db, actor, "warlord_allies") or 1, 10, (("sees",), ()))
    require(actor["resources"]["sp"] >= extra_cost + 1, "insufficient stamina")
    return use


def warlord(db, ident, spec, use, target):
    from . import limited
    from .encounter import save
    actor = c.load(db, ident)
    pay_sp(actor, 1)
    save(db, ident, actor)
    for x in spec["allies"]:
        require(x["target"] != target, "an ally is not the target")
        aid(db, ident, x["target"], use[0], "aid:warlord:" + target, use[1])
    return {**limited.spend(db, ident, use), "allies": [x["target"] for x in spec["allies"]], "bonus": use[1]}


def check_aids(db, action):
    """Claimed orders on an ordinary check: Commanding Voice (a physical check) or Ritual Convener (a ritual check)."""
    total = 0
    require(isinstance(action["aids"], list) and len(set(action["aids"])) == len(action["aids"]) <= 2, "invalid aid claims")
    for key in action["aids"]:
        row = db.execute("select * from effect where id=? and target=?", (label(key), action["actor"])).fetchone()
        require(row and row["channel"] in ("aid:command:check", "aid:ritual"), "no such aid on this creature")
        require(row["channel"] == "aid:ritual" or action["attribute"] in PHYSICAL_CHECKS, "the order covers a physical check")
        total += use_aid(db, action["actor"], row["channel"])
    return total


def scene_penalties(db, actor, action):
    """Penalties the DM states and a held perk removes: an ordinary walking pace on Stealth, and pain from injuries."""
    terms, change = action["surroundings"], 0
    if "pace" in terms:
        fields(terms["pace"], ("pace", "penalty"))
        require(action["skill"] == "Stealth" and terms["pace"]["pace"] in ("normal", "running"), "pace affects a Stealth check")
        penalty = integer(terms["pace"]["penalty"], 1, 20)
        change -= 0 if terms["pace"]["pace"] == "normal" and c.perk_effect(db, actor, "normal_pace_stealth") else penalty
    if "injury_pain" in terms:
        change -= injury_pain(db, actor, terms["injury_pain"])
    return change, {x: v for x, v in terms.items() if x not in ("pace", "injury_pain")}


def injury_pain(db, actor, stated):
    require(actor.get("injuries"), "no physical injury to hurt")
    return max(0, integer(stated, 1, 20) - c.perk_effect(db, actor, "injury_pain_reduction"))


# --- checks with a consequence -------------------------------------------------------------------------------

def take_followups(db, action, dm):
    """Separate and validate, before the die, what may follow a check's result."""
    out = {}
    if "performance" in action:
        require(dm and action.get("skill") == "Performance", "a DM-named public performance")
        out["performance"] = label(action.pop("performance"))
    if "sanctified" in action:
        from . import encounter as e, limited
        label(action.pop("sanctified"))
        ident = action["actor"]
        actor = c.load(db, ident)
        require(dm and action.get("context") == "resistance", "resistance to an ongoing supernatural effect")
        out["sanctified"] = limited.require_available(db, ident, actor, "sanctified_sp", "Sanctified Endurance")
        require(actor["resources"]["sp"] >= out["sanctified"][1], "insufficient stamina")
        e.turn_available(db, ident, True)
    return out


def after_check(db, ident, terms, result, follow, rng):
    """Returns (final result, record for the dice log)."""
    record = result
    if "sanctified" in follow and not result["met_dc"]:
        from . import encounter as e, limited
        use = follow["sanctified"]
        e.consume_turn(db, ident, True)
        actor = c.load(db, ident)
        pay_sp(actor, use[1])
        e.save(db, ident, actor)
        limited.spend(db, ident, use)
        second = check(terms, rng)
        record = {"first": result, "reroll": second}
        result = {**second, "rerolled": True}
    if "performance" in follow and result["met_dc"]:
        actor = c.load(db, ident)
        for ref in actor.get("perks", []):
            if ref["id"] == "perk.cha.renowned_performer":
                from .encounter import save
                mark(db, actor, ref["id"], follow["performance"], now(db) + DAY)
                save(db, ident, actor)
    return result, record


def rally(db, a, rolls):
    """Rally: up to three allies at once make a new resistance check against an ongoing fear."""
    from . import encounter as e, limited
    fields(a, ("op", "actor", "allies", "reason", "public"))
    ident = a["actor"]
    label(a["reason"], 2000)
    actor = c.load(db, ident)
    e.living(actor, True)
    use = limited.require_available(db, ident, actor, "rally_sp", "Rally")
    listeners(db, ident, a["allies"], 3, 10, (("understands", "fear", "attribute", "skill", "modifier", "dc"), ("trait_scopes",)))
    held = {}
    for x in a["allies"]:
        integer(x["dc"], 1, 100)
        label(x["fear"])
        row = db.execute("select * from effect where id=?", (x["fear"],)).fetchone()
        if row:   # a recorded fear ends on success; any other text is a fear the DM is tracking
            fear = row["channel"] == "condition:dread" or db.execute(
                "select 1 from condition_instance where id=? and kind='nightmare'", (row["id"],)).fetchone()
            require(row["target"] == x["target"] and fear, "not a fear on this ally")
            held[x["target"]] = row["id"]
    e.consume_turn(db, ident)
    pay_sp(actor, use[1])
    e.save(db, ident, actor)
    out = {}
    for x in a["allies"]:
        terms = c.check_terms(db, dict(op="character_check", actor=x["target"], attribute=x["attribute"], skill=x["skill"], modifier=x["modifier"],
                                       dc=x["dc"], stakes="Rally against fear", public=a["public"], context="resistance", circumstances=a["reason"],
                                       against="fear", **({"trait_scopes": x["trait_scopes"]} if "trait_scopes" in x else {})), True)
        result = check(terms, rolls.rng)
        rolls.records.append({"terms": terms, "result": result})
        if result["met_dc"] and x["target"] in held:
            e.stop_effect(db, held[x["target"]])
        out[x["target"]] = result["met_dc"]
    return {**limited.spend(db, ident, use), "freed": out}


def vanish(db, a, rolls):
    """Vanishing Act: Stealth within movement, on the character's own turn, without the action. Phantom Step follows it."""
    from . import encounter as e, limited
    fields(a, ("op", "actor", "cover", "modifier", "dc", "public"), ("step_m",))
    ident = a["actor"]
    label(a["cover"], 2000)
    actor = c.load(db, ident)
    e.living(actor, True)
    use = limited.require_available(db, ident, actor, "vanish_sp", "Vanishing Act")
    own_turn(db, ident)
    can_move(db, ident)
    reach = c.perk_effect(db, actor, "phantom_step_m")
    step = integer(a.get("step_m", 0), 0, reach)
    pay_sp(actor, use[1])
    e.save(db, ident, actor)
    spent = limited.spend(db, ident, use)
    terms = c.check_terms(db, dict(op="character_check", actor=ident, attribute="AGI", skill="Stealth", modifier=a["modifier"], dc=a["dc"],
                                   stakes="Vanishing Act", public=a["public"]))
    result = check(terms, rolls.rng)
    rolls.records.append({"terms": terms, "result": result})
    return {**spent, "hidden": result["met_dc"], "stepped_m": step if result["met_dc"] else 0}


def own_turn(db, ident):
    battle = db.execute("select turn from battle").fetchone()
    require(battle and db.execute("select 1 from combatant where actor=? and position=?", (ident, battle[0])).fetchone(), "not active combatant")


def can_move(db, ident):
    require(not db.execute("select 1 from condition_instance where target=? and kind='restrained'", (ident,)).fetchone(), "movement restricted")


# --- defensive techniques (called by encounter before the attack's die) -------------------------------------------

def take_reaction(db, ident, actor):
    """A Dodge or Parry: Evasive Reflexes pays with its own reaction first, so the ordinary one stays free."""
    from . import encounter as e, limited
    use = limited.available(db, ident, actor, "extra_defense_reaction")
    if use and db.execute("select 1 from combatant where actor=?", (ident,)).fetchone():
        limited.spend(db, ident, use)
    else:
        e.consume_turn(db, ident, True)


def evasion_terms(db, ident, actor, spec, spent):
    """Perfect Evasion, declared before the die for an attack that is being dodged."""
    if "perfect_evasion" not in spec:
        return None
    from . import limited
    require(spec["perfect_evasion"] is True, "Perfect Evasion is declared as true or omitted")
    use = limited.require_available(db, ident, actor, "perfect_evasion", "Perfect Evasion")
    require(actor["resources"]["sp"] >= spent + 3, "insufficient reaction stamina")
    return use


def evade(db, ident, actor, use, roll):
    """The attack hit despite the Dodge: pay 3 SP, raise the defense by 4 and compare the same total again."""
    from . import limited
    pay_sp(actor, 3)
    limited.spend(db, ident, use)
    hit = roll["total"] >= roll["dc"] + use[1]
    roll.update(dc=roll["dc"] + use[1], hit=hit, double_base_dice=roll["double_base_dice"] and hit)
    return not hit


SPELL_DEFENSE = ("dodge", "dodge_mana", "perfect_evasion", "spellstep_m", "spiritual_ward")


def spell_defense(db, ident, other, spec, resolve):
    """The target's declared Dodge against a physical-defense spell attack, or Spiritual Ward against a magical one."""
    from . import encounter as e, limited
    named = set(SPELL_DEFENSE) & spec.keys()
    if not named:
        return None
    e.living(other, True)
    if "spiritual_ward" in spec:
        require(named == {"spiritual_ward"} and spec["spiritual_ward"] is True and resolve == "magical", "Spiritual Ward answers magical resistance alone")
        ref_of(db, other, "spiritual_ward")
        e.consume_turn(db, ident, True)
        pay_sp(other, 2 - c.perk_effect(db, other, "spiritual_ward_sp_reduction"))
        return {"reaction": "spiritual_ward", "resistance": c.perk_effect(db, other, "spiritual_ward")}
    require(spec.get("dodge") is True and resolve == "physical", "a Dodge answers a spell attack on physical defense")
    out = {"reaction": "dodge", "disadvantage": True}
    mana = boolean(spec.get("dodge_mana", False))
    use = limited.require_available(db, ident, other, "dodge_mana", "Arcane Duelist") if mana else None
    if "spellstep_m" in spec:
        out["step"] = limited.require_available(db, ident, other, "spellstep_m", "Spellstep")
        integer(spec["spellstep_m"], 1, out["step"][1])
        can_move(db, ident)
        out["step_m"] = spec["spellstep_m"]
    out["evasion"] = evasion_terms(db, ident, other, spec, 0 if mana else 2)
    take_reaction(db, ident, other)
    if mana:
        require((c.spendable_mp(other) or 0) >= use[1], "insufficient personal mana")
        other["resources"]["mp"] -= use[1]
        other["rest_until"] = None
        limited.spend(db, ident, use)
    else:
        pay_sp(other, 2)
    return out


def spell_defended(db, ident, other, guard, roll):
    """After the spell attack roll. Returns the public account of the defense."""
    from . import limited
    if guard.get("evasion") and roll["hit"]:
        evade(db, ident, other, guard["evasion"], roll)
    out = {"reaction": guard["reaction"]}
    if guard.get("step") and not roll["hit"]:
        limited.spend(db, ident, guard["step"])
        out["stepped_m"] = guard["step_m"]
    return out


def guard_ally(db, a, attacker, target):
    """Guardian: +2 physical defense for an adjacent ally. Last Bastion: become the target instead."""
    from . import encounter as e
    spec = a["guardian"]
    fields(spec, ("protector", "adjacent", "willing"), ("take_place", "harm"))
    who = spec["protector"]
    require(who not in (attacker, target) and spec["adjacent"] is True and spec["willing"] is True, "a willing adjacent ally")
    body = c.load(db, who)
    e.living(body, True)
    together(db, who, [target])
    can_move(db, who)
    ref_of(db, body, "guardian_defense")
    instead = boolean(spec.get("take_place", False))
    require(("harm" in spec) == instead, "declare the protector's harm terms when they take the attack")
    if instead:
        ref_of(db, body, "last_bastion")
        e.harm_for(db, body, spec["harm"])
    e.consume_turn(db, who, True)
    pay_sp(body, 2)
    e.save(db, who, body)
    return (who, 0) if instead else (None, c.perk_effect(db, body, "guardian_defense"))


# --- grapple techniques -------------------------------------------------------------------------------------------

def clinch_terms(db, ident, actor, spec):
    """Master of the Clinch, declared before the opposed roll and applied when it is won by five."""
    ref_of(db, actor, "clinch")
    require(isinstance(spec, dict) and len(spec) == 1, "hold a limb or move the target")
    if "limb" in spec:
        require(spec["limb"] in LIMBS, "unknown limb")
        return
    fields(spec, ("move_m",))
    from .equipment import movement
    row = db.execute("select moved,movement_limit from combatant where actor=?", (ident,)).fetchone()
    integer(spec["move_m"], 1, min(3, max(0, movement(db, actor, row["movement_limit"]) - row["moved"])))


def clinch(db, ident, target, actor, spec):
    if "limb" in spec:
        ref = ref_of(db, actor, "clinch")
        channel = "limb:" + spec["limb"]
        if not db.execute("select 1 from effect where target=? and caster=? and channel=?", (target, ident, channel)).fetchone():
            db.execute("insert into effect values(?,?,?,?,?,?,?,?,null)", (uuid.uuid4().hex, ident, target, ref["id"], ref["version"], channel, 0, 0))
        return {"held_limb": spec["limb"]}
    db.execute("update combatant set moved=moved+? where actor=?", (spec["move_m"], ident))
    return {"moved_target_m": spec["move_m"]}


def drop_limbs(db):
    """A held limb lasts exactly as long as the grapple that holds it."""
    db.execute("delete from effect where channel like 'limb:%' and not exists (select 1 from condition_instance c where c.cause='grapple' "
               "and c.source=effect.caster and c.target=effect.target)")


def limb_free(db, ident, line):
    from .equipment import where
    held = {r[0][5:] for r in db.execute("select channel from effect where target=? and channel like 'limb:%'", (ident,))}
    hands = {"left": {"left arm"}, "right": {"right arm"}, "both": {"left arm", "right arm"}}.get(where(line), set())
    require(not held & hands, "that arm is held")


# --- extended work ------------------------------------------------------------------------------------------------

def undertake(db, a, rolls):
    """One extended task the DM sizes in seconds of ordinary work: digging, records, rumors, planning, reform, camp,
    a medical procedure, or other. Progress is kept between sittings; a perk raises only its own kind's rate. An
    optional closing check adds work on a failure by the learning schedule: 10, 25 or 50 percent."""
    from . import encounter as e
    from .ancestry import skill_bonus
    fields(a, ("op", "actor", "task", "kind", "seconds", "reason", "public"), ("work_seconds", "check", "strength_limited", "precise", "abandon"))
    ident, task = a["actor"], label(a["task"])
    label(a["reason"], 2000)
    require(a["kind"] in WORK, "unknown kind of work")
    actor = c.load(db, ident)
    e.living(actor, True)
    tasks = actor.setdefault("undertakings", {})
    if boolean(a.get("abandon", False)):
        require(task in tasks, "unknown task")
        del tasks[task]
        e.save(db, ident, actor)
        return {"abandoned": task}
    if task not in tasks:
        require(len(tasks) < TASKS, "too many open tasks")
        base = integer(a.get("work_seconds"), 1, 3650 * DAY)
        tasks[task] = dict(kind=a["kind"], base=base, required=base, credit=0)
    else:
        require("work_seconds" not in a and tasks[task]["kind"] == a["kind"], "this task is already sized")
    if a["kind"] == "labor":
        boolean(a.get("strength_limited"))
    pct = max([100] + (c.perk_effects(db, actor).get(WORK[a["kind"]], []) if WORK[a["kind"]] else []))
    if a["kind"] == "labor" and not a["strength_limited"]:
        pct = 100
    test = a.get("check")
    if test is not None:
        fields(test, ("attribute", "skill", "modifier", "dc"), ("trait_scopes",))
        require(test["attribute"] in ATTRIBUTES, "unknown attribute")
        c.known_skill(db, test["skill"], actor["aptitude"])
        integer(test["modifier"], -100, 100)
        integer(test["dc"], 1, 100)
        require(a["kind"] != "procedure" or test["skill"] == "Medicine", "a procedure is a Medicine check")
        gain, favored, _ = c.trait_checks(db, actor, test.get("trait_scopes", []), test["skill"], test["attribute"], "active")
    needed = -(-(tasks[task]["required"] * 100 - tasks[task]["credit"]) // pct)
    out, elapsed = e.timed_activity(db, ident, actor, min(integer(a["seconds"], 1), needed), True)
    entry = actor["undertakings"][task]
    entry["credit"] = min(entry["required"] * 100, entry["credit"] + elapsed * pct)
    done = entry["credit"] == entry["required"] * 100 and not out.get("stop")
    if done and test is not None:
        result = rolls.check("Complete the work", test["attribute"], c.derived(db, actor)["effective"][test["attribute"]],
                             e.rank(actor, test["skill"]), test["modifier"] + gain + skill_bonus(actor, test["skill"]), test["dc"], adv=favored, who=actor)
        out["degree"] = result["degree"]
        if result["degree"] in EXTRA_WORK:
            done = False
            extra = -(-entry["base"] * EXTRA_WORK[result["degree"]] // 100)
            share = c.perk_effect(db, actor, "precise_near_success_pct")
            if a["kind"] == "procedure" and a.get("precise") is True and result["degree"] == "near success" and share:
                extra = min(extra, -(-extra * share // 6000) * 60)   # Fine Surgery: half, rounded up to whole minutes
            entry["required"] += extra
            out["extra_seconds"] = extra
    out.update(complete=done, worked=entry["credit"] // 100, required=entry["required"], rate_percent=pct)
    if done:
        del actor["undertakings"][task]
    e.save(db, ident, actor)
    return out


def study_units(db, actor, method, skill, units):
    """Well Read and Polymath on deliberate theoretical study of a skill, after the method's own rate."""
    if method != "study":
        return units
    fx = c.perk_effects(db, actor)
    units = units * max([100] + fx.get("skill_study_pct", [])) // 100
    return units if skill in MAGICAL_SKILLS else units * max([100] + fx.get("theory_study_pct", [])) // 100


def choose_relic(db, a):
    """Living Relic: one worn enchantment counts 2 less toward the wearer's load, chosen outside an encounter."""
    from . import encounter as e, equipment as eq
    fields(a, ("op", "actor", "lot", "enchantment", "public"))
    actor = c.load(db, a["actor"])
    e.living(actor, True)
    ref_of(db, actor, "relic_load")
    line = eq.lot(actor, a["lot"])
    require(eq.where(line) in eq.WORN and a["enchantment"] in line.get("enchants", []), "choose an enchantment you are wearing")
    actor["relic"] = dict(lot=a["lot"], enchantment=a["enchantment"]["id"])
    e.save(db, a["actor"], actor)
    return {"relic": actor["relic"], "arcane_load": c.derived(db, actor)["arcane_load"]}


def validate(db, actor):
    from .catalogue_map import PERKS
    for perk, marks in actor.get("perk_marks", {}).items():
        require(perk in PERKS and isinstance(marks, dict) and len(marks) <= MARKS, "invalid perk preparation")
        for subject, m in marks.items():
            label(subject)
            fields(m, ("since", "until", "used"))
            integer(m["since"], 0, now(db))
            if m["until"] is not None:
                integer(m["until"], m["since"])
            require(isinstance(m["used"], list) and all(isinstance(x, str) for x in m["used"]), "invalid perk use")
    require(len(actor.get("undertakings", {})) <= TASKS, "too many open tasks")
    for task, t in actor.get("undertakings", {}).items():
        label(task)
        fields(t, ("kind", "base", "required", "credit"))
        require(t["kind"] in WORK, "unknown kind of work")
        integer(t["credit"], 0, 100 * integer(t["required"], integer(t["base"], 1)))
    if "relic" in actor:
        fields(actor["relic"], ("lot", "enchantment"))
        label(actor["relic"]["lot"]); label(actor["relic"]["enchantment"])


def audit_effect(db, row):
    """A held limb has no expiry: its grapple is its lifetime."""
    require(db.execute("select 1 from condition_instance where cause='grapple' and source=? and target=?", (row["caster"], row["target"])).fetchone()
            and row["channel"][5:] in LIMBS, "orphan held limb")


def dispatch(db, a, aid_, slot, rolls):
    op = a["op"]
    boolean(a.get("public"))
    if op == "command_allies": out = command(db, a)
    elif op == "vanish": out = vanish(db, a, rolls)
    elif op == "choose_relic": out = choose_relic(db, a)
    elif op == "prepare_perk": out = prepare(db, a)
    elif op == "rally": out = rally(db, a, rolls)
    else: out = undertake(db, a, rolls)
    if rolls.records:
        from .adjudication import projection
        db.execute("insert into dice values(?,?,?,?)", (aid_, slot, k.encode(a), k.encode(rolls.records)))
        if a["public"]:
            out["rolls"] = projection(rolls.records, {})
    return out if a["public"] else {"concealed": True}
