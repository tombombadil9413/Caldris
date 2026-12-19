"""Privileged authoring previews over a selected set of pinned route records."""
import heapq
from html import escape
from .kernel import lookup,require


def preview(db,q):
    routes=[lookup(db,r["id"],r["version"]) for r in q["routes"]]
    require(len(routes)<=500 and all(r["kind"]=="route" for r in routes),"expected scoped routes")
    pts={}
    edges=[]
    graph={}
    for route in routes:
        data=route["data"]
        pair=[]
        for ref in data["endpoints"]:
            p=lookup(db,ref["id"],ref["version"])
            k=p["id"]
            require(k not in pts or pts[k]==p,"mixed place revisions")
            pts[k]=p
            pair.append(k)
        a,b=pair
        edges.append((a,b))
        if q["mode"] in data["modes"]:
            graph.setdefault(a,[]).append((data["distance_m"],b))
            graph.setdefault(b,[]).append((data["distance_m"],a))
    require(q["from"] in pts and q["to"] in pts,"unknown endpoint")
    todo=[(0,q["from"],[])]
    seen=set()
    distance=None
    path=[]
    while todo:
        cost,node,via=heapq.heappop(todo)
        if node in seen: continue
        seen.add(node)
        if node==q["to"]:
            distance,path=cost,via+[node]
            break
        for length,target in graph.get(node,[]):
            if target not in seen: heapq.heappush(todo,(cost+length,target,via+[node]))
    xy={k:(p["data"]["x_km"],p["data"]["y_km"]) for k,p in pts.items()}
    xs,ys=zip(*xy.values())
    scale=min(560/max(1,max(xs)-min(xs)),320/max(1,max(ys)-min(ys)))
    coords={k:(30+(x-min(xs))*scale,350-(y-min(ys))*scale) for k,(x,y) in xy.items()}
    svg=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 390">']
    for a,b in edges:
        x,y=coords[a];u,v=coords[b]
        svg.append(f'<line x1="{x}" y1="{y}" x2="{u}" y2="{v}" stroke="gray"/>')
    for k,(x,y) in coords.items():
        svg.append(f'<circle cx="{x}" cy="{y}" r="3"/><text x="{x}" y="{y-6}">{escape(pts[k]["name"])}</text>')
    return {"distance_m":distance,"route":path,"svg":"".join(svg)+"</svg>"}
