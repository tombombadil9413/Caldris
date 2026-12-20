"""M8.2 limited-use lifecycle: native scope identities and one versioned perk-use record.

A use is (actor, pinned perk id/version, the perk's authored scope, the native identity of that scope). Identities
come from native state only, never from a caller:
  turn      B<battle>:R<round>:T<position>  the managed battle's active turn
  round     B<battle>:R<round>              the managed battle's round
  encounter E<encounter>                    the encounter guard's current encounter
  rest      C<cycles>                       the actor's completed safe eight-hour rest blocks
The battle serial advances at every start_battle; the encounter serial only when the guard rises from 0 to 1, so
restarting a battle inside a continuing encounter never resets an encounter use. A use row is deleted only when its
scope can no longer recur: turn and round rows at the battle's end, encounter rows at the encounter's end, rest rows
when the actor completes a further safe eight-hour rest. The audit therefore admits only rows of a live scope."""
import re
from pathlib import Path
from . import characters as c, kernel as k
from .resolution import fields, label, require

SCOPES = ("turn", "round", "encounter", "rest")
ACTIONS = {"use_perk", "meditate"}
MEDITATION_SECONDS = 600
SCHEMA = Path(__file__).with_name("m82-schema.sql")


def serial(db):
    return db.execute("SELECT encounter,battle,defeats FROM scope_serial WHERE singleton=1").fetchone()


def guard_active(db):
    return bool(db.execute("SELECT active FROM encounter_guard").fetchone()[0])


def cycles(db, ident):
    row = db.execute("SELECT cycles FROM rest_cycle WHERE actor=?", (ident,)).fetchone()
    return row[0] if row else 0


def scope_id(db, ident, scope):
    """The native identity of the scope now, or None where that scope does not exist (no battle, no encounter)."""
    require(scope in SCOPES, "unknown use scope")
    if scope == "rest":
        return f"C{cycles(db, ident)}"
    if scope == "encounter":
        return f"E{serial(db)['encounter']}" if guard_active(db) else None
    battle = db.execute("SELECT turn,round FROM battle").fetchone()
    if not battle:
        return None
    base = f"B{serial(db)['battle']}:R{battle['round']}"
    return base + f":T{battle['turn']}" if scope == "turn" else base


# --- scope transitions (called by the native operations that change the guard, the battle or a rest) ---------

def begin_encounter(db):
    db.execute("UPDATE scope_serial SET encounter=encounter+1,defeats=1")


def end_encounter(db):
    """The encounter's genuine close (the guard falls: the encounter op, or end_battle without encounter_continues).
    Its uses and defeat history end with it. An inherited encounter's incomplete-history flag (upgrade) applied only
    to that encounter, so the closed state is neutral and complete; re-declaration or a continuing battle never
    reaches here, so the flag holds, and Relentless Assault stays refused, for as long as that encounter lasts."""
    db.execute("DELETE FROM perk_use WHERE scope='encounter'")
    db.execute("DELETE FROM defeat")
    db.execute("UPDATE scope_serial SET defeats=1")   # issue #18


def begin_battle(db):
    db.execute("UPDATE scope_serial SET battle=battle+1")


def end_battle(db):
    db.execute("DELETE FROM perk_use WHERE scope IN ('turn','round')")


def complete_rest(db, ident, blocks):
    if blocks <= 0:
        return
    db.execute("INSERT INTO rest_cycle VALUES(?,?) ON CONFLICT(actor) DO UPDATE SET cycles=cycles+excluded.cycles",
               (ident, blocks))
    db.execute("DELETE FROM perk_use WHERE actor=? AND scope='rest'", (ident,))


def record_defeat(db, ident):
    """A creature reduced from alive to 0 HP inside an encounter (set_life). Native event history, kept for the
    encounter's lifetime only."""
    if guard_active(db):
        db.execute("INSERT OR IGNORE INTO defeat VALUES(?,?,?)",
                   (serial(db)["encounter"], ident, k.state(db)["revision"] + 1))


def defeated(db, ident):
    return bool(db.execute("SELECT 1 FROM defeat WHERE encounter=? AND actor=?", (serial(db)["encounter"], ident)).fetchone())


# --- the use record ---------------------------------------------------------------------------------------

def held(db, actor, key):
    """(ref, value, scope) of the owned pinned catalogue perk carrying this effect key, else None."""
    from .catalogue_map import perk_program
    for ref in actor.get("perks", []):
        prog = perk_program(ref, c.record(db, ref, {"perk"}))
        if prog and key in prog["effects"]:
            return ref, prog["effects"][key], prog["uses"]
    return None


def spent(db, ident, ref, scope, sid):
    return bool(db.execute("SELECT 1 FROM perk_use WHERE actor=? AND perk=? AND version=? AND scope=? AND scope_id=?",
                           (ident, ref["id"], ref["version"], scope, sid)).fetchone())


def available(db, ident, actor, key):
    """(ref, value, scope, scope_id) when the actor holds the perk and its use in the current scope is unspent."""
    found = held(db, actor, key)
    if not found:
        return None
    ref, value, scope = found
    sid = scope_id(db, ident, scope)
    if sid is None or spent(db, ident, ref, scope, sid):
        return None
    return ref, value, scope, sid


def require_available(db, ident, actor, key, what):
    found = held(db, actor, key)
    require(found, f"{what} not held")
    ref, value, scope = found
    sid = scope_id(db, ident, scope)
    require(sid is not None, f"{what}: no current {scope} scope")
    require(not spent(db, ident, ref, scope, sid), f"{what} already used this {scope}")
    return ref, value, scope, sid


def spend(db, ident, use):
    ref, _, scope, sid = use
    db.execute("INSERT INTO perk_use VALUES(?,?,?,'perk',?,?,?)",
               (ident, ref["id"], ref["version"], scope, sid, k.state(db)["revision"] + 1))
    return {"perk": ref["id"], "scope": scope}


def player_view(db, ident, actor):
    """The viewer's own limited-use perks and the state of each in its current native scope. No scope identity,
    other actor or defeat history is exposed."""
    from .catalogue_map import perk_program
    out = []
    for ref in actor.get("perks", []):
        prog = perk_program(ref, c.record(db, ref, {"perk"}))
        if prog and prog["uses"]:
            sid = scope_id(db, ident, prog["uses"])
            state = "no current scope" if sid is None else "spent" if spent(db, ident, ref, prog["uses"], sid) else "available"
            out.append({"perk": ref, "scope": prog["uses"], "state": state})
    return out


# --- consumers with their own operation -------------------------------------------------------------------

def dispatch(db, a):
    from . import encounter as e
    op = a["op"]
    fields(a, ("op", "actor", "perk", "public"))
    ident = a["actor"]
    actor = c.load(db, ident)
    e.living(actor, True)
    require(actor.get("life", "alive") == "alive", "requires consciousness")
    require(isinstance(a["perk"], dict) and set(a["perk"]) == {"id", "version"}, "name the held perk")
    require(a["perk"] in actor.get("perks", []), "perk not held")
    key = "second_wind_sp" if op == "use_perk" else "mana_nexus_mp"
    found = held(db, actor, key)
    require(found and found[0] == a["perk"], "this perk has no such use")
    if op == "use_perk":
        # Second Wind: an action inside a genuine encounter, once per encounter (the guard's identity).
        use = require_available(db, ident, actor, key, "Second Wind")
        e.consume_turn(db, ident)
        pools, cap = actor["resources"], c.derived(db, actor)["maxima"]["sp"]
        gain = max(0, min(use[1], cap - pools["sp"]))
        pools["sp"] += gain
        actor["rest_until"] = None
        e.save(db, ident, actor)
        return {**spend(db, ident, use), "recovered_sp": gain, "sp": pools["sp"]}
    # Mana Nexus: ten uninterrupted minutes of meditation outside combat with no concentration effect; restores up
    # to 8 spent personal MP once per completed safe eight-hour rest cycle. Never a reservoir.
    require(actor["resources"]["mp"] is not None, "no personal mana")
    require(not guard_active(db), "meditation is outside combat")
    require(not e.maintained(db, ident), "end concentration effects before meditating")
    use = require_available(db, ident, actor, key, "Mana Nexus")
    start = k.state(db)["seconds"]
    out = k.advance(db, MEDITATION_SECONDS)
    elapsed = out["seconds"] - start
    actor = c.load(db, ident)
    e.recover_mana(db, actor, elapsed, c.derived(db, actor))
    actor["rest_until"] = None
    done = (elapsed == MEDITATION_SECONDS and actor.get("life", "alive") == "alive" and actor["resources"]["hp"] > 0
            and not e.maintained(db, ident))
    result = {**out, "meditated_seconds": elapsed, "completed": done}
    if done:
        cap = c.derived(db, actor)["maxima"]["mp"]
        gain = max(0, min(use[1], cap - actor["resources"]["mp"]))
        actor["resources"]["mp"] += gain
        result.update(spend(db, ident, use), restored_mp=gain)
    e.save(db, ident, actor)
    return result


# --- persistence --------------------------------------------------------------------------------------------

def upgrade(db):
    """Schema 8 to 9 for a verified M8.0/M8.1 (or earlier schema-8) save. No limited-use perk was executable
    before M8.2, so the use history is established as empty. An encounter already active receives identity 1 and
    is marked as lacking defeat history (Relentless Assault is refused inside it) until that encounter genuinely
    closes (end_encounter); an active battle identity 1."""
    require(db.execute("PRAGMA user_version").fetchone()[0] == 8, "limited-use upgrade needs a schema 8 save")
    active = guard_active(db)
    battle = bool(db.execute("SELECT 1 FROM battle").fetchone())
    require(active or not battle, "a managed battle outside an encounter")
    db.executescript(SCHEMA.read_text())
    db.execute("UPDATE scope_serial SET encounter=?,battle=?,defeats=?", (int(active), int(battle), 0 if active else 1))
    db.commit()


ROUND = re.compile(r"B([1-9][0-9]*):R([1-9][0-9]*)")
TURN = re.compile(r"B([1-9][0-9]*):R([1-9][0-9]*):T(0|[1-9][0-9]*)")


def audit(db):
    from .catalogue_map import perk_program
    rows = db.execute("SELECT * FROM scope_serial").fetchall()
    require(len(rows) == 1, "invalid scope identity")
    enc, bat, complete = rows[0]["encounter"], rows[0]["battle"], rows[0]["defeats"]
    active = guard_active(db)
    battle = db.execute("SELECT turn,round FROM battle").fetchone()
    require(not active or enc >= 1, "active encounter without identity")
    require(not battle or (active and bat >= 1), "active battle without identity")
    require(complete == 1 or active, "incomplete defeat history outside its encounter")
    rev = k.state(db)["revision"]
    for u in db.execute("SELECT * FROM perk_use ORDER BY actor,perk,scope,scope_id").fetchall():
        require(u["revision"] <= rev, "perk use from the future")
        ref = {"id": u["perk"], "version": u["version"]}
        prog = perk_program(ref, c.record(db, ref, {"perk"}))
        require(prog and prog["uses"] == u["scope"], "perk use outside its authored scope")
        sid = u["scope_id"]
        if u["scope"] == "encounter":
            require(active and sid == f"E{enc}", "perk use outside the current encounter")
        elif u["scope"] == "rest":
            require(sid == f"C{cycles(db, u['actor'])}", "perk use outside the current rest cycle")
        else:
            m = (TURN if u["scope"] == "turn" else ROUND).fullmatch(sid)
            require(m and battle and int(m[1]) == bat, "perk use outside the current battle")
            rnd = int(m[2])
            require(rnd <= battle["round"], "perk use in a future round")
            if u["scope"] == "turn":
                require(rnd < battle["round"] or int(m[3]) <= battle["turn"], "perk use in a future turn")
    for d in db.execute("SELECT * FROM defeat").fetchall():
        require(active and d["encounter"] == enc and d["revision"] <= rev, "defeat outside the current encounter")
    for r in db.execute("SELECT actor FROM rest_cycle").fetchall():
        require(db.execute("SELECT 1 FROM actor WHERE id=?", (r[0],)).fetchone(), "rest cycle of an unknown actor")
