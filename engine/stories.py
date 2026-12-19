"""Indexed authored developments. Only explicit observations enter a journal."""
import hashlib
import json
from . import atlas, kernel, world, characters
from .resolution import fields, label, integer, require

PREFIX = "world/"
ACTIONS = {"introduce","locate_fixture","travel","discover","journal_entry","story","deadline","milestone","local_change"}
STATES = ("dormant","discovered","active","developing","resolved")


def event_id(aid, slot):
    return PREFIX + hashlib.sha256(kernel.encode([aid,slot]).encode()).hexdigest()


def log(db, item, kind, detail):
    db.execute("INSERT INTO chronicle VALUES(NULL,?,?,?,?)",
               (kernel.state(db)["seconds"],item,kind,kernel.encode(detail)))


def arc(db,key):
    row = db.execute("SELECT * FROM arc WHERE id=?", (key,)).fetchone()
    require(row,"unknown story")
    return row


def resolve(db,key,ending,basis):
    data = world.item(db,key,"quest")
    row = arc(db,key)
    require(row["status"] != "resolved", "already resolved")
    result = next((x for x in data["endings"] if x["id"] == ending),None)
    require(result,"unknown ending")
    if row["event"]:
        db.execute("UPDATE scheduled SET resolved=1 WHERE id=?", (row["event"],))
    db.execute("UPDATE arc SET status='resolved',ending=?,event=NULL WHERE id=?", (ending,key))
    log(db,key,"resolved",dict(ending=ending,basis=basis))


def arm(db,key,event,condition=None):
    data = world.item(db,key,"quest")["deadline"]
    row = arc(db,key)
    require(not row["event"] and row["status"]!="resolved","deadline already committed")
    kind = data["kind"]
    now = kernel.state(db)["seconds"]
    if kind == "fixed":
        due = data["at"]
    elif kind == "immediate":
        due = now
    elif kind in ("conditional","flexible"):
        label(condition)
        due = now
    else:
        raise ValueError("no deadline")
    log(db,key,"deadline",dict(due=due,basis=condition))
    if due <= now:
        db.execute("UPDATE arc SET due=? WHERE id=?", (due,key))
        resolve(db,key,data["ending"],"deadline")
    else:
        db.execute("INSERT INTO scheduled VALUES(?,?,?,0,0,0)", (event,due,"Deadline"))
        db.execute("UPDATE arc SET event=?,due=? WHERE id=?", (event,due,key))


def transition(db,a,event):
    fields(a,("op","id","transition","basis"), ("ending","stage","participates"))
    key = a["id"]
    row = arc(db,key)
    status = row["status"]
    x = world.item(db,key,"quest")
    action = a["transition"]
    reason = label(a["basis"],2000)
    require(status != "resolved","closed story")
    require(("stage" in a)==(action=="develop") and ("ending" in a)==(action=="resolve") and
            ("participates" in a)==(action=="accept"),"inconsistent transition")
    if action == "discover":
        require(status == "dormant","already discovered")
        status = "discovered"
    elif action == "accept":
        require(status == "discovered" and a["participates"] is True, "participation required")
        for d in x["dependencies"]:
            require(arc(db,d["quest"])["ending"] == d["ending"], "prerequisite ending not reached")
        status = "active"
    elif action == "develop":
        require(a["stage"] in {s["id"] for s in x["developments"]},"unknown development")
        # Independent events can progress without enrolling or informing the player.
        if status in ("active","developing"):
            status = "developing"
    elif action == "resolve":
        resolve(db,key,a["ending"],reason)
        return
    else:
        raise ValueError("unknown transition")
    db.execute("UPDATE arc SET status=?,stage=? WHERE id=?", (status,a.get("stage",row["stage"]),key))
    log(db,key,action,a)
    if action == "accept" and not row["event"] and x["deadline"]["kind"] in ("fixed","immediate"):
        arm(db,key,event)


def dispatch(db,a,aid,slot):
    op = a["op"]
    event = event_id(aid,slot)
    now = kernel.state(db)["seconds"]
    if op == "travel":
        return atlas.travel(db,a,event)
    if op == "introduce":
        from . import social
        fields(a,("op","id"),("sheet",))
        key = a["id"]
        profile = world.item(db,key,"npc")
        require(not db.execute("SELECT 1 FROM persona WHERE id=?", (key,)).fetchone(),"already introduced")
        props = {k:v for k,v in profile.items() if k in social.PROFILE}
        if props["secrets"]:
            props["secrets"] = "\n".join(props["secrets"])
        else:
            del props["secrets"]
        social.profile(db,dict(op="persona",id=key,profile=props,sheet=a.get("sheet")),kernel.state(db)["revision"]+1)
    elif op == "locate_fixture":
        fields(a,("op","actor","place"))
        old = characters.load(db,a["actor"])["place"]["id"]
        require(not db.execute("SELECT 1 FROM canon WHERE id=?", (old,)).fetchone(),"already placed")
        atlas.locate(db,a["actor"],a["place"])
    elif op == "story":
        transition(db,a,event)
    elif op == "deadline":
        fields(a,("op","id"),("condition",))
        arm(db,a["id"],event,a.get("condition"))
    elif op == "discover":
        fields(a,("op","viewer","id","degree","basis"))
        label(a["basis"])
        atlas.discover(db,a["viewer"],a["id"],a["degree"])
    elif op == "journal_entry":
        fields(a,("op","viewer","id","observed","basis"), ("known_deadline","clue"))
        key = a["id"]
        x = world.item(db,key)
        label(a["basis"])
        due = None
        if "clue" in a:
            require(a["clue"] in {c["id"] for c in x.get("clues",[])}, "unknown clue")
        if "known_deadline" in a:
            due = integer(a["known_deadline"])
            require(due == arc(db,key)["due"], "unsupported deadline")
        db.execute("INSERT INTO journal VALUES(NULL,?,?,?,?,?)", (now,a["viewer"],key,label(a["observed"],2000),due))
    elif op == "local_change":
        fields(a,("op","id","feature","value","basis"), ("until",))
        key, feature = a["id"], label(a["feature"])
        label(a["basis"])
        if feature == "weather":
            world.item(db,key,"region")
            integer(a["value"],1,100)
            integer(a.get("until"),now+1)
        else:
            world.item(db,key)
            require("until" not in a,"persistent feature required")
            label(a["value"])
        db.execute("INSERT INTO local_state VALUES(?,?,?,?) ON CONFLICT(item,feature) DO UPDATE SET "
                   "value=excluded.value,until_at=excluded.until_at", (key,feature,str(a["value"]),a.get("until")))
        log(db,key,"change",a)
    else:
        fields(a,("op","id","basis"), ("prompt",))
        x = world.item(db,a["id"],"milestone")
        label(a["basis"])
        require(x["at"] >= now,"past milestone")
        if "prompt" in a:
            label(a["prompt"])
        db.execute("INSERT INTO scheduled VALUES(?,?,?,0,0,0)", (event,x["at"],"Independent development"))
        db.execute("INSERT INTO milestone VALUES(?,?,?)", (event,x["subject"],kernel.encode(a)))
    return {"concealed":True}


def due(db,event):
    row = db.execute("SELECT * FROM journey WHERE event=?", (event,)).fetchone()
    if row:
        actor = row["actor"]
        if characters.load(db,actor)["resources"]["hp"] > 0:
            atlas.locate(db,actor,row["destination"])
            log(db,row["destination"],"arrival",dict(actor=actor,route=row["route"]))
        db.execute("DELETE FROM journey WHERE event=?", (event,))
        return
    row = db.execute("SELECT id FROM arc WHERE event=?", (event,)).fetchone()
    if row:
        resolve(db,row[0],world.item(db,row[0])["deadline"]["ending"],"deadline")
        return
    row = db.execute("SELECT * FROM milestone WHERE event=?", (event,)).fetchone()
    require(row,"orphan world event")
    a = json.loads(row["data"])
    log(db,row["item"],"milestone",a)
    if "prompt" in a:
        db.execute("INSERT INTO scheduled VALUES(?,?,?,1,1,0)", (event+"/decision",kernel.state(db)["seconds"],a["prompt"]))


def journal(db,viewer,before=0,limit=20):
    return [dict(r) for r in db.execute("SELECT seq,at,observed,known_due FROM journal WHERE viewer=? AND seq<? "
                                        "ORDER BY seq DESC LIMIT ?", (viewer,integer(before) or 2**63-1,integer(limit,1,100)))]


def context(db,key):
    data = world.item(db,key)
    result = dict(record=data,history=[dict(r) for r in db.execute(
        "SELECT at,kind,detail FROM chronicle WHERE item=? ORDER BY seq DESC LIMIT 10",(key,))])
    row = db.execute("SELECT * FROM arc WHERE id=?", (key,)).fetchone()
    if row:
        result["progress"] = dict(row)
    result["scheduled"] = [dict(r) for r in db.execute(
        "SELECT s.due,m.data FROM milestone m JOIN scheduled s ON m.event=s.id WHERE m.item=? AND s.resolved=0 ORDER BY s.due LIMIT 10",(key,))]
    result["features"] = [dict(r) for r in db.execute(
        "SELECT feature,value,until_at FROM local_state WHERE item=? AND (until_at IS NULL OR until_at>?) LIMIT 30",
        (key,kernel.state(db)["seconds"]))]
    return result


def audit(db):
    now = kernel.state(db)["seconds"]
    active = {}
    for r in db.execute("SELECT * FROM local_state"):
        if r["feature"]=="weather":
            world.item(db,r["item"],"region")
            integer(int(r["value"]),1,100)
            integer(r["until_at"],1)
        else:
            label(r["value"])
            require(r["until_at"] is None,"unexpected feature expiry")
    for r in db.execute("SELECT * FROM chronicle"):
        integer(r["at"],0,now)
        require(r["kind"] in ("change","milestone","arrival","discover","accept","develop","resolved","deadline")
                and isinstance(json.loads(r["detail"]),dict),"unknown world event")
    require(db.execute("SELECT (SELECT count(*) FROM canon WHERE kind='quest')=(SELECT count(*) FROM arc)").fetchone()[0],
            "missing story state")
    for r in db.execute("SELECT * FROM arc"):
        x = world.item(db,r["id"],"quest")
        require(r["status"] in STATES and (r["status"]=="resolved")==bool(r["ending"]), "invalid quest state")
        require(not r["stage"] or r["stage"] in {s["id"] for s in x["developments"]}, "invalid story stage")
        require(not r["ending"] or r["ending"] in {e["id"] for e in x["endings"]}, "invalid conclusion")
        require(bool(r["event"]) == (r["due"] is not None and not r["ending"]), "deadline link missing")
        if r["status"] in ("active","developing"):
            for dep in x["dependencies"]:
                require(arc(db,dep["quest"])["ending"]==dep["ending"],"unmet prerequisite")
        if r["ending"]:
            last = db.execute("SELECT detail FROM chronicle WHERE item=? AND kind='resolved' ORDER BY seq DESC LIMIT 1",
                              (r["id"],)).fetchone()
            require(last and json.loads(last[0])["ending"]==r["ending"],"ending history mismatch")
        if r["event"]:
            require(r["due"] == x["deadline"].get("at"), "deadline mismatch")
            active[r["event"]] = r["due"]
    for r in db.execute("SELECT * FROM journey"):
        origin = characters.load(db,r["actor"])["place"]["id"]
        require(db.execute("SELECT 1 FROM edge WHERE origin=? AND route=? AND destination=?",
                           (origin,r["route"],r["destination"])).fetchone() and
                r["mode"] in world.item(db,r["route"])["modes"], "invalid journey")
        active[r["event"]] = r["due"]
    for r in db.execute("SELECT m.*,s.due,s.resolved FROM milestone m JOIN scheduled s ON s.id=m.event"):
        x = world.item(db,json.loads(r["data"])["id"],"milestone")
        require(x["at"]==r["due"] and x["subject"]==r["item"], "invalid milestone")
        if not r["resolved"]:
            active[r["event"]] = r["due"]
    for r in db.execute("SELECT * FROM scheduled WHERE id GLOB 'world/*' AND resolved=0 AND decision=0"):
        require(active.pop(r["id"],None)==r["due"]>=now and not r["visible"],"invalid world queue")
    require(not active,"missing world event")
    for r in db.execute("SELECT * FROM journal"):
        label(r["observed"],2000)
        integer(r["at"],0,now)
        if r["known_due"] is not None:
            require(r["known_due"] == arc(db,r["item"])["due"],"unsupported journal deadline")
    require(not db.execute("SELECT 1 FROM discovery WHERE degree NOT BETWEEN 1 AND 5").fetchone(),"unknown discovery")
