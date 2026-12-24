"""System XII. Coordinate geometry never creates a connection or sets travel time."""
import json
from html import escape
from . import characters, encounter, kernel, world
from .resolution import boolean, fields, integer, require


FACTS={"name","description","connection","distance","point","geometry","travel","frame"}


def fact(db,viewer,key,field):
    return viewer is None or bool(db.execute("SELECT 1 FROM disclosed WHERE viewer=? AND item=? AND fact=?",
                                              (viewer,key,field)).fetchone())


def refresh(db,viewer,key):
    # Only a change at an endpoint or the route itself can make an edge visible.
    for column in ("route","origin","destination"):
        db.execute(f"""INSERT OR IGNORE INTO exits
            SELECT ?,e.origin,e.route,e.destination FROM edge e
            CROSS JOIN disclosed d ON d.viewer=? AND d.item=e.route AND d.fact='connection'
            CROSS JOIN discovery a ON a.viewer=d.viewer AND a.item=e.origin
            CROSS JOIN discovery b ON b.viewer=d.viewer AND b.item=e.destination
            WHERE e.{column}=?""",(viewer,viewer,key))
    db.execute("INSERT OR REPLACE INTO exit_version VALUES(?,hex(randomblob(16)))",(viewer,))


def allowed_facts(kind):
    return {"name","description"}|dict(route={"connection","distance","geometry","travel"},
        place={"point"},region={"geometry"},layer={"frame"}).get(kind,set())


def discover(db, actor, key, degree, facts=None, basis="observed"):
    from .resolution import label
    item=world.item(db,key)
    require(degree in world.DEGREES[1:], "unknown discovery stage")
    kind=db.execute("SELECT kind FROM canon WHERE id=?",(key,)).fetchone()[0]
    automatic=facts is None
    if automatic:
        facts=["name"]
        if degree!="rumored" and kind=="route":
            facts.append("connection")
        if degree=="surveyed":
            facts+=dict(route=["distance","geometry","travel"],region=["geometry"],place=["point"],layer=["frame"]).get(kind,[])
    permitted=allowed_facts(kind)
    if kind=="route" and "geometry" not in item:
        permitted.discard("geometry")
        if degree=="surveyed" and automatic:
            facts.remove("geometry")
    require(isinstance(facts,list) and len(facts)==len(set(facts)) and set(facts)<=permitted,"invalid discovery evidence")
    db.execute("INSERT INTO discovery VALUES(?,?,?) ON CONFLICT(viewer,item) DO UPDATE SET degree=max(degree,excluded.degree)",
               (actor,key,world.DEGREES.index(degree)))
    db.executemany("INSERT OR IGNORE INTO disclosed VALUES(?,?,?,?)",((actor,key,k,label(basis)) for k in facts))
    refresh(db,actor,key)


def rebuild(db):
    """Checkpoint repair of derived, viewer-local visibility only."""
    db.execute("SAVEPOINT rebuild_exits")
    try:
        db.execute("DELETE FROM exits")
        for viewer,item in db.execute("SELECT viewer,item FROM disclosed WHERE fact='connection'"):
            refresh(db,viewer,item)
    except BaseException:
        db.execute("ROLLBACK TO rebuild_exits")
        raise
    finally:
        db.execute("RELEASE rebuild_exits")


def upgrade(db):
    db.execute("UPDATE journey_state SET terms=json_object('observed_at',?) WHERE status='legacy'",
               (kernel.state(db)["seconds"],))
    # A matching name is never proof that an old persona was introduced from canon.
    for request, in db.execute("SELECT request FROM transaction_log ORDER BY revision"):
        for action in json.loads(request)["actions"]:
            if action["op"]=="introduce":
                key=action["id"]
                world.item(db,key,"npc")
                db.execute("INSERT INTO npc_link VALUES(?,?)",(key,key))
    # Old degrees lack evidence for precise geometry. Preserve degrees and withhold unsupported detail.
    for viewer,item,degree in db.execute("SELECT * FROM discovery").fetchall():
        discover(db,viewer,item,world.DEGREES[degree],["name"],"legacy discovery")
    for row in db.execute("SELECT m.*,s.due,s.resolved FROM milestone m JOIN scheduled s ON s.id=m.event"):
        db.execute("INSERT INTO occurrence VALUES(?,?,?,?,?,?)",(json.loads(row["data"])["id"],row["event"],
                   row["due"],"delivered" if row["resolved"] else "armed",None,row["data"]))


def known(db,viewer,key):
    return viewer is None or bool(db.execute("SELECT 1 FROM discovery WHERE viewer=? AND item=?",(viewer,key)).fetchone())


def route_page(db,origin,viewer=None,after=None,limit=25):
    from . import scope
    integer(limit,1,100)
    start=""
    if viewer is None:
        start=after or ""
        query="SELECT route,destination FROM edge WHERE origin=? AND route>? ORDER BY route LIMIT ?"
        args=(origin,start,limit+1)
    else:
        require(known(db,viewer,origin),"unknown location")
        version=db.execute("SELECT stamp FROM exit_version WHERE viewer=?",(viewer,)).fetchone()
        def cursor(last):
            return dict(last=last,stamp=scope.token(db,"exits",viewer,origin,[version[0] if version else None,last,limit]))
        if after is not None:
            require(isinstance(after,dict) and isinstance(after.get("last"),str) and after==cursor(after["last"]),"invalid page")
            start=after["last"]
        query="""SELECT e.route,e.destination,c.body FROM exits e CROSS JOIN canon c ON c.id=e.route
                 WHERE e.viewer=? AND e.origin=? AND e.route>? ORDER BY e.route LIMIT ?"""
        args=(viewer,origin,start,limit+1)
    items=list(db.execute(query,args))
    found=[]
    for row in items[:limit]:
        key,destination=row[:2]
        route=world.item(db,key,"route") if viewer is None else json.loads(row[2])
        allowed=FACTS if viewer is None else {f[0] for f in db.execute(
            "SELECT fact FROM disclosed WHERE viewer=? AND item=?",(viewer,key))}
        value=dict(id=key,destination=destination)
        for field,permission in (("name","name"),("distance_m","distance"),("modes","travel"),("terrain","travel")):
            if permission in allowed:
                value[field]=route[field]
        found.append(value)
    more=None
    if len(items)>limit:
        more=cursor(found[-1]["id"]) if viewer is not None else found[-1]["id"]
    return dict(routes=found,next=more)


def routes(db,origin,viewer=None,after=None,limit=25):
    return route_page(db,origin,viewer,after,limit)["routes"]


def audit(db):
    expected=set(map(tuple,db.execute("""SELECT d.viewer,e.origin,e.route,e.destination FROM disclosed d
        CROSS JOIN edge e ON e.route=d.item
        CROSS JOIN discovery a ON a.viewer=d.viewer AND a.item=e.origin
        CROSS JOIN discovery b ON b.viewer=d.viewer AND b.item=e.destination WHERE d.fact='connection'""")))
    require(expected==set(map(tuple,db.execute("SELECT * FROM exits"))),"exit projection mismatch")
    for r in db.execute("SELECT d.*,c.kind FROM disclosed d JOIN canon c ON d.item=c.id"):
        require(r["fact"] in allowed_facts(r["kind"]) and known(db,r["viewer"],r["item"]) and r["basis"].strip(),"invalid disclosure")
    require(not db.execute("SELECT 1 FROM journey LEFT JOIN journey_state USING(actor) WHERE status IS NULL LIMIT 1").fetchone(),"missing journey state")
    for r in db.execute("SELECT * FROM journey JOIN journey_state USING(actor)"):
        j=presence(db,r["actor"])
        require(j["status"] in ("legacy","paused","moving"),"invalid travel status")
        if j["status"]!="legacy":
            require(r["origin"]==characters.load(db,r["actor"])["place"]["id"] and
                    0<=j["elapsed"]<=r["duration"] and r["duration"]>0 and r["generation"]>0,"invalid journey progress")
            terms=j["terms"]
            edge=db.execute("SELECT destination FROM edge WHERE origin=? AND route=?",(r["origin"],r["route"])).fetchone()
            require(edge and r["destination"]==(r["origin"] if terms.get("returning") else edge[0]),"invalid endpoint")
            route=world.item(db,r["route"],"route")
            require(r["mode"] in route["modes"] and (not terms.get("returning") or route["direction"]=="both")
                    and terms["route_version"]==route["version"] and terms["origin_version"]==world.item(db,r["origin"])["version"]
                    and terms["destination_version"]==world.item(db,edge[0])["version"],"invalid travel pin")
            due=duration(route,r["mode"],terms["weather_percent"],terms.get("vessel_km_day"),pinned_pace(terms))
            if "wind_seconds" in terms: due=windy(due,integer(terms["wind_seconds"],1))
            require(r["duration"]==due,"wrong travel duration")
            integer(r["started"],0,kernel.state(db)["seconds"])
            if r["active_since"] is not None:
                integer(r["active_since"],r["started"],kernel.state(db)["seconds"])
            require((r["active_since"] is not None)==(j["status"]=="moving"),"invalid travel clock")
            if j["status"]=="moving":
                divisor=terms.get("pace_divisor",1)
                require(divisor==1 or divisor==2 and r["mode"] in WALKING,"invalid travel pace")
                require(r["active_since"]+(r["duration"]-r["elapsed"])*divisor==r["due"],"invalid arrival time")
        scheduled=db.execute("SELECT resolved FROM scheduled WHERE id=?",(r["event"],)).fetchone()
        require(bool(scheduled[0])==(j["status"]!="moving"),"invalid travel callback")



def interrupt_site(db,key):
    from . import professions
    if db.execute("SELECT 1 FROM sqlite_schema WHERE type='table' AND name='fixed_facility'").fetchone():
        professions.interrupt_facilities_at(db,key)   # integration B12: an entire place closing settles its fixed claims
    for actor, in db.execute("SELECT actor FROM work_site WHERE place=?",(key,)).fetchall():
        sheet=characters.load(db,actor)
        encounter.interrupt_work(db,actor,sheet)
        encounter.save(db,actor,sheet)


def accessible(db,key):
    return not db.execute("SELECT 1 FROM local_state WHERE item=? AND feature='access' AND value='closed'",(key,)).fetchone()


def plan(db, actor, route, mode, weather_percent=100, vessel_km_day=None, pace="standard", party=None):
    sheet = characters.load(db,actor)
    encounter.living(sheet,True)
    require(presence(db,actor)["kind"]=="place" and accessible(db,route),"route unavailable")
    here = sheet["place"]["id"]
    link = db.execute("SELECT destination FROM edge WHERE origin=? AND route=?", (here,route)).fetchone()
    require(link, "route unavailable in this direction")
    data = world.item(db,route,"route")
    require(mode in data["modes"] and pace in ("detailed","standard","accelerated","established"), "unsupported mode or pace")
    if pace == "established":
        require(db.execute("SELECT 1 FROM discovery WHERE viewer=? AND item=? AND degree>=3", (actor,route)).fetchone(),
                "route not established")
    weather = db.execute("SELECT value,until_at FROM local_state WHERE item=? AND feature='weather'",
                         (world.item(db,here)["region"],)).fetchone()
    if weather and weather["until_at"] > kernel.state(db)["seconds"]:
        require(int(weather["value"]) == weather_percent, "inconsistent regional weather")
    # M8.1 perks (Long Haul, Trailblazer): only a traveller who personally holds the perk and travels alone; a
    # declared party keeps its group pace.
    effects = {k: v for k, v in characters.perk_effects(db, sheet).items() if k in PACE} if party is None else {}
    out = dict(destination=link[0],seconds=duration(data,mode,weather_percent,vessel_km_day,effects),distance_m=data["distance_m"])
    if effects:
        out["perk_pace"] = effects   # pinned on the journey so a later respec cannot change its audit
    from .workings import wind
    blown = wind(db, actor) if mode not in world.VESSELS else 0
    if blown:   # Air Passage: land speed +50% while it lasts, pinned like any other pace
        out["wind_seconds"] = blown
        out["seconds"] = windy(out["seconds"], blown)
    return out


PACE = ("walk_speed_pct", "foot_terrain_bonus")


def windy(seconds, blown):
    """Travel time when the first `blown` seconds run at one and a half times the pace."""
    return -(-2 * seconds // 3) if 3 * blown >= 2 * seconds else seconds - blown // 2


def pinned_pace(terms):
    """The perk pace pinned at departure, checked against the reviewed perk values (absent on older journeys)."""
    from .catalogue_map import PERKS
    pace = terms.get("perk_pace", {})
    allowed = {key: {p["effects"][key] for p in PERKS.values() if key in p["effects"]} for key in PACE}
    require(isinstance(pace, dict) and set(pace) <= set(PACE) and all(
        isinstance(v, list) and v and all(x in allowed[k] for x in v) for k, v in pace.items()), "invalid travel pace pin")
    return pace


def duration(data,mode,weather_percent,vessel_km_day,effects=None):
    if mode in world.VESSELS:
        speed = integer(vessel_km_day,*world.VESSELS[mode])
    else:
        require(vessel_km_day is None, "vessel speed inapplicable")
        speed = world.SPEED[mode]
    effects = effects or {}
    # Long Haul: sustainable walking speed (walk mode only, not forced march), before terrain and weather.
    percent = max(effects.get("walk_speed_pct", [100])) if mode == "walk" else 100
    terrain = world.TERRAIN[data["terrain"]]
    # Trailblazer: on foot in forest, hills or swamp, terrain multiplier +0.10 up to 1.0, before weather.
    if mode in ("walk", "forced") and data["terrain"] in ("forest", "hills", "swamp") and effects.get("foot_terrain_bonus"):
        terrain = min(100, terrain + max(effects["foot_terrain_bonus"]))
    denominator = speed * 1000 * terrain * integer(weather_percent,1,100) * percent
    seconds = (data["distance_m"]*86400*10000*100 + denominator-1)//denominator
    return integer(seconds,1)


def verify_travel(db,a):
    """Bind evidence for a legacy segment without consulting contemporary weather."""
    from .resolution import label
    fields(a,("op","actor","started","weather_percent","pace","basis"),("vessel_km_day",))
    actor=a["actor"]
    row=db.execute("SELECT * FROM journey JOIN journey_state USING(actor) WHERE actor=?",(actor,)).fetchone()
    require(row and row["status"]=="legacy","no legacy journey")
    route=world.item(db,row["route"],"route")
    seen=json.loads(row["terms"])["observed_at"]
    start=integer(a["started"],0,seen)
    seconds=duration(route,row["mode"],a["weather_percent"],a.get("vessel_km_day"))
    require(start+seconds==row["due"] and a["pace"] in ("detailed","standard","accelerated","established"),"contradictory evidence")
    origin=characters.load(db,actor)["place"]
    pins=dict(weather_percent=a["weather_percent"],pace=a["pace"],vessel_km_day=a.get("vessel_km_day"),
              route_version=route["version"],origin_version=origin["version"],legacy_basis=label(a["basis"]),
              destination_version=world.item(db,row["destination"],"place")["version"])
    db.execute("""UPDATE journey_state SET origin=?,started=?,duration=?,elapsed=?,status='paused',
               reason='verified',terms=? WHERE actor=?""",(origin["id"],start,seconds,seen-start,kernel.encode(pins),actor))
    return {"concealed":True}


def locate(db, actor, destination):
    sheet = characters.load(db,actor)
    place = world.item(db,destination,"place")
    sheet["place"] = dict(id=destination,version=place["version"])
    sheet["rest_until"] = None
    encounter.save(db,actor,sheet)
    discover(db,actor,destination,"discovered")


def presence(db,actor):
    sheet=characters.load(db,actor)
    r=db.execute("SELECT * FROM journey JOIN journey_state USING(actor) WHERE actor=?",(actor,)).fetchone()
    if not r:
        return dict(kind="place",place=sheet["place"]["id"],version=sheet["place"]["version"])
    if r["status"]=="legacy":
        return dict(kind="travel",status="legacy",destination=r["destination"],route=r["route"])
    elapsed=r["elapsed"]
    if r["active_since"] is not None:  # progress, in full-pace seconds; a hampered walker advances at half pace
        elapsed+=(kernel.state(db)["seconds"]-r["active_since"])//json.loads(r["terms"]).get("pace_divisor",1)
    return dict(kind="travel",status=r["status"],origin=r["origin"],destination=r["destination"],mode=r["mode"],
                route=r["route"],elapsed=elapsed,duration=r["duration"],remaining=r["duration"]-elapsed,
                generation=r["generation"],terms=json.loads(r["terms"]),reason=r["reason"])


def colocated(db,people):
    """Whether these creatures share an effective presence (one place, or one shared travel encounter).
    QA-P2-10: a single creature is always co-located with itself, travelling solo or not."""
    if len(set(people))<=1:
        return True
    try:
        together(db,people)
    except ValueError:
        return False
    return True


def fixed_place(db,actor):
    """The authored place an actor effectively occupies; None while it is in transit."""
    p=presence(db,actor)
    return dict(id=p["place"],version=p["version"]) if p["kind"]=="place" else None


def together(db,people):
    places=[presence(db,p) for p in set(people)]
    if not places:
        return
    first=places[0]
    if first["kind"]=="place":
        require(all(p==first for p in places),"different locations")
    else:
        require(first.get("terms",{}).get("party") and all(
            p.get("terms",{}).get("party")==first["terms"]["party"] and
            all(p[k]==first[k] for k in ("origin","destination","route","elapsed","duration","status")) for p in places),
            "no shared travel encounter")


def check_action(db,a):
    op=a["op"]
    actor=a.get("actor")
    if op=="release_condition" and a["actor"]!=a["target"]:
        together(db,[a["actor"],a["target"]])
    if op=="maneuver" and "attacks" in a:
        together(db,[actor]+[h["target"] for h in a["attacks"]])
    if op=="start_battle":
        together(db,a["actors"])
    if op in ("attack","cast","decisive","trauma","transfer_item","maneuver","stabilize","charge_reservoir","creature_ability") and a.get("target") and actor!=a["target"]:
        together(db,[actor,a["target"]])
    # QA-001/QA-003: every group recipient and every exposed creature must actually be present with the caster
    # (effective presence, including travel), before any payment or roll; a claimed distance is not presence.
    if op in ("cast","creature_ability"):
        for key in ("targets","exposed","companions","attacks"):
            if isinstance(a.get(key),list):
                together(db,[actor]+[t.get("target") for t in a[key] if isinstance(t,dict)])
    # A third party casting a reaction for the defender must be with them.
    for key in ("reaction_spell","target_reaction"):
        spec=a.get(key)
        if isinstance(spec,dict) and spec.get("caster") and "relay" not in spec and a.get("target") and spec["caster"]!=a["target"]:
            together(db,[spec["caster"],a["target"]])
    if op=="open_offer":
        actor=a["merchant"]
    if not actor or not db.execute("SELECT 1 FROM journey WHERE actor=?",(actor,)).fetchone():
        if op in ("start_project","work_project","finish_project","queue_project","resolve_project","open_offer","move_item"):
            require(accessible(db,characters.load(db,actor)["place"]["id"]),"local access closed")
        return
    if op in ("rest","activity","study_spell","practice_spell","research","train","work_project","start_project","finish_project","resolve_project"):
        j=presence(db,actor)
        if op in j.get("terms",{}).get("onboard",{}):
            require(j["status"]=="moving" and a.get("seconds",0)<j["remaining"],"outside onboard interval")
            return
    require(op not in ("queue_project","start_project","work_project","finish_project","resolve_project",
                       "train","study_spell","practice_spell","research","rest","activity","open_offer","ritual"),
            "requires stationary access")
    if op=="move_item":
        from . import equipment as eq
        sheet=characters.load(db,actor)
        dest=a["location"]
        outer=eq.outer_location(sheet,eq.lot(sheet,dest[7:])) if dest.startswith("inside/") else dest
        require(outer in eq.ON_BODY and eq.outer_location(sheet,eq.lot(sheet,a["lot"])) in eq.ON_BODY,
                "origin storage unavailable in transit")


def pause(db,actor,reason):
    j=presence(db,actor)
    if j.get("status")!="moving":
        return
    db.execute("UPDATE scheduled SET resolved=1 WHERE id=(SELECT event FROM journey WHERE actor=?)",(actor,))
    db.execute("UPDATE journey_state SET elapsed=?,active_since=NULL,status='paused',reason=? WHERE actor=?",
               (j["elapsed"],reason,actor))


WALKING=("walk","forced")


def pace_divisor(db, actor, mode, passenger):
    """QA-005 and its half-pace correction. Restrained: only as a declared passenger by wagon or vessel. Hampered
    halves the creature's own movement, so a hampered walker travels at half pace (divisor 2) rather than being
    refused; a mount is not the creature's own movement and stays refused. Returns None when travel is barred."""
    held = encounter.movement_held(db, actor)
    if not held:
        return 1
    if passenger is not None and (mode in world.VESSELS or mode=="wagon"):
        return 1
    return 2 if held==["hampered"] and mode in WALKING else None


def carried(db, actor, mode, passenger):
    from .resolution import label
    held = encounter.movement_held(db, actor)
    if held and (mode in world.VESSELS or mode=="wagon"):
        label(passenger)                                  # carriage needs a declared carrier
    divisor = pace_divisor(db, actor, mode, passenger)
    require(divisor is not None, "movement restricted: "+", ".join(held))
    return divisor


def retime(db, actor):
    """A hold that starts or ends during a walk changes its pace: progress so far is kept and arrival rescheduled
    under a new event id. A hold that bars the current mode pauses the journey (existing travel rule)."""
    j=presence(db,actor)
    if j.get("status")!="moving":
        return
    divisor=pace_divisor(db,actor,j["mode"],j["terms"].get("passenger"))
    if divisor is None:
        pause(db,actor,"movement restricted")
        return
    terms=j["terms"]
    if terms.get("pace_divisor",1)==divisor:
        return
    terms.pop("pace_divisor",None)
    if divisor!=1: terms["pace_divisor"]=divisor
    now=kernel.state(db)["seconds"]
    old=db.execute("SELECT event FROM journey WHERE actor=?",(actor,)).fetchone()[0]
    event=f"{old}~{now}"
    due=integer(now+(j["duration"]-j["elapsed"])*divisor)
    db.execute("UPDATE scheduled SET resolved=1 WHERE id=?",(old,))
    db.execute("INSERT INTO scheduled VALUES(?,?,?,0,0,0)",(event,due,"Arrival"))
    db.execute("UPDATE journey SET event=?,due=? WHERE actor=?",(event,due,actor))
    db.execute("UPDATE journey_state SET active_since=?,elapsed=?,terms=? WHERE actor=?",(now,j["elapsed"],kernel.encode(terms),actor))


def resume(db,a,event):
    from .resolution import label
    fields(a,("op","actor","generation","basis"),("returning","passenger"))
    actor=a["actor"]
    j=presence(db,actor)
    require(j.get("status")=="paused" and integer(a["generation"])==j["generation"],"stale travel decision")
    label(a["basis"])
    sheet=characters.load(db,actor)
    divisor=carried(db, actor, j["mode"], a.get("passenger"))
    if not sheet["resources"]["hp"]:
        require(j["mode"] in world.VESSELS or j["mode"]=="wagon","unsupported passenger")
        label(a.get("passenger"))
        require(sheet.get("life")!="dead","deceased passenger")
        j["terms"]["passenger"]=a["passenger"]
    destination=j["destination"]
    elapsed=j["elapsed"]
    terms=j["terms"]
    if boolean(a.get("returning",False)):
        require(world.item(db,j["route"])["direction"]=="both" and accessible(db,j["route"]),"no return route")
        require(not terms.get("returning"),"already returning")
        terms["returning"]=True
        destination=j["origin"]
        elapsed=j["duration"]-elapsed
    terms.pop("pace_divisor",None)
    if divisor!=1: terms["pace_divisor"]=divisor
    if a.get("passenger") is not None: terms["passenger"]=a["passenger"]
    now=kernel.state(db)["seconds"]
    due=integer(now+(j["duration"]-elapsed)*divisor)
    db.execute("INSERT INTO scheduled VALUES(?,?,?,0,0,0)",(event,due,"Arrival"))
    db.execute("UPDATE journey SET event=?,due=?,destination=? WHERE actor=?",(event,due,destination,actor))
    db.execute("""UPDATE journey_state SET active_since=?,generation=generation+1,elapsed=?,terms=?,
        status='moving',reason=NULL WHERE actor=?""",(now,elapsed,kernel.encode(terms),actor))
    return {"concealed":True}


def travel(db, a, event):
    from .resolution import label
    fields(a, ("op","actor","route","mode"), ("weather_percent","vessel_km_day","pace","background","party","onboard","passenger"))
    actor = a["actor"]
    divisor = carried(db, actor, a["mode"], a.get("passenger"))
    require(not db.execute("SELECT active FROM encounter_guard").fetchone()[0], "travel during combat")
    require(not db.execute("SELECT 1 FROM journey WHERE actor=?", (actor,)).fetchone(), "already travelling")
    terms = plan(db,**{k:v for k,v in a.items() if k not in ("op","background","onboard","passenger")})
    now=kernel.state(db)["seconds"]
    due = integer(now+terms["seconds"]*divisor)
    sheet = characters.load(db,actor)
    record=world.item(db,a["route"])
    pins=dict(weather_percent=a.get("weather_percent",100),pace=a.get("pace","standard"),
              vessel_km_day=a.get("vessel_km_day"),route_version=record["version"],origin_version=sheet["place"]["version"],
              destination_version=world.item(db,terms["destination"])["version"])
    if "onboard" in a:
        require(a["mode"] in world.VESSELS or a["mode"]=="wagon","unsupported onboard activity")
        terms_allowed=a["onboard"]
        require(isinstance(terms_allowed,dict) and terms_allowed and set(terms_allowed)<={
            "rest","activity","study_spell","practice_spell","research","train","work_project","start_project","finish_project","resolve_project"},
            "invalid transport capability")
        pins["onboard"]={op:label(basis) for op,basis in terms_allowed.items()}
    if "party" in a:
        pins["party"]=label(a["party"])
    if "passenger" in a:
        pins["passenger"]=a["passenger"]
    if divisor!=1:
        pins["pace_divisor"]=divisor
    if "perk_pace" in terms:
        pins["perk_pace"]=terms["perk_pace"]
    if "wind_seconds" in terms:
        pins["wind_seconds"]=terms["wind_seconds"]
    db.execute("INSERT INTO scheduled VALUES(?,?,?,0,0,0)", (event,due,"Arrival"))
    db.execute("INSERT INTO journey VALUES(?,?,?,?,?,?)", (actor,a["route"],terms["destination"],due,event,a["mode"]))
    db.execute("""INSERT INTO journey_state(actor,origin,started,duration,active_since,status,terms)
                VALUES(?,?,?,?,?,'moving',?)""",(actor,sheet["place"]["id"],now,terms["seconds"],now,kernel.encode(pins)))
    sheet["rest_until"] = None
    encounter.save(db,actor,sheet)
    discover(db,actor,a["route"],"discovered")
    if boolean(a.get("background",False)):
        return {"concealed":True}
    out = kernel.advance(db,terms["seconds"]*divisor)
    if out["seconds"]<due or db.execute("SELECT 1 FROM pending LIMIT 1").fetchone():
        pause(db,actor,"interruption")
    out["arrived"] = presence(db,actor).get("place")==terms["destination"]
    return out


def render(db, layer, items, viewer=None):
    """Explicit scope for both previews and player maps. No hidden names in SVG metadata."""
    require(fact(db,viewer,layer,"frame"),"no visible geometry")
    frame = world.item(db,layer,"layer")
    require(isinstance(items,list) and len(items)<=500, "select at most 500 map items")
    selected = {k:world.item(db,k) for k in items if known(db,viewer,k)}
    nodes = {k:x for k,x in selected.items() if x.get("layer")==layer and "point" in x and fact(db,viewer,k,"point")}
    lines, polygons = [], []
    for key,x in selected.items():
        kind = db.execute("SELECT kind FROM canon WHERE id=?", (key,)).fetchone()[0]
        if kind=="region" and fact(db,viewer,key,"geometry") and x["layer"]==layer:
            polygons.append(x["boundary"])
        if kind=="route" and "geometry" in x and fact(db,viewer,key,"connection") and fact(db,viewer,key,"geometry") and x["origin"] in nodes and x["destination"] in nodes:
            lines.append((x["geometry"],x["direction"]=="forward"))
    points = [p for poly in polygons+[v for v,_ in lines] for p in poly]+[n["point"] for n in nodes.values()]
    require(points,"no visible geometry")
    xs,ys = zip(*points)
    scale = min(740/max(1,max(xs)-min(xs)),390/max(1,max(ys)-min(ys)))
    def xy(p):
        return (60+(p[0]-min(xs))*scale, 60+((max(ys)-p[1]) if frame["axes"]=="east-north" else (p[1]-min(ys)))*scale)
    def path(poly):
        return " ".join("%.2f,%.2f"%xy(p) for p in poly)
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 520">',
           '<rect width="920" height="520" fill="#f7f4ea"/>',
           '<defs><marker id="arrow" markerWidth="8" markerHeight="6" refX="6" refY="3" orient="auto"><path d="M0 0L7 3L0 6Z" fill="#b65328"/></marker></defs>']
    for poly in polygons:
        svg.append(f'<polygon points="{path(poly)}" fill="#dce7dc" stroke="#568475"/>')
    for points,one_way in lines:
        marker = ' marker-end="url(#arrow)"' if one_way else ''
        svg.append(f'<polyline points="{path(points)}" fill="none" stroke="#b65328" stroke-width="3"{marker}/>')
    for k,n in nodes.items():
        x,y = xy(n["point"])
        svg.append(f'<circle cx="{x}" cy="{y}" r="5" fill="#143a41"/><text x="{x+8}" y="{y-9}" fill="#143a41">{escape(n["name"]) if fact(db,viewer,k,"name") else ""}</text>')
    svg.append(f'<text x="32" y="496">Grid in {frame["unit"]} · {frame["axes"]}</text></svg>')
    return "".join(svg)


def calendar(db, key):
    record = world.item(db,key,"calendar")
    anchor=record.get("anchor",dict(year=record["epoch_year"],month=1,day=1,second=0))
    elapsed, seconds=divmod(kernel.state(db)["seconds"]+anchor["second"],86400)
    days=elapsed+anchor["day"]-1+sum(m["days"] for m in record["months"][:anchor["month"]-1])
    extra={}
    if "weekday" in anchor:
        names=record["weekdays"]
        extra["weekday"]=names[(anchor["weekday"]-1+elapsed)%len(names)]
    years, offset = divmod(days,sum(m["days"] for m in record["months"]))
    for i,m in enumerate(record["months"],1):
        if offset < m["days"]:
            return dict(**extra,year=anchor["year"]+years,month=m["name"],day=offset+1,season=m["season"],
                        seconds=seconds,festivals=[f["name"] for f in record["festivals"] if f["month"]==i and f["day"]==offset+1])
        offset -= m["days"]
