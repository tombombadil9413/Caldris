"""Source to staging to handler crosswalk. Never execute an archived module."""
from collections import Counter, defaultdict
from decimal import Decimal
from zipfile import ZipFile
import csv
import json
from engine import kernel, spells
from run import check, sha

PACKS={"dm/Caldris-v0.2.zip":320,"review/Caldris-Perks-v0.1.zip":150,
       "review/Caldris-Equipment-Materials-v0.1.zip":330,
       "review/Caldris-Final-Catalogue-Additions-v0.1.zip":340,
       "review/Caldris-Enchantments-v0.1.zip":100}
U=10**6


def sources(lab):
    raw,owner,hashes={},{},{}
    for path,count in PACKS.items():
        file=lab.src/path
        hashes[path]=sha(file.read_bytes())
        with ZipFile(file) as z:
            names=z.namelist()
            manifest,=[n for n in names if n.lower()=="manifest.json"]
            meta=json.loads(z.read(manifest))
            pins=meta.get("files",meta.get("sha256",meta))
            check(len(names)==len(set(names)) and set(names)==set(pins)|{manifest},path)
            for n,h in pins.items():
                data=z.read(n)
                check(h==sha(data),n)
                if n.endswith(".json"):
                    js=json.loads(data,parse_float=Decimal)
                    items=js if isinstance(js,list) else js.get("records",js.get("entries",js.get("spells",[])))
                    for item in items:
                        k=item["id"]
                        check(k not in raw and item.get("revision",item.get("version"))==1,k)
                        raw[k],owner[k]=item,path
        check(list(owner.values()).count(path)==count,path)
        lab.emit(path,"member coverage, hashes, identity and version",members=len(pins),records=count,sha256=hashes[path])
    return raw,owner,hashes


def write(lab,name,rows):
    with (lab.out/name).open("x",newline="") as f:
        out=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
        out.writeheader()
        out.writerows(rows)


def key(ref):
    return ref["id"],ref["version"]


def run(lab):
    raw,owner,hashes=sources(lab)
    db=lab.checkpoint()
    docs={(k,v):json.loads(b) for k,v,b in db.execute("select id,version,body from content")}
    heads=dict(db.execute("select id,version from head"))
    db.close()
    prices=json.loads((lab.src/"catalogues/reference-prices-v2.json").read_text())
    expected={a["binding_technique_id"]:k for k,a in raw.items() if k.startswith("enchant.")}
    expected.update({a["production"]["recipe_id"]:k for k,a in raw.items() if k.startswith("consumable.")})
    check(len(expected)==180 and len(prices)==6 and set(heads)==set(raw)|set(expected) and
          set(docs)=={(k,1) for k in heads}|{(k,2) for k in prices},"identity coverage")
    path=lab.src/"review/m8/ledger.json"
    entries=json.loads(path.read_text()) if path.exists() else []
    ledger={key(e):e for e in entries}
    if entries:
        check(set(ledger)==set(docs) and len(entries)==len(docs),"ledger coverage")
    else:
        lab.emit("ledger","per-entry M8 ledger","blocked",reason="absent on baseline")
    mapper=None
    if (lab.src/"engine/catalogue_map.py").exists():
        from engine.catalogue_map import spell_program
        mapper=spell_program
    crosswalk,market,problems=[],[],defaultdict(list)
    signatures=defaultdict(list)
    graph={}
    def price(k):
        return docs[k,heads[k]]["data"]["price_c"]
    for (k,v),doc in sorted(docs.items()):
        def verify(test,label):
            if not test:
                problems[label].append(f"{k}@{v}")
        d,kind=doc["data"],doc["kind"]
        source=expected.get(k,k)
        a=raw[source]
        origin="derived" if k in expected else "authored"
        h=sha(kernel.encode(doc).encode())
        verify(key(doc)==(k,v) and heads[k]==1+int(k in prices),"revision")
        verify(all(key(x) in docs for x in doc["dependencies"]),"dependencies")
        if k in expected:
            verify(key(d.get("formula_source",d.get("binding_source")))==(source,1),"origin")
        elif v==1:
            copy=next(d[f] for f in ("authored","review_source","profile","catalogue_source","m6_source") if f in d)
            copy=json.loads(copy if isinstance(copy,str) else kernel.encode(copy),parse_float=Decimal)
            verify(a==copy,"source body")
        if k in prices:
            verify(d["price_c"]==prices[k]["approved" if v==2 else "prior"],"price")
        row=ledger.get((k,v),{})
        status=row.get("status","untracked")
        if row:
            verify(row["head"]==(heads[k]==v) and row["kind"]==kind and row["origin"]==origin and
                   row["source"]==owner[source] and row["source_sha256"]==hashes[owner[source]] and
                   h==row["row_sha256"] and row["dependencies"]==[f"{x['id']}@{x['version']}" for x in doc["dependencies"]],"ledger")
            for spec in row["tests"]:
                script,method=spec.split("::")
                verify(("def "+method.split(".")[-1]+"(") in (lab.src/"tests"/script).read_text(),"test reference")
        facet=""
        if kind=="spell":
            p=mapper(dict(id=k,version=v),d) if mapper else d.get("program")
            verify(0<=a["tier"]==d["tier"]<=5 and a["range_m"]==int(d["range"])>=0 and
                   a["target"] and a["effect"] and a["base_mp"]==d["mp"],"spell terms")
            if row:
                verify(bool(p)==(status in ("ready","tested")),"handler status")
            if p:
                spells.validate_program(p,d["tier"],d["concentration"])
                facet=p["effect"]["op"]
                signatures["base program",kernel.encode(p)].append(k)
                verify(p["range_m"]==a["range_m"],"program range difference")
            else:
                facet="blocked"
        if kind=="perk":
            graph[k]=[x["id"] for x in d["prerequisites"]]
            verify(all(-3<=x<=7 for x in d["natural_minima"].values()) and
                   sorted(graph[k])==sorted(a["prerequisites"]),"perk gate")
            facet="bonus" if d["bonuses"] else ""
        if kind=="enchantment":
            verify(d["item_capacity"]==a["item_capacity_cost"]==[1,2,4,6,9,12][d["tier"]] and
                   d["wearer_load"]==a["personal_arcane_load"]["load"] and
                   (a["vessel_category"]!="weapon" or d["wearer_load"]==0),"capacity")
            verify(all(docs[x,1]["kind"]=="spell" for x in a["spell_inspiration_ids"]),"spell reference")
        if kind=="consumable" and a["scroll_spell_id"]:
            verify(docs[a["scroll_spell_id"],1]["kind"]=="spell","scroll")
        if kind=="recipe":
            packaging=None
            if "binding_source" in d:
                items=a["binding"]["materials_provisional"]
            elif "formula_source" in d:
                items=a["production"]["ingredients"]
                packaging=a["production"]["packaging_item_id"]
            else:
                items=a["inputs"]
            wanted=Counter()
            for line in items:
                item=line["material_id"]
                verify(raw[item]["unit"]==line["unit"],"unit")
                wanted[item,1]+=line["quantity"]*U
            if packaging:
                wanted[packaging,1]+=U
            def quantities(lines):
                taken=Counter()
                for line in lines:
                    ref=key(line["entry"])
                    amount=line.get("micros",0)+line["count"]*U
                    verify(ref in docs and type(amount) is int and amount>0,"lot")
                    taken[ref]+=amount
                return taken
            inputs=quantities(d["inputs"])
            outputs=quantities(d["outputs"])
            verify(inputs==wanted,"input quantities")
            if "binding_source" not in d:
                wanted_out={(source,1):U} if "formula_source" in d else {(o["item_id"],1):o["quantity"]*U for o in a["outputs"]}
                verify(outputs==wanted_out,"batch output")
                cost=sum(price(x)*q for (x,_),q in inputs.items())
                sale=sum(price(x)*q for (x,_),q in outputs.items())
                market.append(dict(recipe=k,seconds=d["work_seconds"],input_microcopper=cost,
                                   retail_microcopper=sale,gross_microcopper=sale-cost,
                                   break_even_bp=(10000*cost+sale-1)//sale))
        if v==1 and origin=="authored":
            signatures["name",doc["name"].casefold()].append(k)
            for f in ("effect","effect_text"):
                if a.get(f):
                    signatures["effect",str(a[f])].append(k)
        crosswalk.append(dict(id=k,version=v,kind=kind,origin=origin,parent=source,head=int(heads[k]==v),
                              ledger=status,handler_facet=facet,limits="|".join(row.get("blocked") or []),
                              cited_tests=len(row.get("tests",[])),body_sha256=h))
    def closure(k,seen):
        check(k in graph and k not in seen,"missing/cyclic "+k)
        return {k}.union(*(closure(n,seen|{k}) for n in graph[k]))
    for k in graph:
        chain=closure(k,set())
        check(len({raw[x]["aptitude"] for x in chain}-{"Any"})<=1,"conflicting aptitude "+k)
    overlaps=[dict(field=f,ids=ids) for (f,_),ids in signatures.items() if len(ids)>1]
    write(lab,"crosswalk.csv",crosswalk)
    write(lab,"market.csv",market)
    lab.save("exceptions.json",dict(differences=problems,overlap_candidates=overlaps))
    lab.emit("crosswalk","source, identity, executable and ledger consistency","failure" if problems else "pass",
             differences={k:len(v) for k,v in problems.items()},overlap_clusters=len(overlaps),
             statuses=Counter(x["ledger"] for x in crosswalk),perks=len(graph),
             mapped=sum(x["kind"]=="spell" and x["handler_facet"]!="blocked" for x in crosswalk),
             partial=sum(bool(x["limits"]) for x in crosswalk if x["ledger"] in ("ready","tested")),
             at_or_below_materials={pct:sum(x["input_microcopper"]*100>=pct*x["retail_microcopper"] for x in market)
                                    for pct in [60,75,85,100]})
