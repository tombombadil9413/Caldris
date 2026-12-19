"""Generate structural examples for each contract; all examples are synthetic."""
import sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from engine.author import TYPES,MECH,MECHANICAL

ref=lambda k:{"id":"fixture."+k,"version":1}
def sample(t):
    return {"text":"Synthetic fixture field","texts":[],"coords":[],"bool":False,"positive":1,"uint":0,"int":0,"tier":1,"narrative_tier":1,"number":0,
            "currents":["Arcane"],"dice":{"count":1,"sides":4},"stats":{"STR":0},"refs":[],"ref":ref("place"),"places":[ref("place"),ref("place-b")],"place":ref("place"),"calendar":ref("calendar"),"quantities":[{"entry":ref("material"),"count":1}],"certainty":"firsthand"}[t]
def examples():
    records=[]
    for kind,types in TYPES.items():
        d={k:sample(v) for k,v in {**(MECH if kind in MECHANICAL else {}),**types}.items()}
        if kind=="perk": d["point_cost"]=1
        if kind=="calendar": d["day_seconds"]=86400
        if kind=="spell": d.update(int_gate=-1,mp=2)
        if kind=="route": d.update(distance_m=2000,modes=["walk"])
        r={**ref(kind),"kind":kind,"name":"Synthetic "+kind,"tags":["synthetic"],"dependencies":[],"data":d}
        records.append(r)
        if kind=="place": records.append({**r,"id":"fixture.place-b","name":"Synthetic B","data":{**d,"x_km":2}})
    return records
if __name__=="__main__":
    (ROOT/"authoring/synthetic.json").write_text(json.dumps(examples(),indent=2)+'\n')
