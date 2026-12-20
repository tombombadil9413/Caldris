"""Versioned staging format. Authored effects are data, never executed as code."""
import math
from . import quantities
from .kernel import encode,label,fields,integer,require,lookup
from .resolution import CURRENTS, identifier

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
                fields(entry,("entry","count"),("micros",));quantities.amount(entry);validate_value("ref",entry["entry"],refs)
            else: validate_value("ref" if t=="refs" else "place",entry,refs)
    else: raise ValueError("unknown field type")


def validate_record(r,refs):
    fields(r,BASE)
    ident=identifier(r["id"]); ver=integer(r["version"],1); kind=r["kind"]
    require(kind in TYPES,"unknown authoring kind")
    label(r["name"]);validate_value("texts",r["tags"],refs);validate_value("refs",r["dependencies"],refs)
    shape={**(MECH if kind in MECHANICAL else {}),**TYPES[kind]}
    options=("aptitude","bonuses","review_source") if kind=="perk" else ("price_c","charge_seconds_per_mp") if kind=="focus" else ("authored","program") if kind=="spell" else ()
    from .characters import GEAR
    from .professions import validate_contract
    data=r["data"]
    if kind in ("creature","ancestry") and "m6_source" in data:
        from .catalogue_integration import population_record
        import json
        from decimal import Decimal
        require(population_record(json.loads(data["m6_source"],parse_float=Decimal)) == r, "staged source mismatch")
        options+=("m6_source",)
    if kind in GEAR: options+=("profile","base_durability","volume_ml")
    if kind in ("enchantment","recipe","consumable"): options+=("catalogue_source",)
    if kind=="recipe": options+=("binding_source","formula_source")
    if kind=="material": options+=("sale_unit",)
    if kind=="equipment": options+=("container",)
    extras={"recipe":"production","consumable":"use","enchantment":"binding","equipment":"workshop"}
    if kind in extras: options+=(extras[kind],)
    fields(data,shape,options)
    if "sale_unit" in data:
        label(data["sale_unit"]);require(data.get("profile",{}).get("unit",data["sale_unit"])==data["sale_unit"],"conflicting material unit")
    if "volume_ml" in data: integer(data["volume_ml"],1)
    if "container" in data:
        caps=data["container"]
        fields(caps,("mass_g","volume_ml","spatial"))
        integer(caps["mass_g"],1);integer(caps["volume_ml"],1)
        require(type(caps["spatial"]) is bool,"invalid container type")
    if "base_durability" in data: integer(data["base_durability"],1)
    if "profile" in data:
        profile=data["profile"]
        require(profile["id"]==ident and profile["revision"]==ver and profile["name"]==r["name"],"equipment profile identity mismatch")
        if profile.get("base_durability") is not None: integer(profile["base_durability"],1)
        if "hands" in profile: integer(profile["hands"],0,2)
        if kind=="weapon" and "skill" in profile:
            require(profile["skill"] in ("bladed","blunt","polearms","archery","unarmed"),"unknown weapon proficiency")
        if kind=="material": integer(profile["item_capacity_adjustment"],-24,100)
        for field,target in (("default_material_id","material"),("ammunition_id","equipment")):
            if profile.get(field): refs.append((identifier(profile[field]),1,target))
    if kind in ("armor","shield") and data["min_str"] is None: shape=dict(shape);del shape["min_str"]

    if kind=="focus" and "charge_seconds_per_mp" in r["data"]: integer(r["data"]["charge_seconds_per_mp"],1)
    if kind=="focus" and "price_c" in r["data"]: integer(r["data"]["price_c"])
    if kind=="perk":
        if "review_source" in r["data"]:
            src=r["data"]["review_source"]
            require(src["id"]==ident and src["version"]==ver and src["implementation_status"]=="authoring_draft_not_executable" and src["natural_minima"]==r["data"]["natural_minima"],"invalid review record")
        if "aptitude" in r["data"]: require(r["data"]["aptitude"] in ("Kindled","Unkindled"),"invalid perk aptitude")
        bonuses=r["data"].get("bonuses",{})
        fields(bonuses,(),("hp","mp","sp","capacity","carry_kg","defense","magic_resistance","extra_concentration"))
        for value in bonuses.values(): integer(value,0,1000)
    for field,typ in shape.items(): validate_value(typ,r["data"][field],refs)
    validate_contract(kind,data,refs)
    if kind=="perk":
        require(len({p["id"] for p in r["data"]["prerequisites"]})==len(r["data"]["prerequisites"]),"duplicate perk prerequisite")
        integer(r["data"]["point_cost"],1)
        for ref in r["data"]["prerequisites"]:
            require(ref["id"]!=ident,"self prerequisite")
            refs.append((ref["id"],ref["version"],"perk"))
    if kind=="spell":
        from .spells import validate_program
        data=r["data"]
        require((data["tier"]==0)==(data["mp"]==0),"invalid tier cost")
        if "program" in data:
            validate_program(data["program"],data["tier"],data["concentration"])
            for discount in data["program"].get("discounts",[]):
                if discount["kind"]!="mastery": refs.append((identifier(discount["source"]["id"]),integer(discount["source"]["version"],1),discount["kind"]))
            for variant in data["program"].get("overcast",{}).values():
                ref=variant["perk"]
                refs.append((label(ref["id"]),integer(ref["version"],1),"perk"))
        if "authored" in data:
            a=data["authored"]
            require(a["visibility"]=="dm_only" and a["id"]==ident and a["revision"]==ver and a["currents"]==data["currents"] and a["tier"]==data["tier"] and a["base_mp"]==data["mp"],"authored metadata mismatch")

        require(r["data"]["int_gate"]==(-3,-1,1,3,5,7)[r["data"]["tier"]],"tier INT gate mismatch")
    
    if kind=="calendar": require(r["data"]["day_seconds"]==86400,"24-hour day required")
    return ident,ver,kind


def reference(db,ident,version):
    if db.execute("PRAGMA user_version").fetchone()[0]>=8:
        row=db.execute("SELECT kind FROM identity_ref WHERE id=? AND version=?",(ident,version)).fetchone()
        require(row,"unknown entry")
        return row
    return lookup(db,ident,version)


def author_import(db,records,*,nested=False):
    require(isinstance(records,list) and 0<len(records)<=10000,"invalid import batch")
    refs=[]
    origins=[]
    with_transaction=db.in_transaction
    require(with_transaction==nested,"wrong import transaction")
    if not nested: db.execute("begin immediate")
    try:
        for r in records:
            ident,ver,kind=validate_record(r,refs)
            if kind=="origin": origins.append(r["data"])
            if db.execute("PRAGMA user_version").fetchone()[0] >= 7:
                require(not db.execute("SELECT 1 FROM canon WHERE id=?", (ident,)).fetchone(), "ID shadows world record")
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
            target=reference(db,ident,ver)
            require(kind is None or target["kind"]==kind,"wrong reference kind")
        for origin in origins: validate_origin(db,origin)
        for r in records:
            validate_production_refs(db,r)
            if r["kind"]=="perk": validate_perk_graph(db,r)
        if not nested:
            if db.execute("PRAGMA user_version").fetchone()[0]>=8:
                from . import scope
                scope.rotate(db)
            db.commit()
    except BaseException:
        if not nested: db.rollback()
        raise
    return {"accepted":len(records)}

def validate_perk_graph(db,r):
    seen=set()
    def visit(entry,path):
        key=(entry["id"],entry["version"])
        require(key not in path,"cyclic perk prerequisites")
        if key in seen: return
        for ref in entry["data"]["prerequisites"]:
            child=lookup(db,ref["id"],ref["version"])
            require(child["kind"]=="perk","invalid prerequisite kind")
            visit(child,path|{key})
        seen.add(key)
    visit(r,set())


def audit_content(db):
    import json
    refs=[]
    for row in db.execute("select id,version,kind,body from content"):
        entry=json.loads(row["body"])
        require(validate_record(entry,refs)==tuple(row[:3]),"content identity mismatch")
        validate_production_refs(db,entry)
        if entry["kind"]=="perk": validate_perk_graph(db,entry)
        if entry["kind"]=="origin": validate_origin(db,entry["data"])
    for ident,version,kind in set(refs):
        target=reference(db,ident,version)
        require(kind is None or kind==target["kind"],"wrong authored dependency kind")
    require(not db.execute("select c.id from content c left join head h on c.id=h.id group by c.id having h.version is null or h.version!=max(c.version) or count(*)!=max(c.version) limit 1").fetchone(),"invalid catalogue revision chain")


def validate_origin(db,origin):
    from .characters import GEAR, distinct, record
    for field,kinds in (("spells",{"spell"}),("gear",GEAR),("places",{"place"}),("ancestries",{"ancestry"})):
        distinct(origin[field])
        for ref in origin[field]:
            data=record(db,ref,kinds)
            if field=="gear": require_available_output(data)
    distinct(origin["innate_minors"])
    for ref in origin["innate_minors"]:
        require(ref in origin["spells"] and record(db,ref,{"spell"})["tier"]==0,"invalid innate minor")

def validate_production_refs(db,entry):
    from .characters import GEAR,record
    data=entry["data"]
    if any(key in data for key in ("catalogue_source","formula_source","binding_source")):
        from .catalogue_integration import validate_source
        validate_source(db,entry)
    if entry["kind"]=="recipe":
        for line in data["inputs"]+data["outputs"]:
            quantities.validate(line,lookup(db,line["entry"]["id"],line["entry"]["version"]))
    if "m6_source" in data and entry["kind"]=="creature":
        from .catalogue_integration import validate_units, Decimal, json
        validate_units(db,json.loads(data["m6_source"],parse_float=Decimal)["harvest_candidates"])
    if "production" not in data: return
    plan=data["production"]
    if "composite" in plan:
        for line in [plan["composite"]["replaces"], *plan["composite"]["components"]]:
            material = lookup(db, **line["entry"])
            require(material["kind"] == "material", "expected composite material")
            quantities.validate(line, material)
    for line in plan.get("salvage", []):
        material = lookup(db, **line["entry"])
        require(material["kind"] == "material", "salvage only material")
        quantities.validate(line, material)
    if "risk" in plan:
        record(db, plan["risk"]["vessel"], GEAR)
    for line in data["outputs"]: require_available_output(record(db,line["entry"],GEAR))
    for line in data["inputs"]+data["outputs"]: record(db,line["entry"],GEAR)
    if plan["type"]=="alchemy":
        for line in data["outputs"]: record(db,line["entry"],{"consumable"})
    if plan["type"]=="enchant":
        from .bindings import definition
        binding = definition(db, plan["binding"])
        require(binding["tier"] == plan["tier"], "invalid recipe binding")
        if "catalogue_source" in binding:
            from .catalogue_integration import Decimal, json, material_lines
            terms = json.loads(binding["catalogue_source"], parse_float=Decimal)["binding"]
            require(data["inputs"] == material_lines(terms["materials_provisional"])
                    and data["work_seconds"] == terms["base_work_hours"] * 3600
                    and plan["base_dc"] == terms["completion_dc"] and plan["mp"] == terms["mana_cost_provisional"],
                    "catalogue binding recipe must use the pinned bill and terms")

def require_available_output(data):
    if "catalogue_source" in data and "uses" in data:
        import json
        require(not json.loads(data["catalogue_source"]).get("scroll_spell_id"),"stored spell requires reviewed scroll execution mapping")
