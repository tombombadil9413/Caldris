"""Explicit commitments, private adjudication and same-instant cash dependencies."""
import json
from collections import defaultdict
from . import kernel, accounts, liabilities, world, stories
from .resolution import fields, integer, label, require

ACTIONS={"settle_pending","trigger_milestone"}


def barrier(db,key,kind,scope,body):
    db.execute("INSERT INTO pending VALUES(?,?,?,?,?)",
               (key,kind,kernel.state(db)["seconds"],scope,kernel.encode(body)))


REVIEW_CLASSES=("informational","previously_applied","remediate")


def queue_legacy_review(db):
    """Durable review for migrated deliveries. Never applies, replays or re-times the old event."""
    added=0
    for r in db.execute("SELECT id,event,at FROM occurrence WHERE status='delivered' ORDER BY at,id").fetchall():
        key="migration/"+r["id"]
        if db.execute("SELECT 1 FROM pending WHERE id=? UNION ALL SELECT 1 FROM resolution_log WHERE id=?",(key,key)).fetchone():
            continue
        x=world.item(db,r["id"],"milestone")
        barrier(db,key,"migration",x["scope"],dict(id=r["id"],event=r["event"],delivered_at=r["at"]))
        added+=1
    return added


def cash_group(db,at,end):
    # Select only actual due contracts. One isolated series can still aggregate.
    due=list(db.execute("""SELECT o.*,coalesce(i.priority,p.priority) priority FROM obligation o LEFT JOIN priority_rule p
        ON p.contract=o.id LEFT JOIN instant_priority i ON i.contract=o.id AND i.at=o.due WHERE o.status='active' AND o.due=? ORDER BY o.id""",(at,)))
    require(due,"orphan settlement")
    if len(due)==1:
        accounts.settle_due(db,due[0]["event"],end)
        db.execute("UPDATE scheduled SET resolved=1 WHERE id=?",(due[0]["event"],))
        return True
    remaining=defaultdict(list)
    for row in due:
        remaining[row["debit"]].append(row)
    while remaining:
        progress=False
        blocked={}
        for payer,legs in list(remaining.items()):
            balance=int(accounts.account(db,payer)["balance"])
            available=liabilities.available(db,payer,balance,"account")
            if sum(int(r["amount"]) for r in legs)<=available:
                selected=legs[:]
            else:
                first=min((r["priority"] for r in legs if r["priority"] is not None),default=None)
                top=[r for r in legs if r["priority"]==first]
                if sum(int(r["amount"]) for r in top)>available:
                    blocked[payer]=(top,available)
                    continue
                selected=top
            for row in selected:
                accounts.settle_due(db,row["event"],at)
                db.execute("UPDATE scheduled SET resolved=1 WHERE id=?",(row["event"],))
                legs.remove(row)
            if not legs:
                del remaining[payer]
            progress=True
        if progress:
            continue
        # No further lawful receipt can be funded. Never net circular promises.
        for payer,(top,available) in blocked.items():
            if len(top)>1 and any(int(r["amount"])<=available for r in top):
                barrier(db,"funds/"+str(at)+"/"+payer,"priority",payer,
                        dict(contracts=[r["id"] for r in remaining[payer]],available=available))
                return False
        # An unfunded higher priority cannot block a smaller independent bill forever.
        # Process only when no transfer can fund another payer in the group.
        for payer,(top,_) in blocked.items():
            for row in top:
                accounts.settle_due(db,row["event"],at)
                db.execute("UPDATE scheduled SET resolved=1 WHERE id=?",(row["event"],))
                remaining[payer].remove(row)
            if not remaining[payer]:
                del remaining[payer]
    return True


def register(db,x,due,basis,prompt=None):
    now=kernel.state(db)["seconds"]
    key=x["id"]
    prior=db.execute("SELECT * FROM occurrence WHERE id=?",(key,)).fetchone()
    terms=dict(op="milestone",id=key,basis=label(basis))
    if prompt is not None:
        terms["prompt"]=label(prompt)
    if prior:
        require(json.loads(prior["terms"])==terms,"conflicting commitment")
        return
    past=x.get("past","reject")
    if due<now:
        require(past!="reject","past milestone")
        state="historical" if past=="historical" else "pending"
        db.execute("INSERT INTO occurrence VALUES(?,NULL,?,?,?,?)",
                   (key,due,state,now if state=="historical" else None,kernel.encode(terms)))
        if state=="pending":
            barrier(db,"past/"+key,"milestone",x["scope"],dict(id=key,effective=due))
        return
    event="world/event/"+key
    db.execute("INSERT INTO scheduled VALUES(?,?,?,0,0,0)",(event,due,"Independent development"))
    db.execute("INSERT INTO milestone VALUES(?,?,?)",(event,x["subject"],kernel.encode(terms)))
    db.execute("INSERT INTO appointment VALUES(?,?,?)",(x["subject"],due,event))
    db.execute("INSERT INTO occurrence VALUES(?,?,?,'armed',NULL,?)",(key,event,due,kernel.encode(terms)))


def initialize(db,pack):
    now=kernel.state(db)["seconds"]
    for x in pack["milestone"]:
        if x.get("trigger")=="absolute":
            register(db,x,x["at"],"absolute")
    for x in pack["quest"]:
        d=x["deadline"]
        if d.get("trigger")!="absolute":
            continue
        key=x["id"]
        arc=stories.arc(db,key)
        if arc["due"] is not None or arc["ending"]:
            continue
        if d["at"]<now:
            policy=d.get("past","reject")
            require(policy!="reject","past deadline")
            if policy=="adjudicate":
                barrier(db,"deadline/"+key,"deadline",None,dict(id=key,effective=d["at"]))
                continue
        stories.arm(db,key,"world/deadline/"+key)
    if not db.execute("SELECT 1 FROM pending LIMIT 1").fetchone() and db.execute(
            "SELECT 1 FROM scheduled WHERE resolved=0 AND due=? AND id GLOB 'world/event/*' LIMIT 1",(now,)).fetchone():
        # No elapsed time or actor simulation during import.
        barrier(db,"initialize/"+str(db.execute("SELECT max(revision) FROM edition").fetchone()[0]),
                "continuation",None,dict(at=now))


def next_event(db,event):
    """Resolve prerequisite chains without scanning unrelated or dormant events."""
    visited=set()
    while event.startswith("world/event/"):
        key=event[len("world/event/"):]
        require(key not in visited,"cyclic occurrence")
        visited.add(key)
        for dep in world.item(db,key,"milestone").get("after",[]):
            row=db.execute("SELECT status,event,at FROM occurrence WHERE id=?",(dep,)).fetchone()
            require(row and row["status"]!="pending","unsettled prerequisite")
            if row["status"]=="armed":
                require(row["at"]==kernel.state(db)["seconds"],"dependency order")
                event=row["event"]
                break
        else:
            break
    return event


def apply_feature(db,place,feature,value,basis):
    world.item(db,place,"place")
    require(label(feature)!="weather","weather needs expiry")
    db.execute("INSERT INTO local_state VALUES(?,?,?,NULL) ON CONFLICT(item,feature) DO UPDATE SET value=excluded.value",
               (place,feature,label(value,2000)))
    if feature=="access" and value=="closed":
        from . import atlas
        atlas.interrupt_site(db,place)
    stories.log(db,place,"change",dict(feature=feature,value=value,basis=basis))


def deliver(db,row):
    a=json.loads(row["data"])
    key=a["id"]
    x=world.item(db,key,"milestone")
    now=kernel.state(db)["seconds"]
    db.execute("DELETE FROM appointment WHERE event=?",(row["event"],))
    effect=x.get("effect",dict(kind="record"))
    private=effect["kind"]=="private"
    if private:
        barrier(db,row["event"],"milestone",x["scope"],dict(id=key,effective=now))
    elif effect["kind"]=="feature":
        apply_feature(db,x["scope"],effect["feature"],effect["value"],key)
    db.execute("UPDATE occurrence SET status=?,settled=? WHERE id=?",
               ("pending" if private else "settled",None if private else now,key))
    stories.log(db,x["subject"],"milestone",a)


def dispatch(db,a):
    from . import scope
    if a["op"]=="trigger_milestone":
        fields(a,("op","id","basis"))
        x=world.item(db,a["id"],"milestone")
        require(x.get("trigger")=="conditional","not a conditional trigger")
        for dep in x.get("after",[]):
            prior=db.execute("SELECT status,at FROM occurrence WHERE id=?",(dep,)).fetchone()
            require(prior and (prior["status"] in ("settled","historical") or prior["at"]<=max(kernel.state(db)["seconds"],x["at"])),"unmet prerequisite")
        register(db,x,max(kernel.state(db)["seconds"],x["at"]),a["basis"])
    else:
        fields(a,("op","id","guard","basis"),("order","effect","ending","classification","evidence","reviewer"))
        require(a["guard"]==scope.guard(db),"stale private choice")
        row=db.execute("SELECT * FROM pending WHERE id=?",(a["id"],)).fetchone()
        require(row,"no pending settlement")
        body=json.loads(row["body"])
        basis=label(a["basis"])
        now=kernel.state(db)["seconds"]
        choices=set(a)&{"order","effect","ending","classification","evidence","reviewer"}
        expected={"priority":{"order"},"deadline":{"ending"},"milestone":{"effect"},"continuation":set(),
                  "migration":{"classification","evidence","reviewer"}|({"effect"} if a.get("classification")=="remediate" else set())}
        require(choices==expected[row["kind"]],"inconsistent private decision")
        if row["kind"]=="priority":
            order=a.get("order")
            require(isinstance(order,list) and sorted(order)==sorted(body["contracts"]),"order all affected claims")
            fixed={r[0]:r[1] for r in db.execute(
                "SELECT o.id,p.priority FROM obligation o JOIN priority_rule p ON o.id=p.contract WHERE o.debit=? AND o.due=? AND o.status='active'",
                (row["scope"],now))}
            require(order==sorted(order,key=lambda k:fixed.get(k,2**63)),"cannot override contracted priorities")
            db.executemany("INSERT OR REPLACE INTO instant_priority VALUES(?,?,?)",((k,now,i) for i,k in enumerate(order)))
        elif row["kind"]=="continuation":
            require(body["at"]==now,"stale continuation")
        elif row["kind"]=="migration":
            # The occurrence keeps its delivered status and null settlement time. The review is a separate record.
            require(a["classification"] in REVIEW_CLASSES,"unknown review classification")
            label(a["evidence"],2000);label(a["reviewer"])
            if a["classification"]=="remediate":
                effect=a["effect"]
                fields(effect,("feature","value"))
                apply_feature(db,row["scope"],effect["feature"],effect["value"],basis)
        elif row["kind"]=="deadline":
            require(world.item(db,body["id"],"quest")["deadline"]["ending"]==a["ending"],"wrong deadline ending")
            stories.resolve(db,body["id"],a["ending"],basis)
            db.execute("UPDATE arc SET due=? WHERE id=?",(body["effective"],body["id"]))
        else:
            effect=a["effect"]
            fields(effect,("feature","value"))
            approved=world.item(db,body["id"],"milestone").get("effect",{})
            if approved.get("kind")=="feature":
                require(dict(kind="feature",**effect)==approved,"cannot rewrite committed consequence")
            apply_feature(db,row["scope"],effect["feature"],effect["value"],basis)
            db.execute("UPDATE occurrence SET status='settled',settled=? WHERE id=?",(now,body["id"]))
        db.execute("INSERT INTO resolution_log VALUES(?,?,?)",(row["id"],now,kernel.encode(a)))
        db.execute("DELETE FROM pending WHERE id=?",(row["id"],))
    return {"concealed":True}


def audit(db,migrating=False):
    now=kernel.state(db)["seconds"]
    expected=set(map(tuple,db.execute("SELECT m.item,s.due,m.event FROM milestone m JOIN scheduled s ON s.id=m.event WHERE s.resolved=0")))
    require(expected==set(map(tuple,db.execute("SELECT * FROM appointment"))),"stale agenda")
    for r in db.execute("SELECT * FROM pending"):
        require(r["at"]==now and r["kind"] in ("priority","deadline","milestone","continuation","migration"),"invalid pending task")
        body=json.loads(r["body"])
        if r["kind"]=="priority":
            require(sorted(body["contracts"])==sorted(x[0] for x in db.execute(
                "SELECT id FROM obligation WHERE debit=? AND due=? AND status='active'",(r["scope"],now))),"invalid competing claims")
        elif r["kind"]=="milestone":
            require(db.execute("SELECT 1 FROM occurrence WHERE id=? AND status='pending'",(body["id"],)).fetchone(),"orphan task")
        elif r["kind"]=="deadline":
            world.item(db,body["id"],"quest")
        elif r["kind"]=="migration":
            require(r["id"]=="migration/"+body["id"] and db.execute(
                "SELECT 1 FROM occurrence WHERE id=? AND status='delivered' AND at=?",(body["id"],body["delivered_at"])).fetchone(),"orphan review")
        else:
            require(body["at"]==now,"invalid continuation")
    for r in db.execute("SELECT * FROM resolution_log"):
        a=json.loads(r["decision"])
        require(a["id"]==r["id"] and a["op"]=="settle_pending" and r["at"]<=now,"invalid private receipt")
        label(a["basis"])
    for r in db.execute("SELECT * FROM occurrence"):
        x=world.item(db,r["id"],"milestone")
        require(r["status"] in ("armed","pending","settled","historical","delivered"),"invalid commitment")
        if r["status"]=="delivered":
            require("trigger" not in x and r["event"] and r["settled"] is None and r["at"]<=now,
                    "invalid legacy delivery")
            key="migration/"+r["id"]
            require(migrating or db.execute("SELECT 1 FROM pending WHERE id=? UNION ALL SELECT 1 FROM resolution_log WHERE id=?",
                    (key,key)).fetchone(),"legacy delivery needs migration review; use verify-migrate or migrate-m61 into a fresh file")
        terms=json.loads(r["terms"])
        require(terms["id"]==r["id"],"commitment identity mismatch")
        if r["event"]:
            require(db.execute("SELECT 1 FROM milestone WHERE event=? AND data=? AND item=?",
                               (r["event"],r["terms"],x["subject"])).fetchone(),"commitment terms mismatch")
            event=db.execute("SELECT * FROM scheduled WHERE id=?",(r["event"],)).fetchone()
            require(event and event["due"]==r["at"] and bool(event["resolved"])==(r["status"]!="armed"),"invalid delivery")
        if r["status"]=="pending":
            require(db.execute("SELECT 1 FROM pending WHERE id=?",(r["event"] or "past/"+r["id"],)).fetchone(),"missing barrier")
        if r["status"] in ("settled","historical"):
            integer(r["settled"],r["at"],now)
    require(not db.execute("""SELECT 1 FROM milestone m LEFT JOIN occurrence o ON o.event=m.event
                           WHERE o.event IS NULL LIMIT 1""").fetchone(),"missing occurrence")
    from . import scope
    scope.audit_activation(db)
    if kernel.state(db)["mode"]=="synthetic" or kernel.active(db):   # a live campaign arms what synthetic play arms
        for key,body in db.execute("SELECT id,body FROM canon WHERE kind='quest'"):
            d=json.loads(body)["deadline"]
            if d.get("trigger")=="absolute":
                arc=stories.arc(db,key)
                require(arc["due"]==d["at"] or db.execute("SELECT 1 FROM pending WHERE id=?",("deadline/"+key,)).fetchone(),"missing absolute deadline")
        for row in db.execute("SELECT id,body FROM canon WHERE kind='milestone'"):
            if json.loads(row[1]).get("trigger")=="absolute":
                require(db.execute("SELECT 1 FROM occurrence WHERE id=?",(row[0],)).fetchone(),"missing independent event")
