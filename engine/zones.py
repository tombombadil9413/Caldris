"""Round two A2: persistent area zones (Firestorm, Solar Furnace, Fire Vortex, Sandstorm, Northern Gale, Thunder
Barrier). A zone is bounded and place-local: fixed at the caster's place when cast, its shape and size the reviewed
area at the caster's mastery, maintained by the caster's concentration effect and ended with it. Exposure is never
inferred from geometry: the casting declares the exposed creatures (as any R-M8-01 area), and each later round's
exposure is an authenticated DM declaration (zone_exposure) with a basis per creature. Every exposure resolves per
target with its own attack and damage. The occurrence key (zone, target, battle round) allows one exposure per
target per round. Recurrence exists only where the source defines it (per round), and only inside a managed battle:
outside one there is no round identity and no turn-to-time conversion, so later exposures are refused."""
import json

from . import characters as c, equipment as eq, kernel as k
from .resolution import fields, integer, label, require

DM_ACTIONS = {"zone_exposure", "zone_shift"}
SHIFTS = {"flame.solar_furnace": 5, "hybrid.fire_vortex": 3, "hybrid.northern_gale": 5, "storm.cyclone": 3}   # mastered: metres per action


def open_zone(db, ident, ref, entry, plan, caster, shape, key):
    """Record the zone for the concentration effect `key` with the attack and damage terms pinned at casting."""
    from .spells import spi_term
    e, z = plan["effect"], plan["zone"]
    later = z.get("later", {"count": e["count"], "sides": e["sides"]})
    terms = dict(INT=plan["stat"]["INT"], prof=plan["prof"],
                 modifier=plan["accuracy"] + 2 * plan["affinity"] + eq.focus_bonus(db, caster, "spell_attack", entry["currents"]),
                 first=[e["count"], e["sides"]], later=[later["count"], later["sides"]], flat=e["flat"],
                 spi=spi_term(e, plan["stat"]["SPI"]), spi_rule=z["spi"], channel=e["channel"], penetration=plan["penetration"],
                 **{x: z[x] for x in ("first_only", "push_m", "split", "automatic_later") if x in z}, **({"topple": True} if plan.get("topple") else {}))
    db.execute("insert into zone values(?,?,?,?,?)", (key, k.encode(caster.get("place")), shape, plan["area"]["size_m"], k.encode(terms)))
    return terms


def dice_for(db, zone, target, terms):
    """(count, sides, SPI) for a hit: a target's first hit takes the first dice; SPI by the authored rule."""
    hit_before = db.execute("select 1 from zone_hit where zone=? and target=? and hit=1", (zone, target)).fetchone()
    count, sides = terms["later" if hit_before else "first"]
    if terms["spi_rule"] == "target": spi = 0 if hit_before else terms["spi"]
    else: spi = 0 if db.execute("select 1 from zone_hit where zone=? and hit=1", (zone,)).fetchone() else terms["spi"]
    if terms.get("first_only") and db.execute("select 1 from zone_hit where zone=? and hit=1", (zone,)).fetchone(): count = 0
    return count, sides, spi


def components(raw, terms, harm):
    """One roll as the authored damage: a single type, or even shares (an odd point goes to the first type named)."""
    if "split" not in terms: return raw
    traits = [] if harm["susceptibility"] == "ordinary" else [harm["susceptibility"]]
    return [dict(type=kind, raw=(raw + 1 - n) // 2, armor=True, traits=traits) for n, kind in enumerate(terms["split"])]


def thrown_down(db, caster, who, other, terms, out):
    """What a hit does besides damage: the authored push, and prone."""
    from . import adjudication as adj
    from .encounter import save
    if other.get("life", "alive") != "alive": return
    if "push_m" in terms: out["pushed_m"] = terms["push_m"]
    if terms.get("topple"):
        out["prone"] = True
        if who != caster and not db.execute("select 1 from condition_instance where target=? and kind='prone'", (who,)).fetchone():
            save(db, who, other)
            adj.condition(db, who, caster, "prone", "shove")


def record(db, zone, target, round_key, hit):
    require(not db.execute("select 1 from zone_hit where zone=? and target=? and round=?", (zone, target, round_key)).fetchone(),
            "this creature was already exposed to the zone this round")
    db.execute("insert into zone_hit values(?,?,?,?)", (zone, target, round_key, int(hit)))


def exposure(db, a, rolls):
    """A later round's exposure, declared by the DM with a basis per creature, inside a managed battle only."""
    from .encounter import COVER, afflictions, damage, harm_for, harm_terms, impaired, living, protection, round_key, save
    fields(a, ("op", "zone", "exposed", "public"))
    row = db.execute("select z.*, e.caster, e.spell from zone z join effect e on e.id=z.effect where z.effect=?", (label(a["zone"]),)).fetchone()
    require(row, "no such active zone")
    require("field" not in json.loads(row["terms"]), "this ground affects each creature once: use its own step")
    now = round_key(db)
    require(now, "a zone's later exposures need a managed battle round")
    exposed = a["exposed"]
    require(isinstance(exposed, list) and 0 < len(exposed) <= 64, "declare the exposed creatures")
    ids = [t.get("target") for t in exposed]
    require(len(set(ids)) == len(ids), "a creature is exposed only once per declaration")
    people = {}
    for t in exposed:
        fields(t, ("target", "basis", "harm"), ("cover",))
        label(t["basis"]); harm_terms(t["harm"])
        require(t.get("cover", "none") in COVER, "a totally covered creature cannot be exposed")
        other = c.load(db, t["target"]); living(other)
        # QA-P2-04: the creature's effective presence, not its stored place, against the zone's fixed place.
        from .atlas import fixed_place
        require(k.encode(fixed_place(db, t["target"])) == row["place"], "the creature is not at the zone's place")
        harm_for(db, other, t["harm"])
        require(not db.execute("select 1 from zone_hit where zone=? and target=? and round=?", (row["effect"], t["target"], now)).fetchone(),
                "this creature was already exposed to the zone this round")
        people[t["target"]] = other
    terms = json.loads(row["terms"])
    caster = row["caster"]
    pain, dreaded = afflictions(db, caster)
    outcome = {}
    for t in exposed:
        who = t["target"]; other = people[who]
        if other.get("life") == "dead": outcome[who] = {"hit": False, "dead": True}; continue
        again = terms.get("automatic_later")
        if again:   # Heat Metal: contact goes on without another roll, for a creature the metal has already burned
            require(db.execute("select 1 from zone_hit where zone=? and target=? and hit=1", (row["effect"], who)).fetchone()
                    or not db.execute("select 1 from zone_hit where zone=? and hit=1", (row["effect"],)).fetchone(), "the metal already burns another holder")
            again = db.execute("select 1 from zone_hit where zone=? and target=? and hit=1", (row["effect"], who)).fetchone()
        view = c.derived(db, other)
        dc = view["physical_defense"] + protection(db, who, "defense") + COVER[t.get("cover", "none")]
        dis = dreaded or impaired(db, caster, False); dreaded = False
        roll = dict(hit=True, double_base_dice=0) if again else \
            rolls.check("Zone exposure attack", "INT", terms["INT"], terms["prof"], terms["modifier"] - pain, dc, "attack", dis=dis)
        if not roll["hit"]:
            record(db, row["effect"], who, now, False); outcome[who] = {"hit": False}; continue
        count, sides, spi = dice_for(db, row["effect"], who, terms)
        raw = max(0, rolls.dice("Zone damage", count * (1 + roll["double_base_dice"]), sides, terms["flat"] + spi)) if count else 0
        record(db, row["effect"], who, now, True)
        harm = dict(t["harm"], penetration=t["harm"]["penetration"] + terms["penetration"])
        outcome[who] = {"hit": True, "damage": damage(db, who, other, components(raw, terms, harm), terms["channel"], harm, rolls, supernatural=True) if count else 0}
        thrown_down(db, caster, who, other, terms, outcome[who])
        save(db, who, other)
    return {"zone": row["effect"], "spell": row["spell"], "round": now, "targets": outcome}


def shift(db, a, rolls):
    """A mastered caster moves the centre of the zone, for an action. The DM keeps the position; later exposures follow it."""
    from .encounter import consume_turn, living, save
    fields(a, ("op", "zone", "meters", "to", "public"))
    row = db.execute("select e.caster, e.spell, e.version from zone z join effect e on e.id=z.effect where z.effect=?", (label(a["zone"]),)).fetchone()
    require(row and row["spell"] in SHIFTS, "this zone does not move")
    caster = c.load(db, row["caster"])
    living(caster, True)
    require(c.mastery_stage(caster, dict(id=row["spell"], version=row["version"])) == "Mastered", "only a master moves this zone")
    integer(a["meters"], 1, SHIFTS[row["spell"]])
    consume_turn(db, row["caster"])
    caster["rest_until"] = None
    save(db, row["caster"], caster)
    return {"zone": a["zone"], "moved_m": a["meters"], "to": label(a["to"], 200)}


def audit(db):
    """Every zone belongs to a live concentration effect of its caster; every occurrence names its zone."""
    for r in db.execute("select z.effect, z.terms, e.concentration, e.spell from zone z left join effect e on e.id=z.effect"):
        if "field" in json.loads(r["terms"]):   # section 7: ground that affects each creature once, by its pinned spell
            audit_field(db, r)
        else: require(r["concentration"] == 1, "zone without its concentration effect")


def audit_field(db, r):
    from .workings import WORKS, resolve
    z = json.loads(r["terms"])
    spec = WORKS.get(r["spell"], {})
    require(spec.get("act") == "field" and z["field"] == r["spell"].split(".")[1], "ground without its spell")
    t = resolve(spec, integer(z["level"], 0, 2), integer(z["spi"], -20, 40))
    require((z["hit"], z["defense"], z["power"]) == (t["hit"], t["defense"], t["hp"] if t["power"] == "hp" else t["power"])
            and len(z["spared"]) <= t.get("excludes", 0), "ground does not match its spell")
    integer(z["standing"], -20, 60)
