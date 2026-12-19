"""System XII. Coordinate geometry never creates a connection or sets travel time."""
from html import escape
from . import characters, encounter, kernel, world
from .resolution import boolean, fields, integer, require


def discover(db, actor, key, degree):
    world.item(db,key)
    require(degree in world.DEGREES[1:], "unknown discovery stage")
    db.execute("INSERT INTO discovery VALUES(?,?,?) ON CONFLICT(viewer,item) DO UPDATE SET degree=max(degree,excluded.degree)",
               (actor,key,world.DEGREES.index(degree)))


def known(db, viewer, key):
    return viewer is None or db.execute("SELECT 1 FROM discovery WHERE viewer=? AND item=?", (viewer,key)).fetchone()


def routes(db, origin, viewer=None, after="", limit=25):
    if viewer is not None:
        require(known(db,viewer,origin), "unknown location")
    found = []
    # Bound work even at a hub with thousands of concealed exits.
    for row in db.execute("SELECT * FROM edge WHERE origin=? AND route>? ORDER BY route LIMIT ?",
                          (origin,after,integer(limit,1,100))):
        if known(db,viewer,row["route"]) and known(db,viewer,row["destination"]):
            route = world.item(db,row["route"])
            found.append({k:route[k] for k in ("id","name","modes","distance_m","terrain")} |
                         dict(destination=row["destination"]))
    return found


def plan(db, actor, route, mode, weather_percent=100, vessel_km_day=None, pace="standard"):
    sheet = characters.load(db,actor)
    encounter.living(sheet,True)
    here = sheet["place"]["id"]
    link = db.execute("SELECT destination FROM edge WHERE origin=? AND route=?", (here,route)).fetchone()
    require(link, "route unavailable in this direction")
    data = world.item(db,route,"route")
    require(mode in data["modes"] and pace in ("detailed","standard","accelerated","established"), "unsupported mode or pace")
    if pace == "established":
        require(db.execute("SELECT 1 FROM discovery WHERE viewer=? AND item=? AND degree>=3", (actor,route)).fetchone(),
                "route not established")
    if mode in world.VESSELS:
        speed = integer(vessel_km_day,*world.VESSELS[mode])
    else:
        require(vessel_km_day is None, "vessel speed inapplicable")
        speed = world.SPEED[mode]
    weather = db.execute("SELECT value,until_at FROM local_state WHERE item=? AND feature='weather'",
                         (world.item(db,here)["region"],)).fetchone()
    if weather and weather["until_at"] > kernel.state(db)["seconds"]:
        require(int(weather["value"]) == weather_percent, "inconsistent regional weather")
    denominator = speed * 1000 * world.TERRAIN[data["terrain"]] * integer(weather_percent,1,100)
    seconds = (data["distance_m"]*86400*10000 + denominator-1)//denominator
    return dict(destination=link[0],seconds=integer(seconds,1),distance_m=data["distance_m"])


def locate(db, actor, destination):
    sheet = characters.load(db,actor)
    place = world.item(db,destination,"place")
    sheet["place"] = dict(id=destination,version=place["version"])
    sheet["rest_until"] = None
    encounter.save(db,actor,sheet)
    discover(db,actor,destination,"discovered")


def travel(db, a, event):
    fields(a, ("op","actor","route","mode"), ("weather_percent","vessel_km_day","pace","background"))
    actor = a["actor"]
    require(not db.execute("SELECT active FROM encounter_guard").fetchone()[0], "travel during combat")
    require(not db.execute("SELECT 1 FROM journey WHERE actor=?", (actor,)).fetchone(), "already travelling")
    terms = plan(db,**{k:v for k,v in a.items() if k not in ("op","background")})
    due = integer(kernel.state(db)["seconds"] + terms["seconds"])
    db.execute("INSERT INTO scheduled VALUES(?,?,?,0,0,0)", (event,due,"Arrival"))
    db.execute("INSERT INTO journey VALUES(?,?,?,?,?,?)", (actor,a["route"],terms["destination"],due,event,a["mode"]))
    sheet = characters.load(db,actor)
    sheet["rest_until"] = None
    encounter.save(db,actor,sheet)
    discover(db,actor,a["route"],"discovered")
    if boolean(a.get("background",False)):
        return {"concealed":True}
    out = kernel.advance(db,terms["seconds"])
    out["arrived"] = not db.execute("SELECT 1 FROM journey WHERE actor=?", (actor,)).fetchone()
    return out


def render(db, layer, items, viewer=None):
    """Explicit scope for both previews and player maps. No hidden names in SVG metadata."""
    frame = world.item(db,layer,"layer")
    require(isinstance(items,list) and len(items)<=500, "select at most 500 map items")
    selected = {k:world.item(db,k) for k in items if known(db,viewer,k)}
    nodes = {k:x for k,x in selected.items() if x.get("layer")==layer and "point" in x}
    lines, polygons = [], []
    for key,x in selected.items():
        kind = db.execute("SELECT kind FROM canon WHERE id=?", (key,)).fetchone()[0]
        if kind=="region" and x["layer"]==layer:
            polygons.append(x["boundary"])
        if kind=="route" and x["origin"] in nodes and x["destination"] in nodes:
            coords = [nodes[x[side]]["point"] for side in ("origin","destination")]
            lines.append((x.get("geometry",coords),x["direction"]=="forward"))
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
    for n in nodes.values():
        x,y = xy(n["point"])
        svg.append(f'<circle cx="{x}" cy="{y}" r="5" fill="#143a41"/><text x="{x+8}" y="{y-9}" fill="#143a41">{escape(n["name"])}</text>')
    svg.append(f'<text x="32" y="496">Grid in {frame["unit"]} · {frame["axes"]}</text></svg>')
    return "".join(svg)


def calendar(db, key):
    record = world.item(db,key,"calendar")
    days, seconds = divmod(kernel.state(db)["seconds"],86400)
    years, offset = divmod(days,sum(m["days"] for m in record["months"]))
    for i,m in enumerate(record["months"],1):
        if offset < m["days"]:
            return dict(year=record["epoch_year"]+years,month=m["name"],day=offset+1,season=m["season"],
                        seconds=seconds,festivals=[f["name"] for f in record["festivals"] if f["month"]==i and f["day"]==offset+1])
        offset -= m["days"]
