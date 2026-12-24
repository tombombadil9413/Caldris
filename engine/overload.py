"""D09. Actor-local deadlines and concealed damage audit using the triggering batch's RNG."""
from contextvars import ContextVar
import uuid
import json
from . import characters as c, encounter, equipment as eq, kernel
from .resolution import boolean, integer, require

PREFIX = "overload/"
BANDS = ("stable", "strained", "unstable", "overloaded", "critical")
HAZARD = BANDS[3:]
VOLUNTARY = {"activate_binding", "move_item", "set_binding", "finish_project", "resolve_project", "respec", "unbind_item"}
# Timed handlers hold a live document until elapsed work/recovery is saved. Defer
# that actor's check to the end of the same action, before any subsequent action.
FRAME = ContextVar("caldris_action")


def harm(db, ident, actor, amount, rolls):
    terms = dict(dr=0, penetration=0, susceptibility="ordinary", wound="acute", lethal=True,
                 injury_dc=15, binary="threshold", location="internal", threat="arcane backlash")
    return encounter.damage(db, ident, actor, amount, "arcane", terms, rolls)


def band(db, actor):
    if actor.get("life") == "dead":
        return "stable"
    return c.derived(db, actor)["arcane_status"]


def sync(db, ident, actor, delay=0):
    current = db.execute("SELECT * FROM overload WHERE actor=?", (ident,)).fetchone()
    if not current and not any(g.get("enchants") for g in actor["gear"]):
        return
    status = band(db, actor)
    if current:
        if status == current["band"]:
            return
        if status == "overloaded" and current["band"] == "critical":
            db.execute("UPDATE overload SET band=? WHERE actor=?", (status, ident))
            return
        db.execute("UPDATE scheduled SET resolved=1 WHERE id=?", (current["event"],))
        db.execute("DELETE FROM overload WHERE actor=?", (ident,))
    if status in HAZARD:
        key = PREFIX + uuid.uuid4().hex
        due = integer(kernel.state(db)["seconds"] + delay)
        db.execute("INSERT INTO scheduled VALUES(?,?,?,0,0,0)", (key, due, "Arcane overload"))
        db.execute("INSERT INTO overload VALUES(?,?,?,?)", (ident, key, status, due))


def resolve(db, row, aid, rng):
    ident = row["actor"]
    actor = c.load(db, ident)
    status = band(db, actor)
    require(status == row["band"] and status in HAZARD, "stale overload event")
    rolls = encounter.Rolls(rng)
    dc = 20 if status == "critical" else 16
    test = rolls.check("Arcane overload", "SPI", c.derived(db, actor)["effective"]["SPI"],
                       encounter.rank(actor, "Spiritual Attunement"), 0, dc, who=actor)
    result = {"band": status, "rolls": rolls.records}
    db.execute("DELETE FROM overload WHERE actor=?", (ident,))
    db.execute("UPDATE scheduled SET resolved=1 WHERE id=?", (row["event"],))
    if not test["met_dc"]:
        candidates = [(-data["wearer_load"], ref["id"], eq.identity(g))
                      for g, ref, data in eq.energized(db, actor)
                      if data["wearer_load"] and not data["binding"].get("protected")]
        magnitude = rolls.dice("Internal arcane damage", 4 if status == "critical" else 2, 6)
        result["damage"] = harm(db, ident, actor, magnitude, rolls)
        if candidates:
            _, binding, lot = min(candidates)
            from .bindings import stop
            stop(db, eq.lot(actor, lot), binding)
            eq.lot(actor, lot).setdefault("disabled", {})[binding] = "overload"
            result.update(disabled=binding, lot=lot)
            c.clamp(db, actor, ident)
    sync(db, ident, actor, 600)
    encounter.save(db, ident, actor)
    db.execute("INSERT INTO overload_history VALUES(?,?,?,?,?)",
               (row["event"], ident, row["due"], aid, kernel.encode(result)))
    return result


def on_due(db, key):
    row = db.execute("SELECT * FROM overload WHERE event=?", (key,)).fetchone()
    require(row and row["due"] == kernel.state(db)["seconds"], "orphan overload event")
    aid, rng, subject, pending = FRAME.get()
    if row["actor"] == subject:
        pending.append(row)
        return True
    resolve(db, row, aid, rng)
    return False


def warn(before, after):
    require(BANDS.index(after) <= BANDS.index(before),
            f"Arcane load would enter {after}. Confirm the risk with accept_hazard.")


def preview_risk(db, actor, a, before):
    # Give the warning before any optional activation test or completion roll.
    if a["op"] == "activate_binding":
        line = eq.lot(actor, a["lot"])
        key = a["binding"]["id"]
        if key in line.get("energy", {}):
            line["energy"][key]["active"] = True
            line.get("disabled", {}).pop(key, None)
    elif a["op"] == "finish_project":
        project = actor.get("projects", {}).get(a.get("project"))
        if project:
            from .professions import recipe
            plan = recipe(db, project["recipe"])["production"]
            if plan["type"] == "enchant":
                item = eq.lot(actor, project["vessel"])
                item.setdefault("enchants", []).append(plan["binding"])
    else:
        return
    warn(before, band(db, actor))


def run(db, a, aid, slot, rev, rng, dm):
    subject = a.get("owner") if a["op"] == "damage_item" else a.get("actor")
    voluntary = a["op"] in VOLUNTARY
    if voluntary:
        a = dict(a)
        accepted = boolean(a.pop("accept_hazard", False))
        original = c.load(db, subject)
        before = band(db, original)
        if not accepted:
            preview_risk(db, original, a, before)
    pending = []
    timed = {"activity", "train", "study_spell", "practice_spell", "rest", "charge_reservoir", "research", "work_project", "harvest",
             "meditate", "hold_breath"}
    token = FRAME.set((aid, rng, subject if a["op"] in timed else None, pending))
    try:
        result = kernel.act(db, a, aid, slot, rev, rng, dm)
        if voluntary and not accepted:
            warn(before, band(db, c.load(db, subject)))
        if subject and not pending:
            due = db.execute("SELECT * FROM overload WHERE actor=? AND due=(SELECT seconds FROM state)", (subject,)).fetchone()
            if due:
                pending.append(due)
        for row in pending:
            outcome = resolve(db, row, aid, rng)
            if not result.get("concealed"):
                from .adjudication import projection
                result["overload"] = {**outcome, "rolls": projection(outcome["rolls"], {})}
                if "resources" in result:
                    result["resources"] = c.load(db, subject)["resources"]
        return result
    finally:
        FRAME.reset(token)


def audit(db):
    now = kernel.state(db)["seconds"]
    for row in db.execute("SELECT id,document FROM actor"):
        status = band(db, json.loads(row["document"]))
        deadline = db.execute("SELECT o.*,s.due AS time,s.decision,s.visible,s.resolved FROM overload o "
                              "JOIN scheduled s ON s.id=o.event WHERE actor=?", (row["id"],)).fetchone()
        require(bool(deadline) == (status in HAZARD), "overload linkage mismatch")
        if deadline:
            require(deadline["event"].startswith(PREFIX) and deadline["band"] == status
                    and now <= deadline["time"] == deadline["due"] <= now + 600 and
                    not (deadline["decision"] or deadline["visible"] or deadline["resolved"]), "invalid overload deadline")
    require(not db.execute("SELECT 1 FROM scheduled s LEFT JOIN overload o ON o.event=s.id "
                           "WHERE s.resolved=0 AND s.id GLOB 'overload/*' AND o.actor IS NULL LIMIT 1").fetchone(),
            "orphan overload event")
