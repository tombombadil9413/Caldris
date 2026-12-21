"""Schema 8 identities, immutable launch inputs and bounded session projections."""
from hashlib import sha256
import json
from . import kernel, world, characters
from .resolution import require, identifier, integer


def digest(value):
    return sha256(kernel.encode(value).encode()).hexdigest()


def rotate(db):
    db.execute("UPDATE session_info SET stamp=hex(randomblob(16))")


def guard(db):
    s=kernel.state(db)
    epoch,stamp=db.execute("SELECT epoch,stamp FROM session_info").fetchone()
    return dict(save=s["save_uid"],revision=s["revision"],edition=db.execute(
        "SELECT coalesce(max(revision),0) FROM edition").fetchone()[0],epoch=epoch,stamp=stamp)


def token(db,audience,viewer,subject,body):
    # An equal revision after a rewind is insufficient. Hash only the bounded projection.
    epoch=db.execute("SELECT epoch FROM session_info").fetchone()[0]
    return digest([kernel.state(db)["save_uid"],epoch,audience,viewer,subject,body])


def pin(db,pack):
    manifest=dict(rules="M6.1",edition=pack["revision"],world=digest(pack),
                  catalogue=[[r[0],r[1],digest(json.loads(r[2]))] for r in db.execute(
                      "SELECT id,version,body FROM content ORDER BY version,id")])
    db.execute("INSERT INTO baseline VALUES(?,?,?)",(pack["revision"],kernel.encode(manifest),digest(manifest)))


def sources(db,revision):
    row=db.execute("SELECT manifest,body,checksum FROM baseline JOIN edition USING(revision) WHERE revision=?",(revision,)).fetchone()
    require(row,"original baseline pins unavailable")
    pins=json.loads(row[0])
    require(digest(pins)==row[2] and pins["rules"]=="M6.1" and pins["edition"]==revision and pins["world"]==digest(json.loads(row[1])),
            "invalid baseline binding")
    docs=[]
    for key,version,expected in pins["catalogue"]:
        entry=kernel.lookup(db,key,version)
        require(digest(entry)==expected,"altered catalogue pin")
        docs.append(entry)
    return docs


def manifest(db,edition):
    row=db.execute("SELECT checksum FROM baseline WHERE revision=?",(integer(edition,1),)).fetchone()
    require(row,"original pins unavailable")
    return dict(edition=edition,manifest=row[0],rules="M6.1")


def readiness(db,launch):
    world.check(world.LAUNCH,launch,"launch",[])
    revision=launch["edition"]
    pins=db.execute("SELECT manifest FROM baseline WHERE revision=?",(revision,)).fetchone()
    require(pins and digest(json.loads(pins[0]))==launch["manifest"],"wrong baseline digest")
    catalogue={(r["id"],r["version"]) for r in sources(db,revision)}
    pack=json.loads(db.execute("SELECT body FROM edition WHERE revision=?",(revision,)).fetchone()[0])
    civil=world.item(db,pack["clock"],"calendar")
    require("anchor" in civil and "weekdays" in civil,"missing civil anchor or weekday alignment")
    require(pack["synthetic"] or civil["anchor"]["year"]==412,"expected 412 AS")
    blocked={m["scope"] for m in pack["milestone"] if m["at"]==0 and m.get("trigger")=="absolute" and
             (m["effect"]["kind"]=="private" or m["effect"].get("feature")=="access" and m["effect"].get("value")=="closed")}
    require(all("trigger" in x for x in pack["milestone"]) and all(
        x["deadline"]["kind"]=="none" or "trigger" in x["deadline"] for x in pack["quest"]),"missing event commitment policy")
    for origin in launch["origins"]:
        require((origin["id"],origin["version"]) in catalogue,"unpinned origin")
        data=characters.record(db,origin,{"origin"})
        require(data["places"] and data["ancestries"],"incomplete origin")
        for place in data["places"]:
            require(place["id"] not in blocked,"starting access unresolved")
            require(db.execute("SELECT 1 FROM canon WHERE id=? AND version=? AND kind='place' AND edition<=?",
                               (place["id"],place["version"],revision)).fetchone(),"ineligible place")
        for key in ("ancestries","spells","gear"):
            for r in data[key]:
                require((r["id"],r["version"]) in catalogue,"unpinned starting choice")
                content=kernel.lookup(db,r["id"],r["version"])["data"]
                from .catalogue_map import spell_program
                from . import ancestry
                if key=="ancestries" and ("m6_source" in content or r["id"] in ancestry.PINS):
                    # AW-01: an authored ancestry (or any record using a reviewed ancestry key) is a starting choice
                    # only when the M8 ancestry runtime accepts its pinned source and an executable selection.
                    ancestry.executable(db,r)
                    continue
                require("m6_source" not in content and (key!="spells" or spell_program(r,content)),"unmapped starting choice")
    world.reviewed(launch,"launch")
    return dict(ready=True,campaign_active=kernel.active(db),edition=revision)


def statement(db,launch):
    """The exact confirmation the host shows the player before activation. It binds the world, edition, launch manifest
    and save; the engine verifies the binding, not who typed it, so the host must relay only the player's own consent."""
    world.check(world.LAUNCH,launch,"launch",[])
    row=db.execute("SELECT world FROM edition WHERE revision=?",(launch["edition"],)).fetchone()
    require(row and "manifest" in launch,"unknown edition or unbound launch manifest")
    # QA (Codex 6a07d9b): bind the exact launch request, not only its baseline, and show the player what it offers.
    offered="; ".join(f"{kernel.lookup(db,o['id'],o['version'])['name']} ({o['id']} v{o['version']})" for o in launch["origins"])
    return (f"I authorize activation of {row[0]} edition {launch['edition']} on save {kernel.state(db)['save_uid']}, "
            f"with launch request {digest(launch)} (baseline manifest {launch['manifest']}), offering exactly these "
            f"starting origins: {offered}. This starts live play; it cannot be undone in this save.")


def activation_statement(db,launch):
    require(kernel.state(db)["mode"]=="staging" and kernel.activation(db) is None,"no inactive staging save to activate")
    readiness(db,launch)
    return dict(statement=statement(db,launch),save=kernel.state(db)["save_uid"],edition=launch["edition"],
                manifest=launch["manifest"],launch_sha256=digest(launch),origins=launch["origins"])


def activate(db,a):
    """Beta 0.1: the one authorized staging-to-live transition, inside the kernel's activation transaction (atomic with
    its receipt). Readiness is re-run in the transaction; the clock stays at the reviewed anchor (second zero); the
    installed editions' absolute milestones and deadlines are armed exactly as a synthetic installation arms them.
    No actor, sheet, relationship or event is created here."""
    from .resolution import fields
    from . import timeline
    fields(a,("op","edition","launch","save_uid","authorization"))
    s=kernel.state(db)
    require(a["save_uid"]==s["save_uid"],"activation names another save")
    latest=db.execute("SELECT max(revision) FROM edition").fetchone()[0]
    require(latest is not None and integer(a["edition"],1)==latest and isinstance(a["launch"],dict)
            and a["launch"].get("edition")==latest,"activation must name the latest installed edition")
    require(s["seconds"]==0 and not s["waiting"] and not db.execute("SELECT 1 FROM pending LIMIT 1").fetchone()
            and not db.execute("SELECT 1 FROM actor LIMIT 1").fetchone()
            and not db.execute("SELECT 1 FROM scheduled LIMIT 1").fetchone(),"activation needs an untouched staging save")
    readiness(db,a["launch"])
    auth=a["authorization"]
    require(isinstance(auth,dict),"player authorization required")
    fields(auth,("by","statement"))
    require(auth["by"]=="player","activation must be authorized by the player")
    require(auth["statement"]==statement(db,a["launch"]),"player confirmation does not match this world, edition, manifest and save")
    for row in db.execute("SELECT revision,body FROM edition ORDER BY revision").fetchall():
        pack=json.loads(row["body"])
        introduced={r[0] for r in db.execute("SELECT id FROM canon WHERE edition=? AND kind IN ('milestone','quest')",(row["revision"],))}
        additions={k:[x for x in pack[k] if x["id"] in introduced] for k in ("milestone","quest")}
        timeline.initialize(db,additions)
    armed=db.execute("SELECT count(*) FROM scheduled WHERE resolved=0").fetchone()[0]
    world_row=db.execute("SELECT world FROM edition WHERE revision=?",(latest,)).fetchone()
    return dict(activated=True,world=world_row[0],edition=latest,manifest=a["launch"]["manifest"],
                launch_sha256=digest(a["launch"]),origins=a["launch"]["origins"],seconds=s["seconds"],armed_events=armed)


def audit_activation(db):
    """An activation receipt is legal only as the first transaction of a staging save, naming an installed edition
    whose baseline digest is the launch manifest it was authorized against."""
    act=kernel.activation(db)
    if act is None:
        return
    require(kernel.state(db)["mode"]=="staging" and act["revision"]==1,"invalid activation receipt")
    row=db.execute("SELECT checksum FROM baseline WHERE revision=?",(act["edition"],)).fetchone()
    require(row and row[0]==act["launch"]["manifest"] and act["result"].get("activated") is True
            and act["result"].get("launch_sha256")==digest(act["launch"]),"activation does not match its baseline")


def audit(db):
    expected=set(map(tuple,db.execute("SELECT id,version,kind,'catalogue',id,NULL,NULL,NULL FROM content")))
    expected.update(map(tuple,db.execute("SELECT id,version,kind,'world',NULL,id,world,edition FROM canon")))
    require(expected==set(map(tuple,db.execute("SELECT * FROM identity_ref"))),"identity index mismatch")
    require(not db.execute("SELECT 1 FROM head JOIN canon USING(id) LIMIT 1").fetchone(),"ambiguous identity")
    require(db.execute("SELECT count(*) FROM session_info").fetchone()[0]==1,"missing session")
    expected=set(r[0] for r in db.execute("SELECT revision FROM edition"))
    current=set(r[0] for r in db.execute("SELECT revision FROM baseline"))
    prior=set(r[0] for r in db.execute("SELECT revision FROM prior_edition"))
    require(expected==current|prior and not current&prior,"missing baseline evidence")
    require(set(map(tuple,db.execute("SELECT * FROM work_site")))==set(map(tuple,db.execute(
        "SELECT id,json_extract(document,'$.place.id') FROM actor WHERE json_type(document,'$.assigned_work') IS NOT NULL"))),"work index mismatch")
    for revision, in db.execute("SELECT revision FROM baseline"):
        sources(db,revision)
    require(set(map(tuple,db.execute("SELECT * FROM actor_location")))==set(map(tuple,db.execute(
        """SELECT a.id,json_extract(a.document,'$.place.id'),CASE WHEN j.actor IS NULL THEN p.id END
           FROM actor a LEFT JOIN persona p ON p.sheet=a.id LEFT JOIN journey j ON j.actor=a.id"""))),"presence index mismatch")
    for r in db.execute("SELECT person,canon_id FROM npc_link"):
        require(r[0]==r[1],"identity mismatch")
        world.item(db,r[1],"npc")
    for r in db.execute("SELECT place FROM attendance"):
        require(db.execute("SELECT 1 FROM identity_ref WHERE id=? AND kind='place'",(r[0],)).fetchone(),"invalid attendance")


def context(db,viewer,cached=None):
    from . import atlas, social, stories
    actor=characters.load(db,identifier(viewer))
    location=atlas.presence(db,viewer)
    result=dict(time=kernel.state(db)["seconds"],viewer=viewer,presence=location,
                resources=actor["resources"],journal=stories.journal(db,viewer,limit=5),
                waiting=kernel.state(db)["waiting"],people=[])
    if location["kind"]=="place":
        key=location["place"]
        if db.execute("SELECT 1 FROM canon WHERE id=?",(key,)).fetchone():
            result["scene"]=stories.context(db,key)
            result["routes"]=atlas.routes(db,key,limit=10)
        sql="""SELECT person FROM attendance WHERE place=?
               UNION ALL SELECT person FROM actor_location WHERE place=? AND person IS NOT NULL LIMIT 9"""
        for row in db.execute(sql,(key,key)):
            if len(result["people"])==8:
                result["more_people"]=True
                break
            result["people"].append(dict(id=row[0],context=social.dm_context(db,dict(observer=row[0]))))
    result["pending"]=[dict(r) for r in db.execute("SELECT * FROM pending ORDER BY at,id LIMIT 9")]
    result["audience"]="dm"
    result["omitted"]=[]
    if len(result["pending"])>8:
        result["pending"].pop()
        result["omitted"].append("pending")
    claims=[]
    books=list(db.execute("SELECT id FROM account WHERE owner=? ORDER BY id LIMIT 9",(viewer,)))
    for book, in books[:8]:
        claims.extend(dict(r) for r in db.execute(
            "SELECT id,due,status FROM obligation INDEXED BY current_claims WHERE debit=? AND status='active' ORDER BY due,id LIMIT 9",(book,)))
    if len(books)>8 or len(claims)>8:
        result["omitted"].append("commitments")
    result["commitments"]=sorted(claims,key=lambda r:(r["due"],r["id"]))[:8]
    stamp=token(db,"dm",viewer,"scene",result)
    return dict(cache=stamp,guard=guard(db),**({"unchanged":True} if cached==stamp else result))
