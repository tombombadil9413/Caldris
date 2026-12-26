"""D15/16. Closed JSON contracts and immutable setting editions. No campaign activation."""
from collections import Counter
import json
import re
from . import kernel
from .resolution import require

SPEED = dict(walk=30, forced=45, horse=50, remount=80, wagon=25)
VESSELS = dict(river=(50,100), sail=(100,200))
TERRAIN = dict(road=100, open=90, forest=70, hills=65, swamp=40, mountains=35)
TRANCHES = dict(world=[25,6,2], character=[12,3,1], adaptive=[13,3,1])
ENDINGS = "completed partial alternative failed abandoned expired superseded"
DEGREES = "unknown rumored documented discovered explored surveyed".split()


def obj(optional=(), **props):
    return dict(type="object", properties=props, required=[k for k in props if k not in optional],
                additionalProperties=False)


def many(spec, minimum=0, maximum=10000, unique=True):
    return dict(type="array", minItems=minimum, maxItems=maximum, items=spec, uniqueItems=unique)


def choice(values):
    return dict(type="string", enum=values.split() if isinstance(values,str) else list(values))


def number(lo=0, hi=2**53-1):
    return dict(type="integer", minimum=lo, maximum=hi)


def ref(target):
    # Edition-local symbols link to the sole pinned version of each id.
    return dict(ID, **{"x-target":target})


ID = dict(type="string",pattern=r"^[a-z][a-z0-9_.-]{0,95}$")
TEXT = dict(type="string",pattern=r"\S",maxLength=8000)
POS = number(1)
YEAR = number(-10**7,10**7)
POINT = many(number(-10**9,10**9),2,2,False)
PASS = obj(by=TEXT, notes=TEXT)
REVIEW = obj(authorship=PASS, critical=PASS)
PREFIX = dict(id=ID, version=POS, name=TEXT)
NODE = obj(optional=("category","parent","public_description"),category=choice("settlement district building room site wilderness landmark other"),
           parent=ref("place"), public_description=TEXT, **PREFIX, region=ref("region"), layer=ref("layer"), point=POINT,
           terrain=TEXT, description=TEXT, features=many(TEXT), resources=many(TEXT))
ARC = obj(optional=("review","checkpoint"), **PREFIX,
          tier=number(1,5), tranche=choice(TRANCHES), driver=choice("world character emergent"),
          category=TEXT, premise=TEXT, history=TEXT, truth=TEXT, themes=many(TEXT,1), stakes=TEXT,
          cast=many(obj(npc=ref("npc"),motive=TEXT,limits=TEXT)), secrets=many(TEXT),
          clues=many(obj(id=ID, revelation=TEXT, condition=TEXT, source=ref("*"))),
          developments=many(obj(id=ID, condition=TEXT, event=TEXT, consequences=TEXT),1),
          activation=TEXT, alternatives=many(TEXT,2), rewards=many(TEXT),
          endings=many(obj(id=ID, outcome=choice(ENDINGS), condition=TEXT, consequences=TEXT),2),
          deadline=obj(optional=("at","condition","ending","trigger","duration","past"),trigger=choice("absolute acceptance conditional"),
                       duration=POS,past=choice("reject historical adjudicate"), kind=choice("none fixed flexible conditional immediate relative"),
                       at=number(),condition=TEXT,ending=ID),
          dependencies=many(obj(quest=ref("quest"),ending=ID)), links=many(ref("quest")),
          locations=many(ref("place")), checkpoint=TEXT, review=REVIEW)
KINDS = {
    "calendar":obj(optional=("anchor","weekdays"),weekdays=many(TEXT,1,100),
                   anchor=obj(optional=("weekday",),year=YEAR,month=POS,day=POS,second=number(0,86399),weekday=POS),**PREFIX, epoch_year=YEAR, day_seconds=number(86400,86400),
                   months=many(obj(name=TEXT,days=number(1,10000),season=TEXT),1),
                   festivals=many(obj(name=TEXT,month=POS,day=POS))),
    "layer":obj(optional=("anchor",), **PREFIX, unit=choice("m km"), origin=TEXT,
                axes=choice("east-north east-south"), anchor=ref("place")),
    "region":obj(optional=("parent",), **PREFIX, layer=ref("layer"), parent=ref("region"),
                 geography=TEXT, climate=TEXT, resources=many(TEXT), boundary=many(POINT,3),
                 danger=choice("secure ordinary dangerous hostile extreme legendary")),
    "place":NODE,
    "route":obj(optional=("geometry",), **PREFIX, origin=ref("place"), destination=ref("place"),
                direction=choice("forward both"), distance_m=POS, terrain=choice(TERRAIN),
                modes=many(choice([*SPEED,*VESSELS]),1), geometry=many(POINT,2), conditions=TEXT),
    "culture":obj(**PREFIX, regions=many(ref("region"),1), customs=TEXT, languages=many(TEXT,1),
                  ancestries=many(ID), social_order=TEXT, tensions=TEXT),
    "religion":obj(**PREFIX, cultures=many(ref("culture"),1), beliefs=TEXT, institutions=TEXT, practices=TEXT),
    "state":obj(**PREFIX, seat=ref("place"), territory=many(ref("region"),1), cultures=many(ref("culture"),1),
                government=TEXT, law=TEXT, politics=TEXT, economy=TEXT, diplomacy=TEXT),
    "era":obj(**PREFIX, start=YEAR, end=YEAR, history=TEXT),
    "history":obj(**PREFIX, year=YEAR, era=ref("era"), participants=many(ref("*")), causes=TEXT,
                  event=TEXT, consequences=TEXT, known_accounts=many(TEXT)),
    "trade":obj(**PREFIX, routes=many(ref("route"),1), goods=many(TEXT,1), constraints=TEXT),
    "faction":obj(**PREFIX, seat=ref("place"), leadership=TEXT, territory=many(ref("region")),
                  resources=TEXT, entry=TEXT, objectives=TEXT, divisions=TEXT, values=TEXT,
                  policies=TEXT, allies=many(ref("faction")), rivals=many(ref("faction"))),
    "npc":obj(**PREFIX, home=ref("place"), ancestry=ID, age=number(), occupation=TEXT, background=TEXT,
              personality=TEXT, voice=TEXT, motivations=TEXT, values=TEXT, capabilities=TEXT, routine=TEXT,
              secrets=many(TEXT), boundaries=TEXT, preferences=TEXT, commitments=TEXT, factions=many(ref("faction")),
              relationships=many(obj(subject=ref("npc"),basis=TEXT)), knowledge=many(obj(fact=TEXT,source=TEXT,
                  certainty=choice("firsthand reported rumored inferred unknown")))),
    "quest":ARC,
    "milestone":obj(optional=("trigger","effect","after","past"),trigger=choice("absolute conditional"),
                    past=choice("reject historical adjudicate"),after=many(ref("milestone"),0,64),
                    effect=obj(optional=("feature","value"),kind=choice("private feature record"),feature=ID,value=TEXT),**PREFIX, subject=ref("*"), at=number(), condition=TEXT, development=TEXT,
                    consequences=TEXT, scope=ref("place")),
}
CONTRACT = obj(optional=("review",), format=choice("caldris.m6.1"), world=ID, revision=POS,
               stage=choice("draft reviewed"), synthetic=dict(type="boolean"), review=REVIEW,
               concept=TEXT, tone=TEXT, technology=TEXT, magic=TEXT, contemporary=TEXT,
               overview=TEXT, clock=ref("calendar"),
               **{k:many(v, int(k in ("calendar","layer","region","place")),unique=False) for k,v in KINDS.items()})
LAUNCH=obj(edition=POS,manifest=TEXT,origins=many(obj(id=ID,version=POS),1),review=REVIEW)
SCHEMA = {"$schema":"https://json-schema.org/draft/2020-12/schema", **CONTRACT}


def check(schema, value, path, links):
    """Interpret only the keywords used above, with exact integers and field paths."""
    kind = schema["type"]
    expected = {"integer":int,"string":str,"object":dict,"array":list,"boolean":bool}[kind]
    require(type(value) is expected, f"{path} expected {kind}")
    if kind == "object":
        props = schema["properties"]
        missing = set(schema["required"]) - value.keys()
        extra = value.keys() - props.keys()
        require(not missing, f"{path} missing {sorted(missing)}")
        require(not extra, f"{path} unexpected {sorted(extra)}")
        for k,v in value.items():
            check(props[k],v,f"{path}.{k}",links)
    elif kind == "array":
        require(schema["minItems"] <= len(value) <= schema["maxItems"], f"{path} invalid length")
        if schema["uniqueItems"]:
            require(len(set(map(kernel.encode,value))) == len(value), f"{path} duplicate entry")
        for i,v in enumerate(value):
            check(schema["items"],v,f"{path}[{i}]",links)
    elif kind == "integer":
        require(schema["minimum"] <= value <= schema["maximum"], f"{path} outside bounds")
    elif kind == "string":
        require(len(value) <= schema.get("maxLength",8000) and re.search(schema.get("pattern",r"\S"),value)
                and "\n" not in value[-1:] and not any(ord(c)<32 and c not in "\t\n\r" for c in value),
                f"{path} invalid text or identifier")
        if "enum" in schema:
            require(value in schema["enum"], f"{path} expected one of {schema['enum']}")
        if "x-target" in schema:
            links.append((path,value,schema["x-target"]))


def records(pack):
    return {v["id"]:(kind,v) for kind in KINDS for v in pack[kind]}


def distinct(rows, key, path):
    require(len({x[key] for x in rows}) == len(rows), f"{path} duplicate {key}")


def reviewed(value, path):
    review = value.get("review")
    require(review and review["authorship"]["notes"] != review["critical"]["notes"],
            f"{path} two distinct editorial passes required")


def validate(pack):
    links = []
    check(CONTRACT,pack,"$",links)
    rows = records(pack)
    require(len(rows) == sum(len(pack[k]) for k in KINDS), "duplicate stable ID")
    for path,key,kind in links:
        require(key in rows and kind in ("*",rows[key][0]), f"{path} missing or wrong {kind} reference {key}")
    if pack["stage"] == "reviewed":
        reviewed(pack, "$")
    ancestries = json.loads((kernel.ROOT/"catalogues/m6-pins.json").read_text())
    def get(key):
        return rows[key][1]
    graph = {}
    for key,(kind,x) in rows.items():
        if kind == "calendar":
            distinct(x["months"],"name",key)
            if "anchor" in x:
                a=x["anchor"]
                require(a["month"]<=len(x["months"]) and a["day"]<=x["months"][a["month"]-1]["days"],"invalid civil anchor")
                require(("weekday" in a)==("weekdays" in x) and a.get("weekday",1)<=len(x.get("weekdays",[1])),"invalid weekday alignment")
            for f in x["festivals"]:
                require(f["month"] <= len(x["months"]) and f["day"] <= x["months"][f["month"]-1]["days"],
                        f"{key} nonexistent festival day")
        elif kind == "region":
            graph[key] = [x["parent"]] if "parent" in x else []
            poly = x["boundary"]
            require(sum(a*d-b*c for (a,b),(c,d) in zip(poly,poly[1:]+poly[:1])), f"{key} degenerate boundary")
        elif kind == "milestone":
            graph[key]=x.get("after",[])
            require(("trigger" in x)==("effect" in x),"trigger requires explicit consequence")
            if "effect" in x:
                effect=x["effect"]
                require(set(effect)==({"kind","feature","value"} if effect["kind"]=="feature" else {"kind"}),"invalid consequence")
                require(effect.get("feature")!="weather" and len(effect.get("value",""))<=2000,"invalid feature or expiry")
                for dep in graph[key]:
                    require(get(dep).get("trigger")=="absolute" and get(dep)["at"]<=x["at"],"invalid event dependency")
            else:
                require(not graph[key] and "past" not in x,"missing trigger")
        elif kind == "place":
            graph[key]=[x["parent"]] if "parent" in x else []
            require("parent" not in x or get(x["parent"])["layer"]==x["layer"],"cross-layer containment")
            require(get(x["region"])["layer"] == x["layer"], f"{key} region on another layer")
        elif kind == "state":
            require(get(x["seat"])["region"] in x["territory"], f"{key} seat outside territory")
        elif kind == "faction":
            require(key not in x["allies"]+x["rivals"] and not set(x["allies"]) & set(x["rivals"]), f"{key} inconsistent alliances")
        elif kind in ("npc","culture"):
            if kind=="npc":
                from . import social
                attrs = {k:v for k,v in x.items() if k in social.PROFILE and k!="secrets"}
                if x["secrets"]:
                    attrs["secrets"] = "\n".join(x["secrets"])
                social.validate_profile(attrs)
            for ident in ([x["ancestry"]] if kind == "npc" else x["ancestries"]):
                require(ident.startswith("ancestry.") and ident in ancestries, f"{key} unknown ancestry {ident}")
        elif kind == "route":
            a,b = get(x["origin"]),get(x["destination"])
            require(a != b, f"{key} identical endpoints")
            if "geometry" in x:
                require(a["layer"] == b["layer"] and x["geometry"][0] == a["point"] and x["geometry"][-1] == b["point"],
                        f"{key} geometry must meet endpoints in one coordinate frame")
        elif kind == "trade":
            ends = None
            for route in map(get,x["routes"]):
                pairs = [(route["origin"],route["destination"])]
                if route["direction"] == "both":
                    pairs.append(pairs[0][::-1])
                ends = {b for a,b in pairs if ends is None or a in ends}
                require(ends, f"{key} disconnected or reversed trade route")
        elif kind == "era":
            require(x["start"] <= x["end"], f"{key} reversed era")
        elif kind == "history":
            era = get(x["era"])
            require(era["start"] <= x["year"] <= era["end"], f"{key} year outside era")
        elif kind == "quest":
            for field in ("clues","developments","endings"):
                distinct(x[field],"id",key+"."+field)
            if pack["stage"] == "reviewed" and x["tier"] >= 3:
                reviewed(x,key)
            if x["tranche"] == "adaptive":
                require("checkpoint" in x, f"{key} missing adaptive checkpoint")
            graph[key] = [d["quest"] for d in x["dependencies"]]
            distinct(x["dependencies"],"quest",key)
            for d in x["dependencies"]:
                require(d["ending"] in {v["id"] for v in get(d["quest"])["endings"]}, f"{key} unknown prerequisite ending")
            deadline = x["deadline"]
            rule = deadline["kind"]
            require(("at" in deadline) == (rule == "fixed") and ("condition" in deadline) == (rule in ("conditional","flexible"))
                    and ("ending" in deadline) == (rule != "none"), f"{key} inconsistent deadline")
            trigger=deadline.get("trigger")
            require((rule=="relative")==("duration" in deadline) and (rule!="relative" or trigger=="acceptance"),"invalid relative clock")
            require(trigger is None or (trigger=="absolute" and rule=="fixed") or
                    (trigger=="acceptance" and rule in ("fixed","immediate","relative")) or
                    (trigger=="conditional" and rule in ("conditional","flexible")),"invalid commitment trigger")
            require("past" not in deadline or rule=="fixed","invalid past deadline")
            if rule != "none":
                require(deadline["ending"] in {e["id"] for e in x["endings"]}, f"{key} unknown deadline ending")
    from graphlib import TopologicalSorter
    try:
        TopologicalSorter(graph).prepare()
    except ValueError as exc:
        raise ValueError(f"cyclic dependency {exc}") from exc
    return readiness(pack)


def readiness(pack):
    counts = Counter((x["tranche"], x["tier"]) for x in pack["quest"])
    return dict(stage=pack["stage"], campaign_active=False, revision=pack["revision"],
                counts={k:len(pack[k]) for k in KINDS},
                tranches={k:dict(target=v, actual=[counts[k,t] for t in (3,4,5)]) for k,v in TRANCHES.items()})


def entries(pack):
    for key,(kind,x) in records(pack).items():
        yield key,kind,x["version"],kernel.encode(x)


def edges(route):
    yield route["origin"],route["id"],route["destination"]
    if route["direction"] == "both":
        yield route["destination"],route["id"],route["origin"]


def item(db, key, kind=None):
    row = db.execute("SELECT kind,body FROM canon WHERE id=?", (key,)).fetchone()
    require(row and (kind is None or row[0] == kind), "unknown or incorrect world reference")
    return json.loads(row[1])


def install(db, pack, *, catalogue=(), expected=None, reconstruct=False, nested=False):
    from . import author, timeline, scope
    report = validate(pack)
    require(pack["stage"] == "reviewed", "draft may be checked but cannot be installed")
    require(pack["synthetic"] == (kernel.state(db)["mode"] == "synthetic"), "wrong staging environment")
    if nested:
        require(db.in_transaction, "world addition requires an engine transaction")
    else:
        db.execute("BEGIN IMMEDIATE")
    try:
        key, rev = pack["world"],pack["revision"]
        old = db.execute("SELECT * FROM edition ORDER BY revision DESC LIMIT 1").fetchone()
        if expected is not None and not old:
            require(expected==scope.guard(db),"stale installation guard")
        if not old:
            require(not kernel.state(db)["waiting"] and not db.execute("SELECT 1 FROM pending LIMIT 1").fetchone(),"pending settlement")
        if old and old["body"] == kernel.encode(pack):
            require(all(kernel.lookup(db,r["id"],r["version"])==r for r in catalogue),"conflicting catalogue replay")
            if not nested:
                db.rollback()
            return report
        if old:
            if not reconstruct:
                require(expected==scope.guard(db),"stale or missing edition guard")
                require(not kernel.state(db)["waiting"] and not db.execute("SELECT 1 FROM pending LIMIT 1").fetchone(),"pending settlement")
            require(old["world"] == key and rev == old["revision"]+1, "immutable edition or wrong world")
            previous = json.loads(old["body"])
            for field in ("clock","concept","tone","technology","magic","contemporary"):
                require(pack[field] == previous[field], f"cannot rewrite {field}")
            require(set(entries(previous)) <= set(entries(pack)), "cannot rewrite or delete established canon")
        db.execute("INSERT INTO edition VALUES(?,?,?)", (key,rev,kernel.encode(pack)))
        additions={"quest":[],"milestone":[]}
        for ident,kind,ver,body in entries(pack):
            if db.execute("SELECT 1 FROM canon WHERE id=?", (ident,)).fetchone():
                continue
            require(not db.execute("SELECT 1 FROM head WHERE id=?", (ident,)).fetchone(), "world ID shadows content")
            if kind=="npc":
                require(not db.execute("SELECT 1 FROM persona WHERE id=?",(ident,)).fetchone(),"existing persona collision")
            db.execute("INSERT INTO canon VALUES(?,?,?,?,?,?)", (ident,kind,ver,body,key,rev))
            if kind in additions:
                additions[kind].append(json.loads(body))
            if kind == "route":
                db.executemany("INSERT INTO edge VALUES(?,?,?)",edges(json.loads(body)))
            elif kind == "quest":
                db.execute("INSERT INTO arc(id,status) VALUES(?,'dormant')", (ident,))
        if catalogue:
            author.author_import(db,catalogue,nested=True)
        scope.pin(db,pack)
        if pack["synthetic"] or kernel.active(db):   # an edition appended to a live campaign arms like synthetic play
            timeline.initialize(db,additions)
        scope.rotate(db)
        if not nested:
            db.commit()
    except BaseException:
        if not nested:
            db.rollback()
        raise
    return report


def branch(db, destination, baseline=None):
    """Fork the selected timeline or rebuild a clean staging database from a specific edition."""
    import os, tempfile, uuid
    from pathlib import Path
    from . import portable
    target = Path(destination)
    require(not target.exists(),"fresh destination required")
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        path = Path(tmp)/"branch"
        kernel.init(path, kernel.state(db)["mode"] == "synthetic")
        copy = kernel.connect(path)
        try:
            if baseline is None:
                db.backup(copy)
                copy.execute("UPDATE state SET save_uid=?", (uuid.uuid4().hex,))
            else:
                row = db.execute("SELECT body FROM edition WHERE revision=?", (baseline,)).fetchone()
                require(row,"unknown baseline")
                from . import scope
                for edition in db.execute("SELECT revision,body FROM edition WHERE revision<=? ORDER BY revision",(baseline,)):
                    source=scope.sources(db,edition["revision"])
                    install(copy,json.loads(edition["body"]),catalogue=source,reconstruct=True)
            state = portable.validate(copy)
        finally:
            copy.close()
        os.link(path,target)
        return state


def audit(db,migrating=False):
    previous = set()
    prior = None
    base = None
    for row in db.execute("SELECT * FROM edition ORDER BY revision"):
        pack = json.loads(row["body"])
        validate(pack)
        current = set(entries(pack))
        foundation = [pack[k] for k in ("clock","concept","tone","technology","magic","contemporary")]
        require(base is None or foundation == base,"world foundation changed")
        base = foundation
        require(pack["stage"] == "reviewed" and pack["world"] == row["world"] and pack["revision"] == row["revision"]
                and pack["synthetic"] == (kernel.state(db)["mode"] == "synthetic") and previous <= current
                and (not prior or prior["world"] == row["world"] and prior["revision"]+1 == row["revision"]),
                "invalid edition chain")
        for identity,kind,version,body in current-previous:
            require(db.execute("SELECT 1 FROM canon WHERE id=? AND edition=? AND world=?",
                    (identity,row["revision"],row["world"])).fetchone(),"wrong introduction edition")
        previous, prior = current, row
    require(previous == set(map(tuple,db.execute("SELECT id,kind,version,body FROM canon"))), "canon mismatch")
    expected = {e for r in db.execute("SELECT body FROM canon WHERE kind='route'") for e in edges(json.loads(r[0]))}
    require(expected == set(map(tuple,db.execute("SELECT * FROM edge"))), "route index mismatch")
    from . import stories
    stories.audit(db)
    if db.execute("PRAGMA user_version").fetchone()[0]>=8:
        from . import scope,timeline,atlas
        scope.audit(db)
        timeline.audit(db,migrating)
        atlas.audit(db)
