"""M8.3 shared primitive: bounded persistent features under player ruling R-M8-03.

A feature is a mechanically relevant object with a stable engine-issued identity, never scenery. Kinds:
  hold    a restraint with authored HP (R-M8-05): a spell restraint (Arcane Snare, Ice Prison, Stone Snare) or a
          creature's web. Its identity is the restraint condition's; it ends with that condition (escape,
          concentration, expiry, dispelling) through the foreign-key cascade, and destroying it ends the condition.
  object  a DM-introduced container, mechanism, door, surface or workpiece at one authored place. HP and DR exist only
          where the DM authors them for that object; there is no generic object HP or destruction table.
  enclosure  what one dose placed at a location (a barrier, ice, smoke, a chalk mark), anchored to its effect row where
          the dose has a duration. Its numbers are the reviewed program's; only a barrier has HP.
  seal    Arcane Seal on one closed container object, anchored to its effect row: it ends with the effect's expiry or
          dispelling, and with the container.
Strikes (strike_feature) are DM-adjudicated before any RNG: the feature, its presence, the hit basis (automatic or a
bounded DC with its stated justification) and the striking spell or weapon. Damage follows D08 mitigation against the
feature's authored DR; no creature defences, SPI resistance, perk or binding riders apply to an object, except the one
perk authored for objects (Siegebreaker, on doors and surfaces)."""
import json
from pathlib import Path
import uuid
from . import characters as c, kernel as k
from .resolution import boolean, fields, integer, label, require

SCHEMA = Path(__file__).with_name("m83-schema.sql")
DM_ACTIONS = {"introduce_object", "remove_object", "strike_feature", "end_item_effect", "cross_ground"}
OBJECTS = ("container", "mechanism", "door", "surface", "workpiece")
PER_PLACE = 64
DC = (5, 30)


def row(db, ident):
    found = db.execute("SELECT * FROM feature WHERE id=?", (label(ident),)).fetchone()
    require(found, "unknown feature")
    return found


def where(db, actor):
    """The presence key of an actor: an authored place, or the journey it is on."""
    from .atlas import presence
    p = presence(db, actor)
    return p["place"] if p["kind"] == "place" else "journey:" + p["route"]


def _insert(db, ident, kind, origin, source, owner, place, label_, hp, dr, terms, *, subject_actor=None,
            subject_feature=None, hold=None, effect=None):
    db.execute("INSERT INTO feature VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
               (ident, kind, origin, source["id"] if source else None, source["version"] if source else None, owner,
                place, subject_actor, subject_feature, label_, hp, hp, dr, k.encode(terms), hold, effect,
                k.state(db)["revision"] + 1))


def create_hold(db, condition, origin, source, owner, subject, hp, dr, kind):
    """A restraint with authored HP, created with the condition that it is (same identity)."""
    _insert(db, condition, "hold", origin, source, owner, where(db, subject), "restraint", integer(hp, 1, 500),
            integer(dr, 0, 50), {"condition": kind}, subject_actor=subject, hold=condition)


def create_seal(db, effect, source, owner, container, bonus):
    target = row(db, container)
    _insert(db, effect, "seal", "spell", source, owner, target["place"], "arcane seal", None, 0,
            {"bonus": bonus, "against": ["force", "lockpicking"]}, subject_feature=container, effect=effect)


def seal_bonus(db, container):
    """The strongest active seal on a container (identical enhancements never stack, R-M8-07(d))."""
    return max((json.loads(r[0])["bonus"] for r in db.execute(
        "SELECT terms FROM feature WHERE kind='seal' AND subject_feature=?", (container,))), default=0)


def opening_dc(db, actor, claim, dc):
    fields(claim, ("feature", "by"))
    require(claim["by"] in ("force", "lockpicking"), "a seal resists opening by force or lockpicking")
    f = row(db, claim["feature"])
    t = json.loads(f["terms"])
    require(f["kind"] == "object" and t["object"] == "container" and t["closed"], "not a closed container")
    require(where(db, actor) == f["place"], "the feature is not here")
    return dc + seal_bonus(db, f["id"])


def cast_on(db, a, rolls):
    """A spell whose authored target is a closed container feature (Arcane Seal): touch, at the caster's place."""
    from . import encounter as e
    fields(a, ("op", "actor", "feature", "spell", "distance_m", "requirements", "vitality", "public"), ("reservoirs",))
    ident = a["actor"]
    caster = c.load(db, ident)
    e.living(caster, True)
    ref = a["spell"]
    entry = c.record(db, ref, {"spell"})
    plan = e.spell_plan(db, a, caster, ref, entry)
    fx = plan["effect"]
    require(plan.get("targets") == "feature" and fx["op"] == "seal" and plan["resolve"] == "automatic", "this spell does not target a feature")
    require(not plan.get("control_dc"), "a modified or overcast seal needs authored terms")
    f = row(db, a["feature"])
    t = json.loads(f["terms"])
    require(f["kind"] == "object" and t["object"] == "container" and t["closed"], "the seal binds one closed container")
    require(where(db, ident) == f["place"], "the feature is not here")
    boolean(a["vitality"])
    reservoirs = a.get("reservoirs", [])
    _, remainder = e.reservoir_draws(db, caster, reservoirs, plan["cost"])
    life = 2 * max(0, remainder - caster["resources"]["mp"])
    require(life < caster["resources"]["hp"] and (not life or a["vitality"]), "insufficient authorized payment")
    e.consume_turn(db, ident)
    payment = e.pay(db, ident, caster, plan["cost"], a["vitality"], reservoirs)
    # A recast by the same caster replaces their seal; other seals keep their own lifetimes (strongest applies).
    for old in db.execute("SELECT id FROM feature WHERE kind='seal' AND subject_feature=? AND owner=?", (f["id"], ident)).fetchall():
        e.stop_effect(db, old[0])
    key = uuid.uuid4().hex
    db.execute("INSERT INTO scheduled(id,due,prompt,decision,visible) VALUES(?,?,?,0,0)",
               (key, k.state(db)["seconds"] + fx["seconds"], "Private effect expires"))
    db.execute("INSERT INTO effect VALUES(?,?,?,?,?,?,?,?,?)", (key, ident, ident, ref["id"], ref["version"], "seal:container", fx["flat"], 0, key))
    from .antimagic import pin_basis
    pin_basis(db, key, entry, plan)   # round two A3
    create_seal(db, key, ref, ident, f["id"], fx["flat"])
    caster["rest_until"] = None
    e.save(db, ident, caster)
    return {"applied": True, "payment": payment, "effect_id": key, "sealed": f["id"]}


def structure(db, actor, feature):
    f = row(db, feature)
    require(f["kind"] == "object" and json.loads(f["terms"])["object"] in ("surface", "door", "workpiece") and where(db, actor) == f["place"],
            "name an existing structure here")
    return f


def create_dose(db, effect, ref, owner, at, hp, terms, subject, origin="dm"):
    place = where(db, owner)
    require(db.execute("SELECT count(*) FROM feature WHERE place=? AND kind='enclosure'", (place,)).fetchone()[0] < PER_PLACE,
            "too many item effects at this place")
    ident = effect or uuid.uuid4().hex
    _insert(db, ident, "enclosure", origin, ref, owner, place, at, hp, 0, terms, subject_feature=subject["id"] if subject else None, effect=effect)
    return ident


def reinforcement(db, feature):
    """Monolith seal: the strongest structural DR on this object, against ordinary physical damage only."""
    return max((json.loads(r[0]).get("structural_dr", 0) for r in db.execute(
        "SELECT terms FROM feature WHERE kind='enclosure' AND subject_feature=?", (feature,))), default=0)


def tangled_metres(db, actor, ground, moved):
    fields(ground, ("feature", "meters"))
    f = row(db, ground["feature"])
    require(json.loads(f["terms"]).get("half_movement") and f["place"] == where(db, actor), "that ground does not slow movement here")
    return integer(ground["meters"], 0, moved)


def end_item_effect(db, a):
    """The authored early endings the engine cannot see: a double touched, incense destroyed, a bridge broken."""
    from .encounter import stop_effect
    fields(a, ("op", "effect", "reason", "public"))
    label(a["reason"], 2000)
    found = db.execute("SELECT spell,channel FROM effect WHERE id=?", (label(a["effect"]),)).fetchone()
    require(found and (found["spell"].startswith(("consumable.", "enchant.")) or found["spell"].startswith("creature.")   # a duplicate touched, dim light lost
                       and (found["channel"].startswith("place:") or found["channel"] == "state:invisible")), "unknown item effect")
    require(not found["channel"].startswith("lockout:"), "a waiting interval does not end early")
    stop_effect(db, a["effect"])
    return {"ended": a["effect"]}


def cross_ground(db, a, rolls):
    """Rapidly crossing a frost patch: AGI + Acrobatics against its authored DC, or fall prone."""
    from . import adjudication as adj, encounter as e
    from .ancestry import skill_bonus
    fields(a, ("op", "actor", "feature", "reason", "public"))
    label(a["reason"], 2000)
    who = a["actor"]
    actor = c.load(db, who)
    e.living(actor, True)
    f = row(db, a["feature"])
    dc = json.loads(f["terms"]).get("dc")
    require(f["kind"] == "enclosure" and dc and f["place"] == where(db, who), "no slippery ground here")
    from .creatures import terms as creature_terms
    if ((creature_terms(db, actor) or {}).get("passage") or {}).get("ice"):   # a frost elemental walks on ice unimpeded
        return {"crossed": True, "prone": False}
    armor, hindered = e.eq.impaired_check(db, actor, {"skill": "Acrobatics", "strenuous": True})
    kept = rolls.check("Cross the ice", "AGI", c.derived(db, actor)["effective"]["AGI"], e.rank(actor, "Acrobatics"),
                       skill_bonus(actor, "Acrobatics") + armor, dc, dis=hindered, who=actor)["met_dc"]
    # A prone condition names another creature as its source, so the one who made the ice only gets the result.
    if not kept and who != f["owner"] and not db.execute("SELECT 1 FROM condition_instance WHERE target=? AND kind='prone'", (who,)).fetchone():
        adj.condition(db, who, f["owner"], "prone", "shove")
    return {"crossed": kept, "prone": not kept, "rolls": adj.projection(rolls.records, {})}


# --- DM operations -------------------------------------------------------------------------------------------------

def introduce(db, a):
    fields(a, ("op", "place", "label", "object", "material", "public"), ("hp", "dr", "closed"))
    place = label(a["place"])
    require(db.execute("SELECT 1 FROM identity_ref WHERE id=? AND kind='place'", (place,)).fetchone(), "missing authored place")
    require(a["object"] in OBJECTS, "unknown object kind")
    require(db.execute("SELECT count(*) FROM feature WHERE place=? AND kind='object'", (place,)).fetchone()[0] < PER_PLACE,
            "too many objects at this place")
    hp = integer(a["hp"], 1, 500) if "hp" in a else None
    require("dr" not in a or hp is not None, "protection needs authored durability")
    closed = boolean(a.get("closed", False))
    require(not closed or a["object"] in ("container", "door"), "only a container or door is closed")
    ident = uuid.uuid4().hex
    _insert(db, ident, "object", "dm", None, None, place, label(a["label"], 120), hp, integer(a.get("dr", 0), 0, 50),
            {"object": a["object"], "material": label(a["material"], 60), "closed": closed})
    return {"feature": ident}


def destroy(db, f):
    """Ends a feature through its own lifetime: a hold or enclosure through the effect or condition it embodies."""
    from . import adjudication as adj, encounter as e
    for s in db.execute("SELECT effect FROM feature WHERE subject_feature=? AND effect IS NOT NULL", (f["id"],)).fetchall():
        e.stop_effect(db, s[0])
    for s in db.execute("SELECT * FROM feature WHERE subject_feature=? AND effect IS NULL AND hold IS NULL", (f["id"],)).fetchall():
        db.execute("DELETE FROM feature WHERE id=?", (s["id"],))
    if (f["source"] or "").startswith("enchant.") and f["subject_feature"]:
        from .enchanting import unreinforce
        unreinforce(db, f)
    if f["effect"]:
        e.stop_effect(db, f["effect"])
    elif f["hold"]:
        cond = db.execute("SELECT * FROM condition_instance WHERE id=?", (f["hold"],)).fetchone()
        if cond["cause"] == "spell" and db.execute("SELECT 1 FROM effect WHERE id=?", (f["hold"],)).fetchone():
            e.stop_effect(db, f["hold"])
        else:
            adj.remove_condition(db, cond)
    db.execute("DELETE FROM feature WHERE id=?", (f["id"],))
    if f["origin"] == "spell" and f["kind"] == "enclosure" and f["effect"] is None and not db.execute(
            "SELECT 1 FROM feature WHERE subject_feature=?", (f["subject_feature"],)).fetchone():
        if db.execute("SELECT 1 FROM effect WHERE id=?", (f["subject_feature"],)).fetchone():
            e.stop_effect(db, f["subject_feature"])   # the last section of a barrier takes the barrier with it


def remove(db, a):
    fields(a, ("op", "feature", "reason", "public"))
    label(a["reason"], 2000)
    f = row(db, a["feature"])
    require(f["kind"] in ("object", "enclosure"), "only an object or a placed item effect is removed by adjudication")
    destroy(db, f)
    return {"removed": f["id"]}


def strike(db, a, rolls):
    """One strike against a feature with authored HP. Everything is validated before payment and RNG."""
    from . import encounter as e, equipment as eq, adjudication as adj
    fields(a, ("op", "actor", "feature", "hit", "reason", "public"),
           ("spell", "distance_m", "requirements", "vitality", "reservoirs", "weapon", "weapon_lot", "skill", "attribute"))
    label(a["reason"], 2000)
    ident = a["actor"]
    actor = c.load(db, ident)
    e.living(actor, True)
    f = row(db, a["feature"])
    require(f["hp"] is not None, "this feature has no authored durability")
    if f["subject_actor"]:
        from .atlas import together
        together(db, [ident, f["subject_actor"]])
    else:
        require(where(db, ident) == f["place"], "the feature is not here")
    hit = a["hit"]
    require(isinstance(hit, dict) and set(hit) in ({"automatic"}, {"dc", "basis"}), "declare the hit basis")
    if "dc" in hit:
        dc = integer(hit["dc"], *DC)
        label(hit["basis"], 400)
    else:
        label(hit["automatic"], 400)
        dc = None
    by_spell = "spell" in a
    require(by_spell != ("weapon" in a), "strike with one spell or one weapon")
    if by_spell:
        require(not ({"weapon_lot", "skill", "attribute"} & a.keys()), "weapon terms belong to a weapon strike")
        require({"distance_m", "requirements", "vitality"} <= a.keys(), "declare the spell's distance, conditions and payment")
        ref = a["spell"]
        entry = c.record(db, ref, {"spell"})
        plan = e.spell_plan(db, a, actor, ref, entry)
        fx = plan["effect"]
        require(fx["op"] == "damage" and plan["resolve"] == "physical" and entry["target"] == "one creature or object"
                and not ({"rider", "area", "group", "targets", "restraint", "reaction"} & plan.keys())
                and not entry["concentration"], "this spell has no authored object strike")
        require(not plan.get("control_dc"), "a modified or overcast strike needs authored object terms")
        boolean(a["vitality"])
        reservoirs = a.get("reservoirs", [])
        _, remainder = e.reservoir_draws(db, actor, reservoirs, plan["cost"])
        life = 2 * max(0, remainder - actor["resources"]["mp"])
        require(life < actor["resources"]["hp"] and (not life or a["vitality"]), "insufficient authorized payment")
        e.consume_turn(db, ident)
        payment = e.pay(db, ident, actor, plan["cost"], a["vitality"], reservoirs)
        pain, dreaded = e.afflictions(db, ident)
        roll = None
        if dc is not None:
            roll = rolls.check("Spell strike on a feature", "INT", plan["stat"]["INT"], plan["prof"],
                               plan["accuracy"] + 2 * plan["affinity"] + eq.focus_bonus(db, actor, "spell_attack", entry["currents"]) - pain,
                               dc, "attack", dis=dreaded or e.impaired(db, ident, False), who=actor)
        from .spells import spi_term
        crit = bool(roll and roll["double_base_dice"])
        landed = roll is None or roll["hit"]
        raw = max(0, rolls.dice("Spell magnitude", fx["count"] * (1 + crit), fx["sides"], fx["flat"] + spi_term(fx, plan["stat"]["SPI"]))) if landed else 0
        channel, penetration, result = fx["channel"], plan["penetration"], {"payment": payment}
        multiplier = 1
    else:
        require(not ({"distance_m", "requirements", "vitality", "reservoirs"} & a.keys()), "spell terms belong to a spell strike")
        require(not db.execute("SELECT 1 FROM condition_instance WHERE target=? AND kind='disarmed'", (ident,)).fetchone(),
                "recover weapon before use")
        g = eq.held(actor, a["weapon"])
        if "weapon_lot" in a:
            g = eq.lot(actor, a["weapon_lot"])
            require(g["entry"] == a["weapon"] and eq.active(g) and eq.where(g) in eq.HAND, "unavailable weapon lot")
        weapon = c.record(db, a["weapon"], {"weapon"})
        profile = weapon.get("profile", {})
        skill, stat = a["skill"], a["attribute"]
        require(e.WEAPON_SKILLS.get(profile.get("skill")) == skill, "skill does not match the held weapon")
        require(skill != "Archery" and not profile.get("effective_range_m"), "a ranged strike on a feature awaits authored object terms")
        require(stat == "STR" or (stat == "AGI" and "finesse" in weapon["properties"]), "invalid attack attribute")
        require(not ("reload" in weapon["properties"]), "a reloading weapon awaits authored object terms")
        accuracy, intrinsic, binding_pen, components = eq.weapon_terms(db, g, None)
        require(not components, "typed binding damage against a feature awaits authored object terms")
        e.consume_turn(db, ident)
        bonus = c.derived(db, actor)["effective"][stat]
        pain, dreaded = e.afflictions(db, ident)
        armor_mod, armor_dis = eq.impaired_check(db, actor, {"skill": skill, "strenuous": True})
        dis = dreaded or armor_dis or e.impaired(db, ident, False) or ("heavy" in weapon["properties"] and bonus < 2)
        roll = None
        if dc is not None:
            roll = rolls.check("Weapon strike on a feature", stat, bonus, e.rank(actor, skill), accuracy + armor_mod - pain, dc, "attack", dis=dis, who=actor)
        dice = weapon["damage"]
        if "versatile" in weapon["properties"] and eq.where(g) == "both":
            step = {4: 6, 6: 8, 8: 10, 10: 12}
            require(dice["sides"] in step, "versatile die needs authored step")
            dice = {**dice, "sides": step[dice["sides"]]}
        crit = bool(roll and roll["double_base_dice"])
        landed = roll is None or roll["hit"]
        raw = max(0, rolls.dice("Weapon damage", dice["count"] * (1 + crit), dice["sides"], bonus + intrinsic)) if landed else 0
        pen = next((int(x.split("-")[1]) for x in weapon["properties"] if x in ("penetration-1", "penetration-2")), 0)
        channel, penetration, result = weapon["damage_type"], pen + binding_pen, {}
        t = json.loads(f["terms"])
        # Siegebreaker: physical melee damage against a nonliving, non-creature physical barrier or structure (a DM
        # door or surface), after DR. Never a restraint (a magical barrier or a creature's web) or another object.
        multiplier = max(c.perk_effects(db, actor).get("structure_damage_multiplier", [1])) \
            if f["kind"] == "object" and t["object"] in ("door", "surface") and channel in e.PHYSICAL else 1
    actor["rest_until"] = None
    e.save(db, ident, actor)
    result.update(hit=landed, **({"roll": roll["total"]} if roll else {}))
    if not landed:
        return result
    dealt = multiplier * int(sum(adj.mitigation([dict(type=channel, raw=raw, armor=True, traits=[])],
                                                    f["dr"] + (reinforcement(db, f["id"]) if not by_spell and channel in e.PHYSICAL else 0), penetration)))
    left = max(0, f["hp"] - dealt)
    result.update(damage=dealt, feature=f["id"])
    if left == 0:
        destroy(db, f)
        result["destroyed"] = True
    else:
        db.execute("UPDATE feature SET hp=?,revision=? WHERE id=?", (left, k.state(db)["revision"] + 1, f["id"]))
        result["destroyed"] = False
    return result


def dispatch(db, a, rolls):
    if a["op"] == "introduce_object":
        return introduce(db, a)
    if a["op"] == "remove_object":
        return remove(db, a)
    if a["op"] == "end_item_effect":
        return end_item_effect(db, a)
    if a["op"] == "cross_ground":
        return cross_ground(db, a, rolls)
    return strike(db, a, rolls)


# --- views, persistence and audit ------------------------------------------------------------------------------

def player_view(db, place):
    """What a present player may know: objects at the place by label and kind, and restraints there. Durability,
    protection and seal strength are DM state."""
    out = []
    for f in db.execute("SELECT id,kind,label,terms,subject_actor,subject_feature FROM feature WHERE place=? ORDER BY id", (place,)):
        t = json.loads(f["terms"])
        if t.get("illusion"):   # a player learns of an illusion from the fiction or see_through, never from the engine
            continue
        item = {"feature": f["id"], "kind": f["kind"], "label": f["label"]}
        if f["kind"] == "object":
            item["object"] = t["object"]
        if f["subject_actor"]:
            item["holding"] = f["subject_actor"]
        if f["subject_feature"]:
            item["on"] = f["subject_feature"]
        out.append(item)
    return out


def upgrade(db):
    """Schema 9 to 10 for a verified M8.2 save. Holds that already carry authored HP receive their feature at full
    durability, which is exact: no rule could damage a restraint before M8.3. Spell restraints use the HP recorded
    on their effect row when they were cast; a creature web its creature's authored HP. Nothing else is created."""
    from .catalogue_map import spell_program
    from .creatures import hold_spec
    require(db.execute("PRAGMA user_version").fetchone()[0] == 9, "feature upgrade needs a schema 9 save")
    db.executescript(SCHEMA.read_text())
    rev = k.state(db)["revision"]
    for r in db.execute("SELECT ci.id,ci.target,ci.source,ci.kind,ci.cause FROM condition_instance ci "
                        "WHERE ci.kind='restrained' ORDER BY ci.id").fetchall():
        eff = db.execute("SELECT * FROM effect WHERE id=?", (r["id"],)).fetchone()
        terms = None
        if r["cause"] == "spell" and eff and eff["channel"] == "condition:restraint":
            ref = {"id": eff["spell"], "version": eff["version"]}
            prog = spell_program(ref, c.record(db, ref, {"spell"}))
            if prog and prog.get("restraint", {}).get("hp"):
                terms = ("spell", ref, eff["caster"], eff["power"], 0)
        elif r["cause"] == "creature":
            spec = hold_spec(db, r["source"], r["kind"])
            if spec["hp"]:
                beast = c.load(db, r["source"])["creature"]["entry"]
                terms = ("creature", beast, r["source"], spec["hp"], 0)
        if terms:
            origin, ref, owner, hp, dr = terms
            require(1 <= hp <= 500, "restraint durability out of bounds")
            db.execute("INSERT INTO feature VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                       (r["id"], "hold", origin, ref["id"], ref["version"], owner, where(db, r["target"]), r["target"],
                        None, "restraint", hp, hp, dr, k.encode({"condition": r["kind"]}), r["id"], None, max(1, rev)))
    db.commit()


def audit(db):
    from .catalogue_map import consumable_program, spell_program
    from .creatures import hold_spec
    rev = k.state(db)["revision"]
    places = {}
    for f in db.execute("SELECT * FROM feature ORDER BY id").fetchall():
        require(f["revision"] <= max(1, rev), "feature from the future")
        t = json.loads(f["terms"])
        require(k.encode(t) == f["terms"], "non-canonical feature terms")
        if f["kind"] == "hold":
            cond = db.execute("SELECT * FROM condition_instance WHERE id=?", (f["hold"],)).fetchone()
            require(f["hold"] == f["id"] and cond and cond["target"] == f["subject_actor"] and t == {"condition": cond["kind"]}
                    and f["effect"] is None and f["subject_feature"] is None and f["hp"] is not None, "invalid restraint feature")
            if f["origin"] == "spell":
                eff = db.execute("SELECT * FROM effect WHERE id=?", (f["id"],)).fetchone()
                ref = {"id": f["source"], "version": f["source_version"]}
                prog = spell_program(ref, c.record(db, ref, {"spell"})) if eff else None
                require(eff and cond["cause"] == "spell" and eff["caster"] == f["owner"] == cond["source"]
                        and (eff["spell"], eff["version"]) == (f["source"], f["source_version"])
                        and prog and prog.get("restraint", {}).get("hp") and f["hp_max"] == eff["power"] and f["dr"] == 0,
                        "restraint feature does not match its spell")
            else:
                require(f["origin"] == "creature" and cond["cause"] == "creature" and f["owner"] == cond["source"],
                        "restraint feature does not match its creature")
                beast = c.load(db, f["owner"])["creature"]["entry"]
                require((beast["id"], beast["version"]) == (f["source"], f["source_version"])
                        and hold_spec(db, f["owner"], cond["kind"])["hp"] == f["hp_max"] and f["dr"] == 0,
                        "restraint feature does not match its creature")
        elif f["kind"] == "object":
            require(f["origin"] == "dm" and f["source"] is None and f["owner"] is None and f["hold"] is None
                    and f["effect"] is None and f["subject_actor"] is None and f["subject_feature"] is None
                    and set(t) == {"object", "material", "closed"} and t["object"] in OBJECTS
                    and (not t["closed"] or t["object"] in ("container", "door"))
                    and (f["hp"] is not None or f["dr"] == 0), "invalid object feature")
            require(db.execute("SELECT 1 FROM identity_ref WHERE id=? AND kind='place'", (f["place"],)).fetchone(), "object outside an authored place")
            places[f["place"]] = places.get(f["place"], 0) + 1
            require(places[f["place"]] <= PER_PLACE, "too many objects at this place")
        elif f["kind"] == "seal":
            eff = db.execute("SELECT * FROM effect WHERE id=?", (f["effect"],)).fetchone()
            box = db.execute("SELECT * FROM feature WHERE id=?", (f["subject_feature"],)).fetchone()
            ref = {"id": f["source"], "version": f["source_version"]}
            prog = spell_program(ref, c.record(db, ref, {"spell"})) if eff else None
            require(eff and f["effect"] == f["id"] and box and box["kind"] == "object" and json.loads(box["terms"])["object"] == "container"
                    and box["place"] == f["place"] and eff["caster"] == f["owner"] and eff["channel"] == "seal:container"
                    and (eff["spell"], eff["version"]) == (f["source"], f["source_version"]) and prog
                    and prog["effect"]["op"] == "seal" and t == {"bonus": eff["power"], "against": ["force", "lockpicking"]}
                    and eff["power"] in {x["effect"]["flat"] for x in [prog, *prog.get("stages", {}).values()] if "effect" in x}
                    and f["hp"] is None and f["dr"] == 0 and f["hold"] is None and f["subject_actor"] is None, "invalid seal feature")
        elif f["origin"] == "creature":   # what a creature's ability placed: the reviewed ability's own numbers
            eff = db.execute("SELECT * FROM effect WHERE id=?", (f["effect"],)).fetchone() if f["effect"] else None
            from .creatures import terms as creature_terms
            beast = c.load(db, f["owner"])
            pin = (beast.get("creature") or {}).get("entry")
            spec = next((s for n, s in creature_terms(db, beast)["abilities"].items()
                         if eff and s["form"] == "place" and eff["channel"] == "place:%s.%s" % (pin["id"][9:], n)), None) if pin else None
            require(spec and f["effect"] == f["id"] and (f["source"], f["source_version"]) == (eff["spell"], eff["version"]) == (pin["id"], pin["version"])
                    and t == spec["place"] and eff["caster"] == eff["target"] == f["owner"] and eff["power"] == 0
                    and eff["concentration"] == int(spec["concentration"]) and f["hp"] is None and f["dr"] == 0
                    and f["hold"] is None and f["subject_actor"] is None and f["subject_feature"] is None, "invalid creature effect at a place")
        elif f["origin"] == "spell":   # section 7: what a working placed
            from .workings import audit_feature as audit_working
            audit_working(db, f, t, db.execute("SELECT * FROM effect WHERE id=?", (f["effect"],)).fetchone() if f["effect"] else None)
        elif (f["source"] or "").startswith("enchant."):   # section 6: what an enchantment placed
            from .enchanting import audit_feature
            audit_feature(db, f, t, db.execute("SELECT * FROM effect WHERE id=?", (f["effect"],)).fetchone() if f["effect"] else None)
        else:   # what one dose placed: the reviewed program's own numbers, and its effect's owner and strength
            ref = {"id": f["source"], "version": f["source_version"]}
            prog = consumable_program(ref, c.record(db, ref, {"consumable"})) if f["source"] else None
            scene = (prog or {}).get("scene", {})
            eff = db.execute("SELECT * FROM effect WHERE id=?", (f["effect"],)).fetchone() if f["effect"] else None
            box = db.execute("SELECT kind,place FROM feature WHERE id=?", (f["subject_feature"],)).fetchone() if f["subject_feature"] else None
            require(f["origin"] == "dm" and f["owner"] and f["hold"] is None and f["subject_actor"] is None and f["dr"] == 0
                    and scene.get("kind") in ("placed", "mark") and t == scene.get("place", {})
                    and (eff is not None) == (scene["kind"] == "placed") and bool(box) == bool(scene.get("subject"))
                    and (not box or box["kind"] == "object" and box["place"] == f["place"])
                    and (f["hp"] is not None) == ("hp" in scene), "invalid item effect at a place")
            require(f["place"].startswith("journey:") or db.execute("SELECT 1 FROM identity_ref WHERE id=? AND kind='place'", (f["place"],)).fetchone(),
                    "item effect outside an authored place")
            if eff:
                require(f["effect"] == f["id"] and eff["caster"] == eff["target"] == f["owner"]
                        and (eff["spell"], eff["version"]) == (f["source"], f["source_version"])
                        and eff["channel"] == scene.get("channel", "place:" + f["source"][11:])
                        and eff["power"] == scene.get("power", f["hp_max"] or 0), "item effect does not match its source")
    # Every authored-HP hold has its feature; every seal effect has its seal.
    for r in db.execute("SELECT ci.id,ci.cause,ci.source,ci.kind,e.spell,e.version,e.channel FROM condition_instance ci "
                        "LEFT JOIN effect e ON e.id=ci.id WHERE ci.kind='restrained'").fetchall():
        needs = False
        if r["cause"] == "spell" and r["spell"] and r["channel"] == "condition:restraint":
            ref = {"id": r["spell"], "version": r["version"]}
            needs = bool((spell_program(ref, c.record(db, ref, {"spell"})) or {}).get("restraint", {}).get("hp"))
        elif r["cause"] == "creature":
            needs = bool(hold_spec(db, r["source"], r["kind"])["hp"])
        require(not needs or db.execute("SELECT 1 FROM feature WHERE id=? AND kind='hold'", (r["id"],)).fetchone(),
                "restraint without its feature")
    require(not db.execute("SELECT 1 FROM effect WHERE channel='seal:container' AND id NOT IN (SELECT id FROM feature WHERE kind='seal')").fetchone(),
            "seal effect without its feature")
    require(not db.execute("SELECT 1 FROM effect WHERE (channel LIKE 'place:%' OR channel='check:sanctuary') AND id NOT IN "
                           "(SELECT id FROM feature WHERE kind='enclosure')").fetchone(), "placed item effect without its place")
