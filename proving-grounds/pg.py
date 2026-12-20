#!/usr/bin/env python3
"""Proving Grounds DM harness. A thin, logged wrapper over the unmodified Caldris engine.

Every command prints one compact JSON object. Failures print {"error": ...} and exit 1.
Run `python3 pg.py help` for the command list.
"""
import hashlib
import json
import os
import secrets
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE if (HERE / "engine").is_dir() else HERE.parent
sys.path.insert(0, str(ROOT))
from engine import characters, commerce, encounter, equipment, geography, kernel, portable  # noqa: E402

PC = "pg.pc.wayfarer"
HOME = Path(os.environ.get("PG_HOME", HERE))  # where play/ and saves/ live
PLAY = HOME / "play"
SAVES = HOME / "saves"
DB = PLAY / "state.sqlite"
DIAG = PLAY / "diagnostics.jsonl"
MONTHS = ("Thawmonth", "Greenmonth", "Highsun", "Reapmonth", "Duskmonth", "Frostmonth")
WALK_S_PER_M = 0.9  # house rule: about 4 km/h. Engine has no travel-speed rule.
MODE_FACTOR = {"walk": 1.0, "cart": 0.5}
READ = {"sheet", "inventory", "cast-quote", "concentration", "entry", "audit", "route", "material-quote", "respec-quote", "status"}

HELP = {
    "start": "restore the initial save into ./play (first run only)",
    "resume SAVE.zip [DIAG.jsonl]": "restore a portable save into ./play (thread rollover)",
    "look [PLACE] [--dm]": "ONE-CALL scene read: clock, location, observations, who is present, PC vitals (+ DM-only data with --dm)",
    "act ID ACTIONS": "transact: ID is yours and unique, ACTIONS is a JSON array (engine actions or {\"x\":...} macros), inline, @file or - for stdin. Replaying an ID returns the stored result",
    "travel DEST [walk|cart]": "route, advance the clock, move the PC and scene. `travel` alone continues an interrupted journey",
    "note TEXT": "append a private DM journal note (800 chars max)",
    "sheet [ID]": "compact character summary (default: the PC)",
    "q COMMAND ARGS": "read-only engine query: inventory ID | cast-quote JSON | concentration ID | entry ID [VER] | audit TXID | material-quote JSON | respec-quote JSON | route JSON | sheet-full ID | status",
    "save [LABEL]": "write a verified portable checkpoint into ./saves with diagnostics",
    "handoff": "compact brief for starting a new chat thread from the latest save",
    "stats [GAP_SECONDS]": "latency and call-count summary from the persistent diagnostic log",
    "verify": "integrity-check the live campaign database",
}


def now_ms():
    return int(time.time() * 1000)


def out(obj):
    print(kernel.encode(obj))


def fail(message, code=1):
    print(kernel.encode({"error": str(message)}), file=sys.stderr)
    sys.exit(code)


def log(entry):
    if DIAG.parent.is_dir():
        with DIAG.open("a") as f:
            f.write(json.dumps(entry, separators=(",", ":"), sort_keys=True) + "\n")


def conn(readonly=False):
    if not DB.exists():
        fail("no campaign: run `python3 pg.py start`")
    db = kernel.connect(DB)
    if readonly:
        db.execute("pragma query_only=on")
        db.execute("begin")
    return db


def clock(seconds):
    t = 6 * 3600 + seconds  # engine second 0 is dawn (06:00) of day 1
    total_day = t // 86400
    return {"s": seconds, "day": total_day + 1, "time": f"{(t % 86400) // 3600:02d}:{(t % 3600) // 60:02d}",
            "month": MONTHS[(1 + total_day // 30) % 6], "date": f"{total_day % 30 + 1} {MONTHS[(1 + total_day // 30) % 6]}"}


def vitals(db, ident=PC):
    a = characters.load(db, ident)
    d = characters.derived(db, a)
    r = a["resources"]
    m = d["maxima"]
    return {"hp": f"{r['hp']}/{m['hp']}", "mp": None if m["mp"] is None else f"{r['mp']}/{m['mp']}",
            "sp": f"{r['sp']}/{m['sp']}", "cu": a["copper"], "life": a.get("life", "alive"), "load": d["encumbrance"]}


def name_of(a, ident):
    return a["profile"]["name"] if a.get("profile") else ident


def parse_json(arg):
    text = sys.stdin.read() if arg == "-" else Path(arg[1:]).read_text() if arg.startswith("@") else arg
    return json.loads(text)


# ---- lifecycle ---------------------------------------------------------------------------------

def cmd_start(_):
    if PLAY.exists():
        fail("campaign already running; use `resume` with a save, or move ./play aside")
    starts = sorted(SAVES.glob("*-start.zip"))
    if not starts:
        fail("no start save in ./saves")
    portable.restore(starts[-1], PLAY)
    log({"t": now_ms(), "event": "start", "save": starts[-1].name})
    db = conn(True)
    try:
        s = kernel.state(db)
    finally:
        db.close()
    return {"started": starts[-1].name, "rev": s["revision"], "clock": clock(s["seconds"]), "scene": s["scene"]}


def cmd_resume(args):
    if not args:
        fail("usage: resume SAVE.zip [DIAG.jsonl]")
    if PLAY.exists():
        backup = HOME / f"play.replaced-{int(time.time())}"
        PLAY.rename(backup)
    manifest = portable.restore(args[0], PLAY)
    if len(args) > 1:
        shutil.copyfile(args[1], DIAG)
    log({"t": now_ms(), "event": "resume", "save": Path(args[0]).name, "rev": manifest["revision"], "uid": manifest["save_uid"]})
    db = conn(True)
    try:
        s = kernel.state(db)
    finally:
        db.close()
    return {"resumed": Path(args[0]).name, "rev": s["revision"], "clock": clock(s["seconds"]), "scene": s["scene"]}


def cmd_save(args):
    SAVES.mkdir(exist_ok=True)
    db = conn()
    try:
        s = kernel.state(db)
        label = (args[0] if args else "save").replace("/", "_")
        path = SAVES / f"PG-r{s['revision']:04d}-{label}.zip"
        info = portable.export(db, path)
    finally:
        db.close()
    if DIAG.exists():
        shutil.copyfile(DIAG, path.with_suffix(".diagnostics.jsonl"))
    return {"saved": path.name, "sha256": info["sha256"], "rev": info["resume"]["revision"], "verified": True}


def cmd_verify(_):
    db = conn(True)
    try:
        s = portable.validate(db)
    finally:
        db.close()
    return {"ok": True, "rev": s["revision"], "clock": clock(s["seconds"])}


# ---- play --------------------------------------------------------------------------------------

def cmd_look(args):
    dm = "--dm" in args
    args = [a for a in args if a != "--dm"]
    db = conn(True)
    try:
        s = kernel.state(db)
        scope = args[0] if args else s["scene"]
        ctx = kernel.context(db, {"scope": scope, "audience": "dm" if dm else "player"})
        present = []
        for row in db.execute("select id,document from actor where json_extract(document,'$.place.id')=?", (scope,)):
            a = json.loads(row["document"])
            item = {"id": row["id"], "name": name_of(a, row["id"]), "life": a.get("life", "alive")}
            if row["id"].startswith("pg.foe."):
                item["hostile"] = True
            present.append(item)
        result = {"rev": s["revision"], "clock": clock(s["seconds"]), "scene": scope, "location": ctx.get("location"),
                  "obs": [o["body"] for o in ctx["observations"]], "present": present, "pc": vitals(db)}
        if s["waiting"]:
            prompt = db.execute("select prompt from scheduled where id=?", (s["waiting"],)).fetchone()
            result["decision"] = {"id": s["waiting"], "prompt": prompt[0]}
        journey = latest_journey(db)
        if journey and not journey.get("done"):
            result["journey"] = journey
        if dm:
            result["due"] = [{"id": r["id"], "in_h": round((r["due"] - s["seconds"]) / 3600, 1), "public": bool(r["visible"]),
                              "decision": bool(r["decision"])} for r in db.execute(
                "select id,due,visible,decision from scheduled where resolved=0 and id not glob 'production/*' order by due limit 5")]
            result["journal"] = [r[0] for r in db.execute(
                "select body from observation where scope='pg.journal' order by rev desc,id desc limit 6")][::-1]
        return result
    finally:
        db.close()


def stored(db, tx):
    row = db.execute("select request,result from transaction_log where id=?", (tx,)).fetchone()
    return (json.loads(row["request"]), json.loads(row["result"])) if row else None


def notices_of(outcomes):
    found = []
    for o in outcomes:
        if isinstance(o, dict):
            found += o.get("notices", [])
    return found


def hidden_pending(db):
    return {r["id"]: r["prompt"] for r in db.execute(
        "select id,prompt from scheduled where resolved=0 and visible=0 and decision=0 and id not glob 'production/*'")}


def fired_since(db, before):
    after = hidden_pending(db)
    return [{"id": i, "notice": text} for i, text in before.items() if i not in after]


def summarize(db, result, replayed=False):
    s = kernel.state(db)
    body = {"rev": result["revision"], "outcomes": result["outcomes"], "clock": clock(s["seconds"]), "pc": vitals(db)}
    if replayed:
        body["replayed"] = True
    n = notices_of(result["outcomes"])
    if n:
        body["notices"] = n
    if s["waiting"]:
        prompt = db.execute("select prompt from scheduled where id=?", (s["waiting"],)).fetchone()
        body["decision"] = {"id": s["waiting"], "prompt": prompt[0]}
    return body


SKILL_FOR = {"bladed": "Bladed Weapons", "blunt": "Blunt Weapons", "polearms": "Polearms", "archery": "Archery", "unarmed": "Unarmed"}


def ref1(ident):
    return {"id": ident, "version": 1}


def harm_for(db, a, weapon_props=()):
    target = characters.load(db, a["on"])
    dr = a["dr"] if "dr" in a else equipment.primary_armor(db, target)[1]
    pen = a.get("pen", 0)
    for prop in weapon_props:
        if prop.startswith("penetration-"):
            pen = max(pen, int(prop.rsplit("-", 1)[1]))
    return {"dr": dr, "penetration": pen, "susceptibility": a.get("susc", "ordinary"), "wound": a.get("wound", "acute"),
            "lethal": a.get("lethal", True), "injury_dc": a.get("dc", 15), "binary": "threshold"}


def expand_one(db, a):
    """Macro shorthand -> exact engine action. Anything without an `x` key passes through unchanged."""
    kind = a.get("x")
    if kind is None:
        return a
    pub = a.get("public", True)
    if kind == "atk":
        weapon = a.get("w")
        props, skill, attr = [], "Unarmed", "STR"
        if weapon:
            data = kernel.lookup(db, weapon, 1)["data"]
            props = data.get("properties", [])
            skill = SKILL_FOR[data["profile"]["skill"]]
            attr = "AGI" if skill == "Archery" or "finesse" in props else "STR"
        elif a.get("agi"):
            attr = "AGI"
        attr = a.get("attr", attr)
        out = {"op": "attack", "actor": a["by"], "target": a["on"], "reason": a.get("why", "attack"), "weapon": ref1(weapon) if weapon else None,
               "skill": a.get("skill", skill), "attribute": attr, "modifier": a.get("mod", 0), "advantage": a.get("adv", False),
               "disadvantage": a.get("dis", False), "harm": harm_for(db, a, props), "public": pub}
        for k_in, k_out in (("react", "reaction"), ("cover", "cover"), ("dist", "distance_m")):
            if k_in in a:
                out[k_out] = a[k_in]
        return out
    if kind == "cast":
        spell = kernel.lookup(db, a["sp"], 1)["data"]
        program = spell["program"]
        out = {"op": "cast", "actor": a["by"], "target": a.get("on", a["by"]), "spell": ref1(a["sp"]), "requirements": program["requirements"],
               "distance_m": a.get("dist", 0), "vitality": a.get("vit", False), "public": pub}
        if program["effect"]["op"] == "damage":
            out["harm"] = harm_for(db, {**a, "on": out["target"]})
        for k_in, k_out in (("overcast", "overcast"), ("mod", "modification")):
            if k_in in a:
                out[k_out] = a[k_in]
        return out
    if kind == "end":
        return {"op": "end_turn", "actor": a["by"], "public": pub}
    if kind == "check":
        return {"op": "character_check", "actor": a["by"], "attribute": a["attr"], "skill": a["skill"], "modifier": a.get("mod", 0),
                "dc": a["dc"], "stakes": a.get("why", "check"), "public": pub, **({"advantage": True} if a.get("adv") else {}),
                **({"disadvantage": True} if a.get("dis") else {})}
    if kind == "buy":
        lines = [{"lot": ln["lot"], "new_lot": ln.get("as", f"{a['by']}/{ln['lot']}"), "count": ln["n"]} for ln in a["lines"]]
        quote = commerce.invoice(db, a["by"], a["from"], lines)[2]
        return {"op": "purchase_materials", "actor": a["by"], "seller": a["from"], "lines": lines,
                "accepted_copper": quote["settled_copper"], "public": pub}
    if kind == "end_fight":
        return {"op": "end_battle", "actor": a["by"], "resolution": a.get("res", "victory"), "reason": a.get("why", "ended"), "public": pub}
    if kind == "start_fight":
        return {"op": "start_battle", "actors": a["who"], "public": pub}
    raise ValueError(f"unknown macro x={kind}")


def digest(obj):
    return hashlib.sha256(kernel.encode(obj).encode()).hexdigest()[:16]


def cmd_act(args):
    if len(args) != 2:
        fail("usage: act ID ACTIONS_JSON")
    tx, compact = args[0], parse_json(args[1])
    if not isinstance(compact, list):
        fail("ACTIONS must be a JSON array")
    db = conn()
    try:
        old = stored(db, tx)
        if old:
            seen = [r for r in read_diag() if r.get("id") == tx and r.get("ok") and "h" in r]
            if seen and seen[0]["h"] != digest(compact):
                fail("id already used for a different request; choose a new id")
            if not seen and [a for a in compact if "x" not in a] and old[0]["actions"] != compact:
                fail("id already used for a different request; choose a new id")
            return summarize(db, old[1], True)
        actions = [expand_one(db, a) for a in compact]
        rev = kernel.state(db)["revision"]
        hidden = hidden_pending(db)
        result = kernel.transact(db, {"id": tx, "expected_revision": rev, "actions": actions}, dm=True)
        LAST["h"] = digest(compact)
        body = summarize(db, result)
        fired = fired_since(db, hidden)
        if fired:
            body["dm_fired"] = fired
        return body
    finally:
        db.close()


LAST = {}


def read_diag():
    if not DIAG.exists():
        return []
    return [json.loads(line) for line in DIAG.read_text().splitlines() if line.strip()]


def latest_journey(db):
    row = db.execute("select body from observation where scope='pg.journey' order by rev desc,id desc limit 1").fetchone()
    return json.loads(row[0]) if row else None


def resolve_place(db, text):
    rows = [r[0] for r in db.execute("select id from head join content using(id,version) where kind='place'")]
    if text in rows:
        return text
    key = text.lower().replace(" ", "_")
    hits = [r for r in rows if key == r.rsplit(".", 1)[-1] or key in r.rsplit(".", 1)[-1].split("_")
            or r.rsplit(".", 1)[-1].startswith(key)]
    if len(hits) != 1:
        fail(f"place '{text}' is not unique or unknown; choose from {sorted(rows)}")
    return hits[0]


def pg_transaction(db, tx, request, work):
    """Same bookkeeping as kernel.transact, for the one harness edit the engine has no operation for."""
    payload = kernel.encode(request)
    db.execute("begin immediate")
    try:
        old = db.execute("select request,result from transaction_log where id=?", (tx,)).fetchone()
        if old:
            kernel.require(old["request"] == payload, "conflicting retry")
            db.commit()
            return json.loads(old["result"])
        s = kernel.state(db)
        kernel.require(s["mode"] == "synthetic" and not s["waiting"] and request["expected_revision"] == s["revision"], "state changed")
        rev = s["revision"] + 1
        result = {"revision": rev, "outcomes": work(rev)}
        db.execute("insert into transaction_log values(?,?,?,?)", (tx, rev, payload, kernel.encode(result)))
        db.execute("update state set revision=?", (rev,))
        db.commit()
        return result
    except BaseException:
        db.rollback()
        raise


def cmd_travel(args):
    db = conn()
    try:
        journey = latest_journey(db)
        mode = "walk"
        if args and args[-1] in MODE_FACTOR:
            mode = args.pop()
        state = kernel.state(db)
        if state["waiting"]:
            fail("answer the pending decision first (act with an answer op)")
        if args:
            dest = resolve_place(db, args[0])
            routes = [{"id": r["id"], "version": r["version"]} for r in
                      db.execute("select id,version from head join content using(id,version) where kind='route'")]
            plan = geography.preview(db, {"routes": routes, "mode": mode, "from": state["scene"], "to": dest})
            if plan["distance_m"] is None:
                fail(f"no {mode} route from {state['scene']} to {dest}")
            journey = {"dest": dest, "remaining_s": max(1, int(plan["distance_m"] * WALK_S_PER_M * MODE_FACTOR[mode])),
                       "route": plan["route"], "distance_m": plan["distance_m"], "mode": mode}
        elif not journey or journey.get("done"):
            fail("usage: travel DEST [walk|cart]  (no interrupted journey to continue)")
        rev = state["revision"]
        tx = f"pg-travel-{rev}"
        request = {"id": tx, "expected_revision": rev, "pg": "travel", "journey": journey}
        report = {}
        hidden = hidden_pending(db)

        def work(new_rev):
            before = kernel.state(db)["seconds"]
            adv = kernel.advance(db, journey["remaining_s"])
            elapsed = adv["seconds"] - before
            report.update(elapsed_s=elapsed, notices=adv["notices"], clock=clock(adv["seconds"]))
            if adv["decision_required"]:
                paused = dict(journey, remaining_s=journey["remaining_s"] - elapsed)
                db.execute("insert into observation values(?,?,?,?,?,?,?)", (f"pg.journey.{new_rev}", "pg.journey",
                           json.dumps(paused), "pg", "firsthand", 0, new_rev))
                report.update(interrupted=True, remaining_s=paused["remaining_s"], decision=kernel.state(db)["waiting"])
                return [{"interrupted": True}]
            kernel.act(db, {"op": "enter", "place": journey["dest"]}, tx, 0, new_rev, secrets.SystemRandom())
            pc = characters.load(db, PC)
            pc["place"] = {"id": journey["dest"], "version": 1}
            encounter.save(db, PC, pc)
            db.execute("insert into observation values(?,?,?,?,?,?,?)", (f"pg.journey.{new_rev}", "pg.journey",
                       json.dumps({"done": True, "arrived": journey["dest"]}), "pg", "firsthand", 0, new_rev))
            report.update(arrived=journey["dest"], distance_m=journey["distance_m"], route=journey["route"])
            return [{"arrived": journey["dest"]}]

        pg_transaction(db, tx, request, work)
        fired = fired_since(db, hidden)
        if fired:
            report["dm_fired"] = fired
        return report or {"replayed": True}
    finally:
        db.close()


def cmd_note(args):
    text = " ".join(args).strip()
    if not text:
        fail("usage: note TEXT")
    db = conn()
    try:
        rev = kernel.state(db)["revision"]
        tx = "pg-note-" + hashlib.sha256(f"{rev}:{text}".encode()).hexdigest()[:10]
        res = kernel.transact(db, {"id": tx, "expected_revision": rev, "actions": [
            {"op": "observe", "id": tx, "scope": "pg.journal", "body": text[:800], "source": "dm", "certainty": "firsthand", "public": False}]}, dm=True)
        return {"noted": True, "rev": res["revision"]}
    finally:
        db.close()


# ---- read-only ---------------------------------------------------------------------------------

def cmd_sheet(args):
    ident = args[0] if args else PC
    db = conn(True)
    try:
        sh = characters.sheet(db, ident)
        dr = equipment.primary_armor(db, characters.load(db, ident))[1]
        inv = [{"id": g.get("lot", g["entry"]["id"]), "n": g.get("count", g.get("micros")), "at": g.get("location", "carried")}
               for g in sh["gear"]]
        return {"id": ident, "name": sh["profile"]["name"], "level": sh["level"], "xp": sh["xp"], "life": sh.get("life", "alive"),
                "res": {k: f"{sh['resources'][k]}/{sh['maxima'][k]}" for k in ("hp", "mp", "sp") if sh["maxima"][k] is not None},
                "cu": sh["copper"], "stats": sh["stats"], "eff": sh["effective"], "def": sh["physical_defense"], "dr": dr, "mr": sh["magical_resistance"],
                "pts": {"attr": sh["attribute_points"], "perk": sh["perk_points"]}, "load": sh["encumbrance"],
                "skills": {k: v["rank_range"][0] for k, v in sh["skills"].items()},
                "spells": [{"id": s["entry"]["id"], "mastery": s["mastery"]} for s in sh["spellbook"]],
                "perks": [p["id"] for p in sh["perks"]], "gear": inv, "conditions": sh["conditions"]}
    finally:
        db.close()


def cmd_q(args):
    if not args:
        fail("usage: q COMMAND ARGS")
    cmd, rest = args[0], args[1:]
    if cmd == "sheet-full":
        cmd = "sheet-full"
    elif cmd not in READ:
        fail(f"unknown read command {cmd}")
    db = conn(True)
    try:
        if cmd == "sheet-full":
            return characters.sheet(db, rest[0])
        if cmd == "status":
            return kernel.state(db)
        if cmd == "entry":
            return kernel.lookup(db, *([rest[0]] + ([int(rest[1])] if len(rest) > 1 else [])))
        if cmd == "inventory":
            return equipment.inventory(db, characters.load(db, rest[0]))
        if cmd == "concentration":
            return encounter.concentration_view(db, rest[0])
        if cmd == "cast-quote":
            return encounter.cast_quote(db, parse_json(rest[0]))
        if cmd == "material-quote":
            q = parse_json(rest[0])
            return commerce.invoice(db, q["buyer"], q["seller"], q["lines"])[2]
        if cmd == "respec-quote":
            q = parse_json(rest[0])
            return characters.respec_plan(db, characters.load(db, q["actor"]), q["plan"])
        if cmd == "route":
            return geography.preview(db, parse_json(rest[0]))
        if cmd == "audit":
            row = db.execute("select request,result from transaction_log where id=?", (rest[0],)).fetchone()
            kernel.require(row, "unknown action")
            return {"transaction": {k: json.loads(v) for k, v in dict(row).items()},
                    "dice": [{"slot": r[0], "terms": json.loads(r[1]), "result": json.loads(r[2])}
                             for r in db.execute("select slot,terms,result from dice where action=? order by slot", (rest[0],))]}
    finally:
        db.close()


def cmd_handoff(_):
    db = conn(True)
    try:
        s = kernel.state(db)
        journal = [r[0] for r in db.execute("select body from observation where scope='pg.journal' order by rev,id")]
        recent = []
        for r in db.execute("select id,revision,request from transaction_log where id not glob 'pg-build-*' order by revision desc limit 12"):
            req = json.loads(r["request"])
            recent.append({"id": r["id"], "rev": r["revision"], "ops": [a.get("op") for a in req.get("actions", [])] or [req.get("pg")]})
        npcs = []
        for row in db.execute("select id,document from actor where id glob 'pg.npc.*' or id glob 'pg.foe.*'"):
            a = json.loads(row["document"])
            r = a["resources"]
            npcs.append({"id": row["id"], "life": a.get("life", "alive"), "hp": r["hp"], "cu": a["copper"], "at": a["place"]["id"]})
        due = [{"id": r["id"], "in_h": round((r["due"] - s["seconds"]) / 3600, 1), "public": bool(r["visible"])}
               for r in db.execute("select id,due,visible from scheduled where resolved=0 and id not glob 'production/*' order by due limit 8")]
        journey = latest_journey(db)
        return {"rev": s["revision"], "save_uid": s["save_uid"], "clock": clock(s["seconds"]), "scene": s["scene"],
                "decision_waiting": s["waiting"], "journey": None if not journey or journey.get("done") else journey,
                "pc": cmd_sheet_inline(db), "npc_state": npcs, "upcoming": due, "journal": journal[-40:], "recent": recent,
                "how_to_continue": "Start the new thread with the bundle's INIT-PROMPT, run `pg.py resume <save.zip> <diagnostics.jsonl>`, then `pg.py look --dm`."}
    finally:
        db.close()


def cmd_sheet_inline(db):
    sh = characters.sheet(db, PC)
    return {"name": sh["profile"]["name"], "level": sh["level"], "xp": sh["xp"], "vitals": vitals(db),
            "spells": [f"{x['entry']['id']}:{x['mastery']}" for x in sh["spellbook"]], "perks": [p["id"] for p in sh["perks"]],
            "gear": [g.get("lot", g["entry"]["id"]) for g in sh["gear"]]}


def percentile(values, p):
    values = sorted(values)
    return values[min(len(values) - 1, int(round(p * (len(values) - 1))))] if values else None


def cmd_stats(args):
    gap = float(args[0]) if args else 8.0
    if not DIAG.exists():
        fail("no diagnostics yet")
    rows = [json.loads(line) for line in DIAG.read_text().splitlines() if line.strip()]
    calls = [r for r in rows if "cmd" in r]
    per = {}
    for r in calls:
        per.setdefault(r["cmd"], []).append(r)
    summary = {c: {"n": len(v), "engine_ms_median": percentile([x["ms"] for x in v], .5), "engine_ms_p95": percentile([x["ms"] for x in v], .95),
                   "out_bytes_median": percentile([x["out"] for x in v], .5), "errors": sum(not x["ok"] for x in v)} for c, v in per.items()}
    turns, current = [], []
    for r in calls:
        if current and r["t"] - current[-1]["t"] > gap * 1000:
            turns.append(current)
            current = []
        current.append(r)
    if current:
        turns.append(current)
    spans = [(t[-1]["t"] - t[0]["t"]) / 1000 for t in turns]
    gaps = [(turns[i + 1][0]["t"] - turns[i][-1]["t"]) / 1000 for i in range(len(turns) - 1)]
    return {"calls": len(calls), "errors": sum(not r["ok"] for r in calls), "commands": summary,
            "turns_estimated": len(turns), "gap_seconds_used": gap,
            "calls_per_turn_median": percentile([len(t) for t in turns], .5), "calls_per_turn_max": max((len(t) for t in turns), default=0),
            "engine_ms_per_turn_median": percentile([sum(x["ms"] for x in t) for t in turns], .5),
            "intra_turn_span_s_median": percentile(spans, .5),
            "between_turn_gap_s_median": percentile(gaps, .5), "between_turn_gap_s_p95": percentile(gaps, .95),
            "note": "between-turn gap = player typing + model generation; engine time is the ms columns. Tune gap_seconds to your pace."}


COMMANDS = {"start": cmd_start, "resume": cmd_resume, "look": cmd_look, "act": cmd_act, "travel": cmd_travel, "note": cmd_note,
            "sheet": cmd_sheet, "q": cmd_q, "save": cmd_save, "handoff": cmd_handoff, "stats": cmd_stats, "verify": cmd_verify}


def main(argv):
    if not argv or argv[0] in ("help", "-h", "--help"):
        out(HELP)
        return
    cmd, args = argv[0], argv[1:]
    if cmd not in COMMANDS:
        fail(f"unknown command {cmd}; run `help`")
    t0 = time.perf_counter()
    entry = {"t": now_ms(), "cmd": cmd, "in": sum(len(a) for a in args)}
    if cmd == "act" and args:
        entry["id"] = args[0]
    try:
        result = COMMANDS[cmd](args)
        text = kernel.encode(result)
        entry.update(ok=True, out=len(text), ms=round((time.perf_counter() - t0) * 1000, 2), **LAST)
        if DB.exists():
            try:
                db = kernel.connect(DB)
                entry["rev"] = kernel.state(db)["revision"]
                db.close()
            except Exception:  # diagnostics must never break play
                pass
        if cmd not in ("start", "resume"):
            log(entry)
        print(text)
    except SystemExit:
        entry.update(ok=False, out=0, ms=round((time.perf_counter() - t0) * 1000, 2), err="exit")
        log(entry)
        raise
    except Exception as exc:  # noqa: BLE001 - report every engine refusal as data
        entry.update(ok=False, out=0, ms=round((time.perf_counter() - t0) * 1000, 2), err=f"{type(exc).__name__}: {exc}")
        log(entry)
        fail(exc)


if __name__ == "__main__":
    main(sys.argv[1:])
