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


def known(db, key):
    """The subject of a social record. A player character has one only after the DM's persona action."""
    require(db.execute("SELECT 1 FROM persona WHERE id=?", (identifier(key),)).fetchone(),
            "no social record for this person: introduce the NPC, or give the character one with persona (id, sheet, profile)")
    return key


def validate_profile(profile):
    fields(profile, ("name",), PROFILE)
    for key, value in profile.items():
        if value is None and key!="name":
            continue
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
        db.execute("DELETE FROM attendance WHERE person=?",(key,))
    require(not old or not old["sheet"] or old["sheet"] == sheet, "identity already bound")
    db.execute("INSERT INTO persona VALUES(?,?,?,?) ON CONFLICT(id) DO UPDATE SET "
               "sheet=excluded.sheet,profile=excluded.profile,rev=excluded.rev",
               (key, sheet, kernel.encode(document), rev))


def validate_memory(db, observer, data, *, legacy=False):
    fields(data, ("participants", "fact", "certainty", "source", "significance", "consequences", "confidential"),
           ("from_observer", "from_event", "from_canon", "transmission"))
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
    if not legacy and data["certainty"] in ("reported","rumored"):
        require("transmission" in data, "record source and transmission")
    if {"from_observer","from_event","from_canon","transmission"} & data.keys():
        require(data["certainty"] in ("reported","rumored"),"invalid transmission")
        if "from_canon" in data:
            pin=data["from_canon"]
            fields(pin,("id","version","index"))
            require(not {"from_observer","from_event"} & data.keys() and pin["id"]!=observer,"ambiguous source")
            require(db.execute("SELECT 1 FROM npc_link WHERE person=?",(pin["id"],)).fetchone(),"unknown source")
            source=characters.record(db,dict(id=pin["id"],version=pin["version"]),{"npc"})
            fact=source["knowledge"][integer(pin["index"],0,len(source["knowledge"])-1)]
        else:
            require({"from_observer","from_event"}<=data.keys() and data["from_observer"]!=observer,"missing transmission source")
            origin=db.execute("SELECT body FROM memory WHERE observer=? AND event=?",
                              (data["from_observer"],data["from_event"])).fetchone()
            require(origin,"missing source knowledge")
            fact=json.loads(origin[0])
        require(fact["certainty"]!="unknown","missing source knowledge")
        if legacy and "transmission" not in data:
            return
        info = data.get("transmission")
        fields(info, ("mode","opportunity","source_fact"), ("distortion",))
        label(info["opportunity"], 1000)
        require(info["source_fact"] == fact["fact"], "unrelated source fact")
        if info["mode"] == "distorted":
            require(data["certainty"] == "rumored", "distortion must be declared rumor")
            label(info.get("distortion"))
        else:
            require(info["mode"] in ("quotation", "faithful_paraphrase") and "distortion" not in info,
                    "declare faithful paraphrase or distortion")
            if info["mode"] == "quotation":
                require(info["source_fact"] == data["fact"], "quotation differs from source")


def applied(data, prior):
    result = dict(prior)
    for key, intended in data["delta"].items():
        result[key] = max(0 if key == "fear" else -100, min(100, prior[key] + intended))
    return dict(data, prior=prior, result=result, applied={k:result[k]-prior[k] for k in data["delta"]})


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
    known(db, pair[1])
    memory = db.execute("SELECT body FROM memory WHERE observer=? AND event=?", (pair[0], a["event"])).fetchone()
    require(memory and pair[1] in json.loads(memory[0])["participants"]
            and json.loads(memory[0])["certainty"] != "unknown", "missing relevant memory")
    data = a["change"]
    validate_change(data)
    row = db.execute("SELECT * FROM relationship WHERE observer=? AND subject=?", pair).fetchone()
    data = applied(data, {k: row[k] if row else 0 for k in DIMENSIONS})
    values = [data["result"][k] for k in DIMENSIONS]
    db.execute("INSERT INTO relationship VALUES(?,?,?,?,?,?) ON CONFLICT(observer,subject) DO UPDATE SET "
               "affection=excluded.affection,trust=excluded.trust,respect=excluded.respect,fear=excluded.fear", (*pair, *values))
    db.execute("INSERT INTO influence VALUES(?,?,?,?,?)", (*pair, a["event"], data.get("stimulus"), kernel.encode(data)))
    db.execute("INSERT INTO influence_order VALUES(NULL,?,?,?)", (*pair, a["event"]))


def request(db, a, aid, slot, rev, rng):
    fields(a, ("op", "actor", "target", "feasibility", "reason", "public"), ("check", "channel", "opportunity", "conscious_exception"))
    target = person(db, a["target"])
    require(target["sheet"] != a["actor"], "distinct participants required")
    actor = characters.load(db, a["actor"])
    encounter.living(actor, True)
    channel = a.get("channel", "present")
    require(channel in ("present","messenger","correspondence","magic","other"), "impossible channel")
    if channel != "present":
        label(a.get("opportunity"))
    else:
        from . import atlas
        if target["sheet"]:
            atlas.together(db,[a["actor"],target["sheet"]])
        else:
            here=atlas.presence(db,a["actor"])
            require(here["kind"]=="place" and db.execute(
                "SELECT 1 FROM attendance WHERE person=? AND place=?",(a["target"],here["place"])).fetchone(),
                "unverified opportunity")
    if target["sheet"]:
        recipient = characters.load(db, target["sheet"])
        encounter.living(recipient)
        if recipient["resources"]["hp"] == 0:
            label(a.get("conscious_exception"))
            require(recipient["life"] == "stable", "communication impossible")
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


def faction_base(db,key):
    from . import world
    return world.item(db,key,"faction")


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
        if db.execute("SELECT 1 FROM canon WHERE id=?",(a["id"],)).fetchone():
            require(db.execute("SELECT 1 FROM npc_link WHERE person=?",(a["id"],)).fetchone(),"introduce canonical NPC first")
        profile(db, a, rev)
    elif op == "social_request":
        return request(db, a, aid, slot, rev, rng)
    elif op in ("remember", "relate"):
        observer = known(db, a["observer"])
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
        fields(a, ("op", "faction", "member", "rank", "title", "basis", "voluntary"), ("transition", "authority"))
        faction, member = identifier(a["faction"]), known(db, a["member"])
        if not db.execute("SELECT 1 FROM faction_state WHERE id=?",(faction,)).fetchone():
            source=faction_base(db,faction)
            db.execute("INSERT INTO faction_state VALUES(?,?)",(faction,kernel.encode(dict(canon=source["version"]))))
        rank = a["rank"]
        old = db.execute("SELECT rank FROM membership WHERE faction=? AND member=?", (faction, member)).fetchone()
        current = old and old[0] not in ("outsider", "former")
        action = a.get("transition", "join")
        voluntary = boolean(a["voluntary"])
        require(rank in RANKS and rank != "outsider" and ((action == "join") == (not current)), "invalid membership transition")
        require((action in ("leave","expel","dismiss")) == (rank == "former"), "invalid departure rank")
        require(action in ("join","leave","change") if voluntary else action in ("expel","dismiss","demote"),
                "invalid consent")
        authority = identifier(a.get("authority", member if voluntary else None))
        require(authority == (member if voluntary else faction), "unauthorized membership change")
        if action == "demote":
            require(RANKS.index(rank) < RANKS.index(old[0]), "invalid demotion")
        values = (rank, label(a["title"]), label(a["basis"]))
        db.execute("INSERT INTO membership VALUES(?,?,?,?,?) ON CONFLICT(member,faction) DO UPDATE SET "
                   "rank=excluded.rank,title=excluded.title,basis=excluded.basis", (faction, member, *values))
        db.execute("INSERT INTO membership_log VALUES(NULL,?,?,?,?,?,?,?,?)",
                   (faction, member, kernel.state(db)["seconds"], action, *values, authority))
    elif op == "reputation":
        fields(a, ("op", "subject", "kind", "scope", "standing", "fame", "basis"))
        validate_reputation(db, a["kind"], a["scope"], a["standing"], a["fame"], a["basis"])
        db.execute("INSERT INTO reputation VALUES(?,?,?,?,?,?) ON CONFLICT(subject,kind,scope) DO UPDATE SET "
                   "standing=excluded.standing,fame=excluded.fame,basis=excluded.basis",
                   (known(db, a["subject"]), a["kind"], a["scope"], kernel.encode(a["standing"]), a["fame"], a["basis"]))
    elif op == "local_case":
        fields(a, ("op", "jurisdiction", "id", "subject", "details"))
        validate_case(db, a["details"])
        changed = db.execute("INSERT INTO local_case VALUES(?,?,?,?) ON CONFLICT(jurisdiction,id) DO UPDATE SET "
                             "details=excluded.details WHERE subject=excluded.subject",
                             (identifier(a["jurisdiction"]), identifier(a["id"]), known(db, a["subject"]), kernel.encode(a["details"])))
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
        base=json.loads(row[0]) if row else None
        result=dict(profile=base if base and "canon" not in base else faction_base(db,key))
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
    from . import atlas,scope,stories,world
    result=dict(profile={},sheet=row["sheet"])
    if db.execute("SELECT 1 FROM npc_link WHERE person=?",(observer,)).fetchone():
        x=world.item(db,observer,"npc")
        result["profile"]={k:v for k,v in x.items() if k in PROFILE}
        result["profile"]["secrets"]="\n".join(x["secrets"])
        result["home"]=x["home"]
        result["beliefs"]=[dict(b,audience=observer,pin=dict(id=observer,version=x["version"],index=i))
                           for i,b in enumerate(x["knowledge"][:8])]
        result["omitted"]=[k for k in ("knowledge","relationships","factions") if len(x[k])>8]
        result["ties"]=x["relationships"][:8]
        result["affiliations"]=x["factions"][:8]
        result["agenda"]=stories.context(db,observer)["scheduled"]
    result["profile"].update(json.loads(row["profile"]))
    if row["sheet"]:
        result["presence"]=atlas.presence(db,row["sheet"])
    else:
        present=db.execute("SELECT place FROM attendance WHERE person=?",(observer,)).fetchone()
        result["presence"]=dict(kind="place",place=present[0]) if present else None
    result["memberships"]=[dict(r) for r in db.execute(
        "SELECT faction,rank,title,basis FROM membership WHERE member=? ORDER BY faction LIMIT 8",(observer,))]
    if "affiliations" in result:
        result["affiliations"]=[k for k in result["affiliations"] if not db.execute(
            "SELECT 1 FROM membership WHERE member=? AND faction=?",(observer,k)).fetchone()]
    if "subject" in q:
        relation = db.execute("SELECT * FROM relationship WHERE observer=? AND subject=?",
                              (observer, identifier(q["subject"]))).fetchone()
        result["relationship"] = dict(relation) if relation else None
    if "event" in q:
        memory = db.execute("SELECT body FROM memory WHERE observer=? AND event=?", (observer, identifier(q["event"]))).fetchone()
        result["memory"] = json.loads(memory[0]) if memory else None
    else:
        result["recent"] = [dict(event=r[0], at=r[1], fact=r[2], certainty=r[3],truncated=bool(r[4])) for r in db.execute(
            "SELECT event,at,substr(json_extract(body,'$.fact'),1,160),json_extract(body,'$.certainty'),length(json_extract(body,'$.fact'))>160 "
            "FROM memory WHERE observer=? ORDER BY rowid DESC LIMIT 5", (observer,))]
    stamp=scope.token(db,"dm",observer,[row["rev"],q.get("subject"),q.get("event")],result)
    return dict(cache=stamp,**({"unchanged":True} if q.get("cached")==stamp else result))


def audit(db, migrate=False):
    modern = db.execute("PRAGMA user_version").fetchone()[0] >= 7
    state = kernel.state(db)
    for row in db.execute("SELECT * FROM persona"):
        identifier(row["id"])
        integer(row["rev"], 1, state["revision"])
        validate_profile(json.loads(row["profile"]))
    for row in db.execute("SELECT rowid,* FROM memory"):
        integer(row["at"], 0, state["seconds"])
        identifier(row["event"])
        data = json.loads(row["body"])
        if "from_observer" in data:
            require(db.execute("SELECT 1 FROM memory WHERE observer=? AND event=? AND rowid<? AND at<=?",
                               (data["from_observer"],data["from_event"],row["rowid"],row["at"])).fetchone(),
                    "memory predates source")
        validate_memory(db, row["observer"], json.loads(row["body"]), legacy=not modern or migrate or
                        db.execute("SELECT 1 FROM legacy_memory WHERE observer=? AND event=? AND body=?",
                                   (row["observer"], row["event"], row["body"])).fetchone())
    totals = {}
    query = "SELECT * FROM influence ORDER BY rowid"
    if modern and not migrate:
        query = "SELECT * FROM influence_order JOIN influence USING(observer,subject,event) ORDER BY seq"
        require(db.execute("SELECT (SELECT count(*) FROM influence_order)=(SELECT count(*) FROM influence)").fetchone()[0],
                "missing influence order")
    for row in db.execute(query):
        data = json.loads(row["change"])
        original = data
        if modern and not migrate:
            data = {k:v for k,v in data.items() if k not in ("applied","prior","result")}
        validate_change(data)
        require(data.get("stimulus") == row["stimulus"], "inconsistent stimulus")
        memory = json.loads(db.execute("SELECT body FROM memory WHERE observer=? AND event=?",
                                       (row["observer"], row["event"])).fetchone()[0])
        require(row["subject"] in memory["participants"] and memory["certainty"] != "unknown", "invalid influence source")
        pair = (row["observer"], row["subject"])
        values = totals.setdefault(pair, dict.fromkeys(DIMENSIONS, 0))
        change = applied(data, values)
        if migrate:
            args = (*pair, row["event"])
            db.execute("UPDATE influence SET change=? WHERE observer=? AND subject=? AND event=?", (kernel.encode(change), *args))
            db.execute("INSERT INTO influence_order VALUES(NULL,?,?,?)", args)
        elif modern:
            require(kernel.encode(original) == kernel.encode(change), "relationship ledger mismatch")
        else:
            require(change["applied"] == data["delta"], "invalid legacy relationship")
        totals[pair] = change["result"]
    for row in db.execute("SELECT * FROM relationship"):
        values = totals.pop((row["observer"], row["subject"]), None)
        require(values and all(row[k] == values[k] for k in DIMENSIONS), "unexplained relationship")
        for key in DIMENSIONS:
            integer(row[key], 0 if key == "fear" else -100, 100)
    for row in db.execute("SELECT * FROM faction_state"):
        profile_data=json.loads(row["profile"])
        if "canon" in profile_data:
            require(profile_data==dict(canon=faction_base(db,row["id"])["version"]),"invalid faction pin")
        else:
            validate_faction(profile_data)
    histories = {}
    if modern:
        for entry in db.execute("SELECT * FROM membership_log ORDER BY seq"):
            identifier(entry["authority"])
            histories[entry["member"], entry["faction"]] = tuple(entry[k] for k in ("rank","title","basis"))
    for row in db.execute("SELECT * FROM membership"):
        if modern:
            require(histories.pop((row["member"], row["faction"]), None) == tuple(row[2:]), "membership history mismatch")
        require(row["rank"] in RANKS, "invalid membership")
        label(row["basis"])
        label(row["title"])
    require(not histories, "missing membership")
    for row in db.execute("SELECT * FROM reputation"):
        validate_reputation(db, row["kind"], row["scope"], json.loads(row["standing"]), row["fame"], row["basis"])
    for row in db.execute("SELECT * FROM local_case"):
        validate_case(db, json.loads(row["details"]))
    for row in db.execute("SELECT * FROM social_observation"):
        integer(row["rev"], 1, state["revision"])
        validate_observation(row["kind"], row["display"], row["observed"])
