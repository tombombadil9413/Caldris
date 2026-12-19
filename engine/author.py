"""Versioned staging format. Authored effects are data, never executed as code."""
import math
from .kernel import encode,label,fields,integer,require,lookup
from .resolution import CURRENTS

# Field -> portable primitive. Ref fields are pinned to a content revision.
TYPES={
    "spell":{"currents":"currents","tier":"tier","int_gate":"int","mp":"uint","target":"text","range":"text","area":"text","potency":"text","casting_time":"text","manifestation":"text","concentration":"bool","learning":"text","refined":"text","mastered":"text","defense":"text","limits":"text"},
    "perk":{"tree":"text","natural_minima":"stats","prerequisites":"refs","point_cost":"uint","trigger":"text"},
    "weapon":{"mass_g":"uint","price_c":"uint","damage":"dice","damage_type":"text","properties":"texts"},
    "armor":{"mass_g":"uint","price_c":"uint","dr":"uint","min_str":"int","properties":"texts"},
    "shield":{"mass_g":"uint","price_c":"uint","defense":"uint","min_str":"int"},
    "focus":{"mass_g":"uint","function":"text","reservoir_mp":"uint"},
    "enchantment":{"tier":"tier","item_capacity":"uint","wearer_load":"uint","power_source":"text"},
    "consumable":{"mass_g":"uint","price_c":"uint","potency":"text","uses":"positive"},
    "equipment":{"mass_g":"uint","price_c":"uint","properties":"texts"},
    "recipe":{"inputs":"quantities","outputs":"quantities","work_seconds":"positive","skill":"text","facility":"text"},
    "material":{"mass_g":"uint","price_c":"uint","properties":"texts"},
    "creature":{"attributes":"stats","attacks":"texts","resistances":"texts","habitat":"text","conduct":"text"},
    "ancestry":{"traits":"texts","limits":"text"},
    "calendar":{"origin":"text","day_seconds":"positive","months":"texts"},
    "place":{"x_km":"number","y_km":"number","terrain":"text","public_description":"text"},
    "route":{"endpoints":"places","distance_m":"positive","terrain":"text","modes":"texts"},
    "npc":{"voice":"text","motives":"texts","boundaries":"texts","home":"place"},
    "faction":{"objectives":"texts","seat":"place","members":"refs"},
    "quest":{"tier":"narrative_tier","truth":"text","motives":"texts","clues":"texts","alternatives":"texts","developments":"texts","consequences":"texts","reviews":"texts"},
    "secret":{"truth":"text","discovery_conditions":"texts"},
    "knowledge":{"subject":"ref","source":"text","certainty":"certainty","fact":"text"},
    "origin":{"spells":"refs","innate_minors":"refs","gear":"refs","places":"refs","ancestries":"refs"},
    "trade":{"description":"text"},
    "world":{"calendar":"calendar","regions":"refs","history":"texts","cultures":"texts","editorial_stage":"text"},
}
MECHANICAL=set(list(TYPES)[:13])
MECH={"requirements":"texts","costs":"texts","effects":"texts","conditions":"texts","activation":"text","duration":"text","scaling":"text","rounding":"text","stacking":"text","test_cases":"texts"}
BASE=("id","version","kind","name","tags","dependencies","data")


def validate_value(t,v,refs):
    if t=="text": label(v,4000)
    elif t=="texts":
        require(isinstance(v,list) and len(v)<=128,"expected text list")
        for x in v: label(x,4000)
    elif t in ("uint","positive","int","tier","narrative_tier"):
        bounds={"uint":(0,10**12),"positive":(1,10**12),"int":(-1000,1000),"tier":(0,5),"narrative_tier":(1,5)}
        integer(v,*bounds[t])
    elif t=="number": require(type(v) in (float,int) and math.isfinite(v),"finite coordinate required")
    elif t=="bool": require(type(v) is bool,"boolean required")
    elif t=="currents":
        require(isinstance(v,list) and 1<=len(v)<=8 and all(x in CURRENTS for x in v) and len(set(v))==len(v),"invalid currents")
    elif t=="stats":
        require(isinstance(v,dict) and v and set(v)<=set(("STR","AGI","VIT","INT","SPI","CHA")),"invalid attributes")
        for n in v.values(): integer(n,-3,7)
    elif t=="dice":
        fields(v,("count","sides"));integer(v["count"],1,100);integer(v["sides"],2,100)
    elif t=="certainty": require(v in ("firsthand","reported","rumored","inferred","unknown"),"invalid certainty")
    elif t in ("ref","place","calendar"):
        fields(v,("id","version"));refs.append((label(v["id"]),integer(v["version"],1),None if t=="ref" else t))
    elif t in ("refs","places","quantities"):
        require(isinstance(v,list),"expected references")
        if t=="places": require(len(v)==2 and v[0]!=v[1],"route requires two different endpoints")
        for entry in v:
            if t=="quantities":
                fields(entry,("entry","count"));integer(entry["count"],1);validate_value("ref",entry["entry"],refs)
            else: validate_value("ref" if t=="refs" else "place",entry,refs)
    else: raise ValueError("unknown field type")


def author_import(db,records):
    require(isinstance(records,list) and 0<len(records)<=10000,"invalid import batch")
    refs=[]
    origins=[]
    with_transaction=db.in_transaction
    require(not with_transaction,"import requires its own transaction")
    db.execute("begin immediate")
    try:
        for r in records:
            fields(r,BASE)
            ident=label(r["id"]); ver=integer(r["version"],1); kind=r["kind"]
            require(kind in TYPES,"unknown authoring kind")
            label(r["name"]);validate_value("texts",r["tags"],refs);validate_value("refs",r["dependencies"],refs)
            shape={**(MECH if kind in MECHANICAL else {}),**TYPES[kind]}
            options=("aptitude","bonuses") if kind=="perk" else ("price_c",) if kind=="focus" else ()
            fields(r["data"],shape,options)
            if kind=="focus" and "price_c" in r["data"]: integer(r["data"]["price_c"])
            if kind=="perk":
                if "aptitude" in r["data"]: require(r["data"]["aptitude"] in ("Kindled","Unkindled"),"invalid perk aptitude")
                bonuses=r["data"].get("bonuses",{})
                fields(bonuses,(),("hp","mp","sp","capacity","carry_kg","defense","magic_resistance"))
                for value in bonuses.values(): integer(value,0,1000)
            for field,typ in shape.items(): validate_value(typ,r["data"][field],refs)
            if kind=="spell":
                require(r["data"]["int_gate"]==(-3,-1,1,3,5,7)[r["data"]["tier"]],"tier INT gate mismatch")
            if kind=="origin": origins.append(r["data"])
            if kind=="calendar": require(r["data"]["day_seconds"]==86400,"24-hour day required")
            body=encode(r)
            old=db.execute("select body from content where id=? and version=?",(ident,ver)).fetchone()
            if old:
                require(old[0]==body,"revision is immutable")
                continue
            latest=db.execute("select c.kind,c.version from head join content c using(id,version) where id=?",(ident,)).fetchone()
            require((ver==1 if latest is None else latest["kind"]==kind and ver==latest["version"]+1),"invalid version sequence")
            db.execute("insert into content values(?,?,?,?)",(ident,ver,kind,body))
            db.execute("insert into head values(?,?) on conflict(id) do update set version=excluded.version",(ident,ver))
        for ident,ver,kind in set(refs):
            target=lookup(db,ident,ver)
            require(kind is None or target["kind"]==kind,"wrong reference kind")
        from .characters import GEAR, distinct, record
        for origin in origins:
            for field,kinds in (("spells",{"spell"}),("gear",GEAR),("places",{"place"}),("ancestries",{"ancestry"})):
                distinct(origin[field])
                for ref in origin[field]: record(db,ref,kinds)
            distinct(origin["innate_minors"])
            for ref in origin["innate_minors"]:
                require(ref in origin["spells"] and record(db,ref,{"spell"})["tier"]==0,"invalid innate minor")
        db.commit()
    except BaseException:
        db.rollback()
        raise
    return {"accepted":len(records)}
