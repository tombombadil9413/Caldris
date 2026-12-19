"""Scoped DM records and separately authored, observed-only player projections."""
import json
from . import characters, encounter, kernel
from .resolution import boolean, fields, identifier, integer, label, require

DM_ACTIONS = {"persona", "remember", "relate", "social_request", "faction", "membership",
              "reputation", "local_case", "social_observation"}
PROFILE = {"name", "ancestry", "age", "background", "personality", "voice", "values", "motivations",
           "occupation", "capabilities", "routine", "secrets", "preferences", "boundaries", "commitments"}
DIMENSIONS = ("affection", "trust", "respect", "fear")
MAGNITUDES = {"minor": (0, 2), "meaningful": (3, 5), "significant": (6, 10),
              "major": (11, 20), "extraordinary": (21, 40), "transformative": (0, 200)}
RANKS = ("outsider", "associate", "initiate", "member", "senior", "officer", "leader", "former")
FAME = ("unknown", "local", "regional", "national", "international", "legendary")
FACTION = ("name", "leadership", "values", "territory", "resources", "entry", "divisions",
           "allies", "rivals", "objectives", "policies")
CASE_STATES = ("clear", "suspected", "investigation", "wanted", "charged", "convicted", "pardoned")


def standing(score):
    integer(score, -100, 100)
    for threshold, title in ((80, "revered"), (50, "esteemed"), (20, "respected"), (-19, "neutral"),
                             (-49, "disliked"), (-79, "hostile"), (-100, "despised")):
        if score >= threshold:
            return title


def person(db, key):
    row = db.execute("SELECT * FROM persona WHERE id=?", (identifier(key),)).fetchone()
    require(row, "unknown participant")
    return row


def validate_profile(profile):
    fields(profile, ("name",), PROFILE)
    for key, value in profile.items():
        if key == "age":
            integer(value)
        else:
            label(value, 4000)


def profile(db, a, rev):
    fields(a, ("op", "id", "profile"), ("sheet",))
    key = identifier(a["id"])
    old = db.execute("SELECT * FROM persona WHERE id=?", (key,)).fetchone()
    document = json.loads(old["profile"]) if old else {}
    require(isinstance(a["profile"], dict), "profile required")
    document.update(a["profile"])
    validate_profile(document)
    sheet = a.get("sheet", old["sheet"] if old else None)
    if sheet is not None:
        identifier(sheet)
    require(not old or not old["sheet"] or old["sheet"] == sheet, "identity already bound")
    db.execute("INSERT INTO persona VALUES(?,?,?,?) ON CONFLICT(id) DO UPDATE SET "
               "sheet=excluded.sheet,profile=excluded.profile,rev=excluded.rev",
               (key, sheet, kernel.encode(document), rev))


def validate_memory(db, observer, data):
    fields(data, ("participants", "fact", "certainty", "source", "significance", "consequences", "confidential"),
           ("from_observer", "from_event"))
    people = data["participants"]
    require(isinstance(people, list) and 0 < len(people) <= 64 and len(people) == len(set(people)), "invalid participants")
    for key in people:
        person(db, key)
    for key in ("fact", "source", "significance", "consequences"):
        label(data[key], 2000)
    boolean(data["confidential"])
    require(data["certainty"] in ("firsthand", "reported", "rumored", "inferred", "unknown"), "invalid certainty")
    if data["certainty"] == "firsthand":
        require(observer in people, "firsthand memory requires presence")
    if "from_observer" in data or "from_event" in data:
        require(data["certainty"] in ("reported", "rumored") and data["from_observer"] != observer, "invalid transmission")
        origin = db.execute("SELECT body FROM memory WHERE observer=? AND event=?",
                            (data["from_observer"], data["from_event"])).fetchone()
        require(origin and json.loads(origin[0])["certainty"] != "unknown", "missing source knowledge")


def validate_change(data):
    fields(data, ("magnitude", "delta", "reason", "kind"), ("stimulus",))
    label(data["reason"], 1000)
    require(data["kind"] in ("event", "gift", "compliment"), "unknown influence")
    if data["kind"] != "event":
        identifier(data["stimulus"])
    else:
        require("stimulus" not in data, "unexpected stimulus")
    require(data["magnitude"] in MAGNITUDES, "unknown significance")
    delta = data["delta"]
    require(isinstance(delta, dict) and delta and delta.keys() <= set(DIMENSIONS), "invalid dimensions")
    for value in delta.values():
        integer(abs(integer(value, -200, 200)), *MAGNITUDES[data["magnitude"]])


def apply_change(db, a):
    fields(a, ("op", "observer", "subject", "event", "change"))
    pair = (identifier(a["observer"]), identifier(a["subject"]))
    require(pair[0] != pair[1], "directed pair required")
    memory = db.execute("SELECT body FROM memory WHERE observer=? AND event=?", (pair[0], a["event"])).fetchone()
    require(memory and pair[1] in json.loads(memory[0])["participants"]
            and json.loads(memory[0])["certainty"] != "unknown", "missing relevant memory")
    data = a["change"]
    validate_change(data)
    row = db.execute("SELECT * FROM relationship WHERE observer=? AND subject=?", pair).fetchone()
    values = [(row[k] if row else 0) + data["delta"].get(k, 0) for k in DIMENSIONS]
    for key, value in zip(DIMENSIONS, values):
        integer(value, 0 if key == "fear" else -100, 100)
    db.execute("INSERT INTO relationship VALUES(?,?,?,?,?,?) ON CONFLICT(observer,subject) DO UPDATE SET "
               "affection=excluded.affection,trust=excluded.trust,respect=excluded.respect,fear=excluded.fear", (*pair, *values))
    db.execute("INSERT INTO influence VALUES(?,?,?,?,?)", (*pair, a["event"], data.get("stimulus"), kernel.encode(data)))


def request(db, a, aid, slot, rev, rng):
    fields(a, ("op", "actor", "target", "feasibility", "reason", "public"), ("check",))
    target = person(db, a["target"])
    require(target["sheet"] != a["actor"], "distinct participants required")
    encounter.living(characters.load(db, a["actor"]), True)
    label(a["reason"])
    public = boolean(a["public"])
    feasibility = a["feasibility"]
    require(feasibility in ("acceptable", "negotiable", "unacceptable"), "unknown feasibility")
    if feasibility != "negotiable":
        require("check" not in a, "no roll for settled requests")
        return {"accepted": feasibility == "acceptable"} if public else {"concealed": True}
    terms = a["check"]
    fields(terms, ("skill", "dc", "modifier", "stakes"), ("attribute", "advantage", "disadvantage", "roll_visibility"))
    attribute = terms.get("attribute", "INT" if terms["skill"] == "Investigation" else "CHA")
    check = dict(terms, op="character_check", attribute=attribute, actor=a["actor"], public=public)
    return kernel.act(db, check, aid, slot, rev, rng, dm=True)


def validate_faction(data):
    fields(data, FACTION)
    for value in data.values():
        label(value, 2000)


def validate_reputation(db, kind, scope, score, fame, basis):
    identifier(scope)
    require(kind in ("regional", "faction", "professional") and fame in FAME, "invalid reputation")
    if kind == "faction":
        require(db.execute("SELECT 1 FROM faction_state WHERE id=?", (scope,)).fetchone(), "unknown faction")
    if kind == "professional":
        label(score)
    else:
        standing(score)
    label(basis, 1000)


def validate_case(db, data):
    fields(data, ("status", "law", "evidence", "witnesses", "enforcement", "consequences"))
    require(data["status"] in CASE_STATES and isinstance(data["witnesses"], list), "invalid case")
    for witness in data["witnesses"]:
        person(db, witness)
    for key in ("law", "evidence", "enforcement", "consequences"):
        label(data[key], 2000)


def validate_observation(kind, display, observed):
    require(kind in ("relationship", "membership", "regional", "faction", "professional", "case"), "unknown observation")
    label(display)
    label(observed, 800)
    if kind == "relationship":
        require(not any(ch.isdigit() for ch in display), "qualitative description required")
    if kind in ("faction", "regional"):
        require(display in {standing(n) for n in (-100, -79, -49, -19, 20, 50, 80)}, "qualitative standing only")


def dispatch(db, a, aid, slot, rev, rng):
    op = a["op"]
    if op == "persona":
        profile(db, a, rev)
    elif op == "social_request":
        return request(db, a, aid, slot, rev, rng)
    elif op in ("remember", "relate"):
        observer = identifier(a["observer"])
        if op == "remember":
            fields(a, ("op", "observer", "event", "memory"))
            validate_memory(db, observer, a["memory"])
            db.execute("INSERT INTO memory VALUES(?,?,?,?)",
                       (observer, identifier(a["event"]), kernel.state(db)["seconds"], kernel.encode(a["memory"])))
        else:
            apply_change(db, a)
        db.execute("UPDATE persona SET rev=? WHERE id=?", (rev, observer))
    elif op == "faction":
        fields(a, ("op", "id", "profile"))
        validate_faction(a["profile"])
        db.execute("INSERT INTO faction_state VALUES(?,?) ON CONFLICT(id) DO UPDATE SET profile=excluded.profile",
                   (identifier(a["id"]), kernel.encode(a["profile"])))
    elif op == "membership":
        fields(a, ("op", "faction", "member", "rank", "title", "basis", "voluntary"))
        require(a["rank"] in RANKS and boolean(a["voluntary"]), "voluntary membership required")
        db.execute("INSERT INTO membership VALUES(?,?,?,?,?) ON CONFLICT(member,faction) DO UPDATE SET "
                   "rank=excluded.rank,title=excluded.title,basis=excluded.basis",
                   (identifier(a["faction"]), identifier(a["member"]), a["rank"], label(a["title"]), label(a["basis"])))
    elif op == "reputation":
        fields(a, ("op", "subject", "kind", "scope", "standing", "fame", "basis"))
        validate_reputation(db, a["kind"], a["scope"], a["standing"], a["fame"], a["basis"])
        db.execute("INSERT INTO reputation VALUES(?,?,?,?,?,?) ON CONFLICT(subject,kind,scope) DO UPDATE SET "
                   "standing=excluded.standing,fame=excluded.fame,basis=excluded.basis",
                   (identifier(a["subject"]), a["kind"], a["scope"], kernel.encode(a["standing"]), a["fame"], a["basis"]))
    elif op == "local_case":
        fields(a, ("op", "jurisdiction", "id", "subject", "details"))
        validate_case(db, a["details"])
        changed = db.execute("INSERT INTO local_case VALUES(?,?,?,?) ON CONFLICT(jurisdiction,id) DO UPDATE SET "
                             "details=excluded.details WHERE subject=excluded.subject",
                             (identifier(a["jurisdiction"]), identifier(a["id"]), identifier(a["subject"]), kernel.encode(a["details"])))
        require(changed.rowcount, "case subject changed")
    elif op == "social_observation":
        fields(a, ("op", "viewer", "id", "kind", "display", "observed"))
        validate_observation(a["kind"], a["display"], a["observed"])
        db.execute("INSERT INTO social_observation VALUES(?,?,?,?,?,?) ON CONFLICT(viewer,id) DO UPDATE SET "
                   "kind=excluded.kind,display=excluded.display,observed=excluded.observed,rev=excluded.rev",
                   (identifier(a["viewer"]), identifier(a["id"]), a["kind"], a["display"], a["observed"], rev))
    return {"concealed": True}


def relationships(db, viewer, offset=0):
    rows = db.execute("SELECT kind,display,observed FROM social_observation WHERE viewer=? "
                      "ORDER BY rev DESC,id LIMIT 21 OFFSET ?", (identifier(viewer), integer(offset))).fetchall()
    return dict(observations=[dict(r) for r in rows[:20]], next=offset + 20 if len(rows) > 20 else None)


def reputation_view(db, subject, kind, scope):
    row = db.execute("SELECT standing,fame,basis FROM reputation WHERE subject=? AND kind=? AND scope=?",
                     (identifier(subject), kind, identifier(scope))).fetchone()
    if row is None:
        return None
    value = json.loads(row["standing"])
    return dict(standing=value, description=value if kind == "professional" else standing(value),
                fame=row["fame"], basis=row["basis"])


def dm_context(db, q):
    if "faction" in q:
        fields(q, ("faction",), ("member",))
        key = identifier(q["faction"])
        row = db.execute("SELECT profile FROM faction_state WHERE id=?", (key,)).fetchone()
        require(row, "unknown faction")
        result = dict(profile=json.loads(row[0]))
        if "member" in q:
            member = identifier(q["member"])
            membership = db.execute("SELECT rank,title,basis FROM membership WHERE member=? AND faction=?", (member, key)).fetchone()
            result["membership"] = dict(membership) if membership else None
            result["standing"] = reputation_view(db, member, "faction", key)
        return result
    if "jurisdiction" in q:
        fields(q, ("jurisdiction", "case"))
        row = db.execute("SELECT subject,details FROM local_case WHERE jurisdiction=? AND id=?",
                         (identifier(q["jurisdiction"]), identifier(q["case"]))).fetchone()
        return dict(subject=row[0], details=json.loads(row[1])) if row else {"case": None}
    if "scope" in q:
        fields(q, ("subject", "kind", "scope"))
        return {"reputation": reputation_view(db, q["subject"], q["kind"], q["scope"])}
    fields(q, ("observer",), ("subject", "cached", "event"))
    observer = identifier(q["observer"])
    row = person(db, observer)
    token = [kernel.state(db)["save_uid"], observer, row["rev"], q.get("subject"), q.get("event")]
    if q.get("cached") == token:
        return {"cache": token, "unchanged": True}
    result = dict(cache=token, profile=json.loads(row["profile"]), sheet=row["sheet"])
    if "subject" in q:
        relation = db.execute("SELECT * FROM relationship WHERE observer=? AND subject=?",
                              (observer, identifier(q["subject"]))).fetchone()
        result["relationship"] = dict(relation) if relation else None
    if "event" in q:
        memory = db.execute("SELECT body FROM memory WHERE observer=? AND event=?", (observer, identifier(q["event"]))).fetchone()
        result["memory"] = json.loads(memory[0]) if memory else None
    else:
        result["recent"] = [r[0] for r in db.execute("SELECT event FROM memory WHERE observer=? ORDER BY at DESC,event LIMIT 5",
                                                     (observer,))]
    return result


def audit(db):
    state = kernel.state(db)
    for row in db.execute("SELECT * FROM persona"):
        identifier(row["id"])
        integer(row["rev"], 1, state["revision"])
        validate_profile(json.loads(row["profile"]))
    for row in db.execute("SELECT * FROM memory"):
        integer(row["at"], 0, state["seconds"])
        identifier(row["event"])
        validate_memory(db, row["observer"], json.loads(row["body"]))
    totals = {}
    for row in db.execute("SELECT * FROM influence"):
        data = json.loads(row["change"])
        validate_change(data)
        require(data.get("stimulus") == row["stimulus"], "inconsistent stimulus")
        memory = json.loads(db.execute("SELECT body FROM memory WHERE observer=? AND event=?",
                                       (row["observer"], row["event"])).fetchone()[0])
        require(row["subject"] in memory["participants"] and memory["certainty"] != "unknown", "invalid influence source")
        pair = (row["observer"], row["subject"])
        values = totals.setdefault(pair, dict.fromkeys(DIMENSIONS, 0))
        for key, delta in data["delta"].items():
            values[key] += delta
    for row in db.execute("SELECT * FROM relationship"):
        values = totals.pop((row["observer"], row["subject"]), None)
        require(values and all(row[k] == values[k] for k in DIMENSIONS), "unexplained relationship")
        for key in DIMENSIONS:
            integer(row[key], 0 if key == "fear" else -100, 100)
    for row in db.execute("SELECT * FROM faction_state"):
        validate_faction(json.loads(row["profile"]))
    for row in db.execute("SELECT * FROM membership"):
        require(row["rank"] in RANKS, "invalid membership")
        label(row["basis"])
        label(row["title"])
    for row in db.execute("SELECT * FROM reputation"):
        validate_reputation(db, row["kind"], row["scope"], json.loads(row["standing"]), row["fame"], row["basis"])
    for row in db.execute("SELECT * FROM local_case"):
        validate_case(db, json.loads(row["details"]))
    for row in db.execute("SELECT * FROM social_observation"):
        integer(row["rev"], 1, state["revision"])
        validate_observation(row["kind"], row["display"], row["observed"])
