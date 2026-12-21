"""Pinned production recipes, material expenditure and persistent work."""
import uuid
from . import characters as c, equipment as eq, encounter as combat, kernel
from . import quantities as qty, bindings
from .resolution import ATTRIBUTES, boolean, fields, identifier, integer, label, require

ACTIONS={"move_item","transfer_item","wear_item","learn_recipe","start_project","work_project",
         "finish_project","resolve_project","use_item","unbind_item","set_binding","activate_binding"}
BINDING_MP = (1, 2, 4, 7, 11, 16)
QUALITY_DC=(-4,-2,0,3,6,9)
ALCHEMY_SECONDS=(900,1800,7200,21600,57600,144000)
ENCHANT_SECONDS=(1800,7200,21600,57600,144000,360000)
TIER_DC=(5,10,14,18,22,26)
ITEM_COST=(1,2,4,6,9,12)
WORKSHOP={"improvised":-2,"basic":0,"established":1,"advanced":2,"master":3}


def validate_contract(kind,data,refs):
    if "workshop" in data:
        w=data["workshop"]
        fields(w,("facility","grade","batch_limit"))
        label(w["facility"]);require(w["grade"] in WORKSHOP,"unknown workshop grade")
        integer(w["batch_limit"],1,10000)
    if "use" in data:
        use=data["use"]
        fields(use,("pool","count","sides","flat","rounding"))
        require(use["pool"] in ("hp","mp","sp") and use["rounding"] in ("up","down"),"invalid consumable effect")
        integer(use["count"],0,100);integer(use["sides"],2,100);integer(use["flat"],0,1000)
        require(data["uses"]==1,"only single-use consumables mapped")
    if "binding" in data:
        b=data["binding"]
        fields(b,("scope","group"),("attribute","bonus","damage_flat","toggle","kindled_only","protected","energy","control_dc"))
        if "energy" in b:
            require(b["scope"] == "wearer" and b.get("toggle") is True, "activation needs switchable wearer effect")
            bindings.validate_energy(b["energy"])
        if "control_dc" in b:
            require("energy" in b, "activation required")
            integer(b["control_dc"], 1, 100)
        for flag in ("toggle", "kindled_only", "protected"):
            if flag in b: boolean(b[flag])
        require(b["scope"] in ("wearer","intrinsic"),"unknown binding scope")
        identifier(b["group"])
        cost=ITEM_COST[data["tier"]]
        require(data["item_capacity"]==cost or data["tier"]==5 and data["item_capacity"]>=cost,"invalid binding cost")
        if b["scope"]=="wearer":
            require(b.get("attribute") in ATTRIBUTES and "damage_flat" not in b and data["wearer_load"]==data["item_capacity"],"invalid wearer effect")
            integer(b["bonus"],1,99)
        else:
            require(data["wearer_load"]==0 and "attribute" not in b and "bonus" not in b,"invalid intrinsic effect")
            integer(b["damage_flat"],1,1000)
    if "production" not in data: return
    p=data["production"]
    fields(p,("type","attribute","base_dc","quality_limit","mp","tier","severe","exceptional","extraordinary"),("binding","repair_points","vessel_entry","risk","salvage","composite"))
    typ=p["type"];tier=integer(p["tier"],0,5)
    require(typ in ("craft","alchemy","enchant","repair") and p["attribute"] in ATTRIBUTES and p["quality_limit"] in eq.QUALITIES,"invalid production terms")
    integer(p["mp"]);integer(p["base_dc"],1,100)
    require(p["severe"]=="lose_inputs" and p["exceptional"] in ("target","improve") and p["extraordinary"] in ("target","improve"),"unmapped production outcome")
    require(data["inputs"] and bool(data["outputs"])==(typ in ("alchemy","craft")),"missing inputs or invalid outputs")
    for key in ("inputs","outputs"):
        c.distinct([q["entry"] for q in data[key]])
    if "composite" in p:
        spec = p["composite"]
        fields(spec, ("replaces", "components", "properties", "quality_limit"))
        require(typ == "craft" and "salvage" not in p, "requires a separate salvage bill")
        require(spec["replaces"] in data["inputs"], "provide the exact equivalent input")
        require(spec["quality_limit"] in eq.QUALITIES and eq.QUALITIES.index(spec["quality_limit"]) <=
                eq.QUALITIES.index(p["quality_limit"]), "invalid composite quality")
        require(isinstance(spec["properties"], list) and spec["properties"], "declare composite properties")
        for prop in spec["properties"]:
            label(prop)
        require(isinstance(spec["components"], list) and len(spec["components"]) >= 2, "missing components")
        c.distinct([x["entry"] for x in spec["components"]])
        for component in spec["components"]:
            fields(component, ("entry", "count"), ("micros",))
            fields(component["entry"], ("id", "version"))
            require(component["entry"] != spec["replaces"]["entry"], "circular substitution")
            qty.amount(component)
            refs.append((identifier(component["entry"]["id"]), integer(component["entry"]["version"], 1), "material"))
    if "risk" in p:
        require(typ == "enchant", "risk must specify an enchantment")
        bindings.validate_risk(p["risk"], refs)
    if "salvage" in p:
        require(isinstance(p["salvage"], list) and p["salvage"], "salvage schedule required")
        c.distinct([x["entry"] for x in p["salvage"]])
        for line in p["salvage"]:
            fields(line, ("entry","count"), ("micros",))
            require(any(x["entry"] == line["entry"] and qty.amount(line) <= qty.amount(x) for x in data["inputs"]),
                    "salvage exceeds consumed materials")
    require(("binding" in p)==(typ=="enchant"),"unexpected binding")
    require(("repair_points" in p)==(typ=="repair") and ("vessel_entry" in p)==(typ=="repair"),"invalid repair terms")
    if typ=="repair":
        integer(p["repair_points"],1)
        ref=p["vessel_entry"];fields(ref,("id","version"))
        refs.append((identifier(ref["id"]),integer(ref["version"],1),None))
    if typ in ("alchemy","enchant"):
        require(p["attribute"]=="INT" and data["skill"]==("Alchemy" if typ=="alchemy" else "Enchanting"),"wrong magical trade")
        expected=(ALCHEMY_SECONDS if typ=="alchemy" else ENCHANT_SECONDS)[tier]
        require(data["work_seconds"]==expected or tier==5 and data["work_seconds"]>=expected,"incorrect tier work time")
        require(p["base_dc"]==TIER_DC[tier] or tier==5 and p["base_dc"]>=26,"incorrect tier DC")
    if typ=="enchant":
        ref=p["binding"];fields(ref,("id","version"))
        refs.append((identifier(ref["id"]),integer(ref["version"],1),"enchantment"))
        require(p["mp"]>0,"binding needs mana")


def recipe(db,ref):
    data=c.record(db,ref,{"recipe"})
    if "production" not in data:
        from .catalogue_map import production_plan
        formula=c.record(db,data["formula_source"],{"consumable"}) if "formula_source" in data else None
        plan=production_plan(ref,data,formula)
        if plan:  # a reviewed catalogue mapping supplies the plan; the authored row stays the source
            data=dict(data,production=plan,requirements=[])
            validate_contract("recipe",data,[])
    require("production" in data and not data["requirements"],"recipe needs executable terms")
    return data


def consumable(ref,data):
    """The executable terms of a consumable: an authored M4 use, or a reviewed catalogue program (batch P3)."""
    if "catalogue_source" not in data and "use" in data:
        return dict(use=data["use"],blocked={})
    from .catalogue_map import consumable_program
    return consumable_program(ref,data)


def consumable_effect(db,ident,ref,channel,power,seconds):
    """QA-007: each dose keeps its own expiry; identical enhancements do not stack because protection() projects
    only the strongest active consumable effect per channel, and a check effect is claimed once per source."""
    key=uuid.uuid4().hex
    db.execute("insert into scheduled(id,due,prompt,decision,visible) values(?,?,?,0,0)",(key,kernel.state(db)["seconds"]+integer(seconds,1),"Private effect expires"))
    db.execute("insert into effect values(?,?,?,?,?,?,?,?,?)",(key,ident,ident,ref["id"],ref["version"],channel,power,0,key))
    return key


def station(db,actor,key,data,batch):
    line=eq.lot(actor,key)
    require(eq.where(line) in eq.ON_BODY and line.get("condition",1)>0,"workshop unavailable")
    w=c.record(db,line["entry"],{"equipment"}).get("workshop",{})
    require(w.get("facility")==data["facility"] and batch<=w["batch_limit"],"facility or batch capacity mismatch")
    return w


def resources_for_work(db, actor, project, data):
    workshop = station(db, actor, project["station"], data, project["batch"])
    if project["vessel"] is not None:
        vessel = eq.lot(actor, project["vessel"])
        require(eq.where(vessel) in eq.ON_BODY and vessel.get("condition", 1) > 0, "vessel unavailable")
    return workshop


def duration(data,batch):
    if data["production"]["type"]=="alchemy":
        return ((data["work_seconds"]*(5+3*(batch-1))+299)//300)*60
    return data["work_seconds"]*batch


def repair_duration(db, data, treatment):
    """Resin applies once to a compatible ordinary repair with an exactly representable work interval."""
    from .catalogue_map import repair_resin
    plan = data["production"]
    require(plan["type"] == "repair" and plan["mp"] == 0, "resin requires an ordinary repair")
    repair_resin(treatment, c.record(db, treatment, {"consumable"}))
    item = c.record(db, plan["vessel_entry"], c.GEAR - {"consumable", "material"})
    material = item.get("profile", {}).get("default_material_id")
    require(material, "repair target needs an authored inorganic material")
    profile = c.record(db, {"id": material, "version": 1}, {"material"})["profile"]
    require(profile["category"] in ("crystal", "metal", "mineral"), "repair target needs an authored inorganic material")
    seconds = duration(data, 1)
    require(seconds % 4 == 0, "resin work interval is not a whole number of seconds")
    return seconds * 3 // 4


def debit(db,actor,data,batch,station_id,vessel,reservoirs=()):
    for needed in data["inputs"]:
        remaining=qty.amount(needed)*batch
        for g in list(actor["gear"]):
            if g["entry"]!=needed["entry"] or eq.where(g) not in {"carried","pouch","backpack"}: continue
            if any(p["status"] in ("working", "choice") and eq.identity(g) in (p["station"], p["vessel"])
                   for p in actor.get("projects", {}).values()):
                continue
            if eq.identity(g) in (station_id,vessel) or g.get("enchants") or eq.identity(g) in actor.get("charges",{}): continue
            n=min(remaining,qty.amount(g))
            eq.take_subunits(actor,g,n);remaining-=n
            if not remaining: break
        require(remaining==0,"insufficient usable ingredients")
    plan = data["production"]
    mp = BINDING_MP[plan["tier"]] if plan["type"] == "enchant" else plan["mp"] * batch
    draws = {}
    if reservoirs:
        # R-M8-07(c): an alchemy bill may draw on declared, accessible precharged reservoirs first (each with an
        # explicit limit), then personal MP. Never vitality; no ambient or remote mana.
        require(plan["type"] == "alchemy" and mp, "reservoirs fund only a magical alchemy bill")
        draws, mp = combat.reservoir_draws(actor, reservoirs, mp)
    require(not mp or mp<=(actor["resources"]["mp"] or 0),"insufficient personal mana")
    for focus, charge in draws.items(): actor["charges"][focus] -= charge
    if mp: actor["resources"]["mp"]-=mp
    return mp + sum(draws.values())


def start(db,actor,a):
    key=identifier(a["project"])
    projects=actor.setdefault("projects",{})
    require(key not in projects and a["recipe"] in actor.get("recipes",[]),"unknown recipe or used project id")
    data=recipe(db,a["recipe"]);p=data["production"]
    batch=integer(a["batch"],1,10000)
    station(db,actor,a["station"],data,batch)
    quality=a["quality"]
    require(quality in eq.QUALITIES and eq.QUALITIES.index(quality)<=eq.QUALITIES.index(p["quality_limit"]),"material quality limit")
    vessel=a.get("vessel")
    if p["type"]=="enchant":
        item=eq.lot(actor,vessel)
        require(batch==1 and eq.where(item) in eq.ON_BODY and qty.amount(item)==qty.SCALE and item.get("condition",1)>0 and actor["aptitude"]=="Kindled" and combat.rank(actor,"Enchanting")>0,"ineligible enchanter or vessel")
        require(actor["stats"]["INT"]>=(-3,-1,1,3,5,7)[p["tier"]],"binding INT gate")
        binding = bindings.definition(db, p["binding"])
        require(binding["tier"] == p["tier"], "binding recipe mismatch")
        bindings.require_vessel(db, item, binding)
        require(all(ref["id"]!=p["binding"]["id"] for ref in item.get("enchants",[])),"binding already present on vessel")
        used=sum(c.record(db,ref,{"enchantment"})["item_capacity"] for ref in item.get("enchants",[]))
        for ref in item.get("enchants", []):
            prior = bindings.definition(db, ref)["binding"]
            require(any(prior.get(field) != binding["binding"].get(field) for field in ("group","scope","attribute")),
                    "same family already bound")
        excess = used + binding["item_capacity"] - eq.item_info(db,item)["capacity"]
        if excess > 0:
            bindings.experiment(db, item, p, excess, a.get("accept_risk"))
        else:
            require("risk" not in p, "wrong procedure for this capacity")
        require(quality==item.get("quality","standard"),"use existing vessel quality")
    elif p["type"]=="repair":
        item=eq.lot(actor,vessel)
        info=eq.item_info(db,item)
        require(batch==1 and item["entry"]==p["vessel_entry"] and eq.where(item) in eq.ON_BODY and qty.amount(item)==qty.SCALE and
                info["condition"] is not None and 0<info["condition"]<info["maximum"] and info["quality"]==quality,"unsuitable repair target")
    else: require(vessel is None,"unexpected vessel")
    if vessel is not None:
        require(not any(proj["vessel"]==vessel and proj["status"] in ("working","choice") for proj in projects.values()),"vessel already committed")
    composite = boolean(a.get("composite", False))
    if composite:
        spec = p.get("composite")
        require(spec and eq.QUALITIES.index(quality) <= eq.QUALITIES.index(spec["quality_limit"]), "unavailable composite")
        inputs = [line for line in data["inputs"] if line != spec["replaces"]] + spec["components"]
        data = dict(data, inputs=inputs)
    required = duration(data, batch)
    resin = None
    if "resin" in a:
        resin = eq.lot(actor, identifier(a["resin"]))
        require(eq.where(resin) in eq.HAND | {"carried", "pouch"} and eq.identity(resin) not in (a["station"], vessel),
                "resin lot is not accessible")
        required = repair_duration(db, data, resin["entry"])
        eq.take(actor, resin, 1)
    spent = debit(db,actor,data,batch,a["station"],vessel,a.get("reservoirs",()))
    project=dict(recipe=a["recipe"],station=a["station"],batch=batch,quality=quality,vessel=vessel,
                 required=required,worked=0,status="working")
    if resin is not None:
        project["resin"] = resin["entry"]
    if composite:
        project["composite"] = True
    if "risk" in p:
        project["risk_consent"] = True
    projects[key]=project
    return dict(project=key,required_seconds=project["required"],spent_mp=spent)


def complete(db,actor,key,project,data,quality):
    if project["vessel"] is not None:
        g=eq.lot(actor,project["vessel"])
        require(eq.where(g) in eq.ON_BODY and g.get("condition",1)>0,"vessel unavailable")
        if data["production"]["type"]=="repair":
            require(g["entry"]==data["production"]["vessel_entry"],"repair vessel mismatch")
            eq.condition(db,g,{"op":"repair","points":data["production"]["repair_points"]})
        else:
            plan = data["production"]
            binding = plan["binding"]
            g.setdefault("enchants", []).append(binding)
            if bindings.definition(db, binding)["binding"].get("energy"):
                g.setdefault("energy", {})[binding["id"]] = bindings.new_state(db)
            if "risk" in plan:
                g["experiment"] = dict(recipe=project["recipe"], result="bound", instability=plan["risk"]["instability"])
                project["risk_result"] = "bound"
    else:
        for i,output in enumerate(data["outputs"]):
            actor["gear"].append(qty.put(dict(lot="output/"+key+"/"+str(i),entry=output["entry"],quality=quality),qty.amount(output)*project["batch"]))
    project.update(status="complete",quality=quality)


def project_action(db,actor,a,rolls):
    key=identifier(a["project"]);project=actor.get("projects",{}).get(key)
    require(project,"unknown project")
    data=recipe(db,project["recipe"]);p=data["production"]
    w=resources_for_work(db, actor, project, data)
    if a["op"]=="work_project":
        require(project["status"]=="working" and project["worked"]<project["required"],"project has no work due")
        requested=integer(a["seconds"],1)
        start=kernel.state(db)["seconds"]
        result=kernel.advance(db,min(requested,project["required"]-project["worked"]))
        elapsed=result["seconds"]-start
        project["worked"]+=elapsed
        actor["rest_until"]=None
        return {**result,"worked":project["worked"],"required":project["required"]}
    if a["op"]=="resolve_project":
        require(project["status"]=="choice","no pending project choice")
        if a["choice"]=="rework":
            extension=(duration(data,project["batch"])*project["extension_percent"]+99)//100
            project.update(required=project["required"]+extension,status="working")
        else:
            require(a["choice"]=="lower" and p["type"]=="craft" and a.get("quality") in eq.QUALITIES and eq.QUALITIES.index(a["quality"])<eq.QUALITIES.index(project["quality"]),"choose a lower feasible quality")
            complete(db,actor,key,project,data,a["quality"])
        del project["extension_percent"]
    else:
        require(project["status"]=="working" and project["worked"]==project["required"],"work incomplete")
        attr=p["attribute"]
        q=eq.QUALITIES.index(project["quality"])
        aid=0
        if p["type"]=="enchant":  # an enchanting focus of the binding's currents aids the binding check
            import json as _json
            b=c.record(db,p["binding"],{"enchantment"})
            currents=_json.loads(b["catalogue_source"])["currents"] if "catalogue_source" in b else b.get("currents",[])
            aid=eq.focus_bonus(db,actor,"enchanting",currents)
        if "resin" in project and "last_degree" not in project:
            aid += 2  # The one authored check; subsequent rework uses its ordinary interval and check.
        quality_dc=QUALITY_DC[q] if p["type"] in ("craft","alchemy") else 0
        if mundane_object(db,data):
            # M8.1 perks: Methodical Craftsman (+2; the known recipe and validated station are the design and tools),
            # Master Artisan (superior and masterwork modifiers only).
            aid+=c.perk_effect(db,actor,"mundane_craft_check")
            if eq.QUALITIES[q] in ("superior","masterwork"):
                quality_dc-=c.perk_effect(db,actor,"mundane_craft_quality_dc_reduction")
        check=rolls.check("Complete production",attr,c.derived(db,actor)["effective"][attr],combat.rank(actor,data["skill"]),
                          WORKSHOP[w["grade"]]+aid,p["base_dc"]+quality_dc)  # R-M8-07(b)
        degree=check["degree"]
        if degree=="severe failure":
            project["status"] = "failed"
            for i, line in enumerate(p.get("salvage", [])):
                recovered = dict(lot=f"salvage/{key}/{i}", entry=line["entry"])
                actor["gear"].append(qty.put(recovered, qty.amount(line) * project["batch"]))
            if "risk" in p:
                project["risk_result"] = p["risk"]["severe"]
                if project["risk_result"] == "destroy":
                    actor["gear"].remove(eq.lot(actor, project["vessel"]))
                    actor.get("charges", {}).pop(project["vessel"], None)
        elif degree in ("near success","failure"):
            project.update(status="choice",extension_percent=10 if degree=="near success" else 25)
        else:
            improve=degree in ("extraordinary success","exceptional success") and p[degree.split()[0]]=="improve"
            ceiling = p["composite"]["quality_limit"] if project.get("composite") else p["quality_limit"]
            target=min(q+int(improve),eq.QUALITIES.index(ceiling))
            complete(db,actor,key,project,data,eq.QUALITIES[target])
        project["last_degree"]=degree
    return dict(project)


def mundane_object(db,data):
    """A mundane non-consumable craft: a craft recipe with no mana whose every output is not a consumable."""
    p=data["production"]
    return p["type"]=="craft" and not p["mp"] and bool(data.get("outputs")) and all(
        kernel.lookup(db,o["entry"]["id"],o["entry"]["version"])["kind"]!="consumable" for o in data["outputs"])


def validate_projects(db,actor):
    recipes=actor.get("recipes",[])
    c.distinct(recipes)
    for ref in recipes: recipe(db,ref)
    assignment=actor.get("assigned_work")
    if assignment:
        fields(assignment,("project","since","due"))
        proj=actor["projects"].get(assignment["project"])
        require(proj and proj["status"]=="working","missing assigned project")
        resources_for_work(db, actor, proj, recipe(db, proj["recipe"]))
        since=integer(assignment["since"],0,kernel.state(db)["seconds"])
        integer(assignment["due"], max(since + 1, kernel.state(db)["seconds"]), since+proj["required"]-proj["worked"])
    for key,proj in actor.get("projects",{}).items():
        identifier(key)
        fields(proj,("recipe","station","batch","quality","vessel","worked","required","status"),("last_degree","extension_percent","risk_consent","risk_result","composite","resin"))
        require(proj["recipe"] in recipes and proj["quality"] in eq.QUALITIES,"invalid project terms")
        data=recipe(db,proj["recipe"])
        if boolean(proj.get("composite", False)):
            spec = data["production"].get("composite")
            require(spec and eq.QUALITIES.index(proj["quality"]) <= eq.QUALITIES.index(spec["quality_limit"]), "invalid composite")
        risk = data["production"].get("risk")
        require(("risk_consent" in proj) == bool(risk) and (not risk or proj["risk_consent"] is True), "invalid risk consent")
        if risk and proj["status"] in ("failed", "complete"):
            require(proj.get("risk_result") == ("bound" if proj["status"] == "complete" else risk["severe"]), "invalid risk result")
        else:
            require("risk_result" not in proj, "unexpected experimental result")
        batch=integer(proj["batch"],1,10000)
        label(proj["station"])
        if proj["vessel"] is not None: identifier(proj["vessel"])
        require((proj["vessel"] is not None)==(data["production"]["type"] in ("repair","enchant")),"vessel mismatch")
        base_required = duration(data, batch)
        if "resin" in proj:
            require(batch == 1, "resin treats one repair")
            base_required = repair_duration(db, data, proj["resin"])
            if "last_degree" not in proj:
                require(proj["required"] == base_required, "unsettled resin work interval mismatch")
        integer(proj["worked"],0,integer(proj["required"],base_required))
        require(proj["status"] in ("working","complete","failed","choice"),"invalid project state")
        require(proj["status"]=="working" or proj["worked"]==proj["required"],"incomplete settled project")
        require(("extension_percent" in proj)==(proj["status"]=="choice"),"invalid rework state")
        if proj["status"]=="choice": require(proj["extension_percent"] in (10,25),"invalid rework terms")


def area_dose(db, actor, ident, declaration, terms, factor, rolls):
    """Resolve a DM's bounded exposure declaration through the existing D08 harm transaction."""
    fields(declaration, ("point", "distance_m", "exposed"), ("excluded",))
    label(declaration["point"])
    integer(declaration["distance_m"], 0, terms["distance"])
    exposed, excluded = declaration["exposed"], declaration.get("excluded", [])
    require(isinstance(exposed, list) and 1 <= len(exposed) <= 64
            and isinstance(excluded, list) and len(excluded) <= 64, "bounded area declaration required")
    people = {}
    for target in exposed:
        fields(target, ("target", "basis", "separation_m", "harm"))
        who = identifier(target["target"])
        require(who not in people, "duplicate exposure")
        label(target["basis"])
        integer(target["separation_m"], 0, terms["radius"])
        other = actor if who == ident else c.load(db, who)
        combat.living(other)
        require(other["place"] == actor["place"], "exposed creature is not present")
        combat.harm_for(db, other, target["harm"])
        require(target["harm"]["penetration"] == 0, "dose does not penetrate armor")
        people[who] = other
    excluded_ids = set()
    for target in excluded:
        fields(target, ("target", "reason"))
        who = identifier(target["target"])
        require(who not in people and who not in excluded_ids, "conflicting area exposure")
        label(target["reason"])
        excluded_ids.add(who)
    from .atlas import together
    together(db, [ident, *people])
    # Determine both resistance and damage terms before the first roll. An area dose has no caster SPI.
    modifiers = {who: c.derived(db, other)["effective"][terms["stat"]] for who, other in people.items()}
    combat.consume_turn(db, ident)
    results = {}
    for target in exposed:
        who = target["target"]
        other = people[who]
        resisted = rolls.check("Resist manufactured burst", terms["stat"], modifiers[who], 0, 0, terms["dc"])["met_dc"]
        raw = rolls.dice("Manufactured burst damage", terms["count"], 6) * factor // 100
        dealt = combat.damage(db, who, other, raw // (2 if resisted else 1), terms["channel"],
                              target["harm"], rolls, supernatural=True)
        results[who] = {"resisted": resisted, "damage": dealt}
    for who, other in people.items():
        if who != ident:
            combat.save(db, who, other)
    actor["rest_until"] = None
    return {"targets": results, "radius_m": terms["radius"]}



def dispatch(db,a,aid,slot,rng,*,dm=False):
    from .adjudication import projection
    a=dict(a);visibility=a.pop("roll_visibility",{})
    op=a["op"]
    params={"move_item":("lot","count","location"),"transfer_item":("lot","count","target","new_lot"),"wear_item":("lot","points","event"),
            "learn_recipe":("recipe","source"),"start_project":("project","recipe","station","quality","batch"),
            "queue_project":("project","seconds"),"pause_project":("project",),"work_project":("project","seconds"),"finish_project":("project",),"resolve_project":("project","choice"),
            "use_item":("lot",),"unbind_item":("lot","binding"),"set_binding":("lot","binding","enabled"),"activate_binding":("lot","binding")}
    optional={"resolve_project":("quality",),"start_project":("vessel","accept_risk","composite","reservoirs","resin"),"move_item":("new_lot","micros"),"transfer_item":("micros",),"use_item":("safe","target_lot","area")}
    fields(a,("op","actor","public")+params[op],optional.get(op,()))
    if "area" in a:
        require(dm and "target_lot" not in a and "safe" not in a, "DM area adjudication required")
    public=boolean(a["public"])
    ident=a["actor"];actor=c.load(db,ident)
    combat.living(actor,True)
    rolls=combat.Rolls(rng);result={}
    in_battle=db.execute("select active from encounter_guard").fetchone()[0]
    if op not in ("use_item","move_item"): require(not in_battle,"this operation requires out-of-combat handling")
    if op=="learn_recipe":
        recipe(db,a["recipe"]);label(a["source"])
        known=actor.setdefault("recipes",[])
        require(a["recipe"] not in known,"already known")
        known.append(a["recipe"])
    elif op in ("queue_project","pause_project"): result=queue_work(db,actor,ident,a)
    elif op=="move_item":
        line=eq.lot(actor,a["lot"])
        origin=eq.outer_location(actor,line);dest=a["location"]
        outer=eq.outer_location(actor,eq.lot(actor,dest[7:])) if dest.startswith("inside/") else dest
        for place in (origin,outer):
            if place not in eq.ON_BODY: require(place.partition("/")[2]==actor["place"]["id"],"storage is elsewhere")
        if in_battle:
            before=eq.where(line)
            battle=db.execute("select round,turn from battle").fetchone()
            require(battle and db.execute("select 1 from combatant where actor=? and position=?",(ident,battle["turn"])).fetchone(),"not active combatant")
            require(origin in eq.ON_BODY and (outer in eq.ON_BODY or outer.startswith("ground/")),"storage inaccessible in battle")
            require(before!="torso" and dest!="torso","armor change requires work time")
            free_draw=(before in eq.HAND and dest=="carried") or (before=="carried" and dest in eq.HAND)
            if outer.startswith("ground/"): pass
            elif free_draw and actor.get("draw_round")!=battle["round"]: actor["draw_round"]=battle["round"]
            elif free_draw and quick_draw(db,ident,actor,line): pass
            else: combat.consume_turn(db,ident)
        eq.move(db,actor,a)
    elif op=="transfer_item":
        require(a["target"]!=ident,"use move_item for owned inventory")
        target=c.load(db,a["target"])
        require(target["place"]==actor["place"],"recipient not at same place")
        line=eq.lot(actor,a["lot"]);n=qty.validate(a,kernel.lookup(db,line["entry"]["id"],line["entry"]["version"]))
        require(eq.where(line) in eq.ON_BODY,"item not present")
        eq.transfer_tree(db, actor, target, line, identifier(a["new_lot"]), n)
        target["carried_g"]=eq.mass(db,target);c.clamp(db,target,a["target"]);combat.save(db,a["target"],target)
    elif op=="wear_item":
        require(isinstance(a["event"], str) and a["event"] not in eq.INCIDENTAL_WEAR, "DM incidental wear required")
        result=eq.condition(db,eq.lot(actor,a["lot"]),a)
    elif op=="start_project": result=start(db,actor,a)
    elif op in ("work_project","finish_project","resolve_project"): result=project_action(db,actor,a,rolls)
    elif op=="activate_binding":
        result = bindings.activate(db, actor, eq.lot(actor, a["lot"]), a["binding"], rolls)
    elif op=="set_binding":
        g = eq.lot(actor, a["lot"])
        require(eq.active(g) and a["binding"] in g.get("enchants", []), "binding not worn")
        effect = bindings.definition(db, a["binding"])["binding"]
        require(not effect.get("kindled_only") or actor["aptitude"] == "Kindled", "Kindled use only")
        key = a["binding"]["id"]
        disabled = g.setdefault("disabled", {})
        if boolean(a["enabled"]):
            require("energy" not in effect and key in disabled, "already energized or requires activation")
            del disabled[key]
        else:
            require(effect.get("toggle") and key not in disabled, "manual deactivation unavailable")
            bindings.stop(db, g, key)
            disabled[key] = "manual"
        result = dict(enabled=a["enabled"])
    elif op=="unbind_item":
        require(combat.rank(actor,"Enchanting")>0,"trained enchanter required")
        g=eq.lot(actor,a["lot"])
        require(eq.where(g) in eq.ON_BODY and a["binding"] in g.get("enchants",[]),"binding unavailable")
        require(not any(p["vessel"] == a["lot"] and p["status"] in ("working", "choice")
                        for p in actor.get("projects", {}).values()), "committed vessel")
        if "experiment" in g:
            plan = recipe(db, g["experiment"]["recipe"])["production"]
            require(plan["binding"] == a["binding"], "remove experimental effect first")
            del g["experiment"]
        g["enchants"].remove(a["binding"])
        g.get("disabled", {}).pop(a["binding"]["id"], None)
        g.get("energy", {}).pop(a["binding"]["id"], None)
    else:
        g=eq.lot(actor,a["lot"])
        require(eq.where(g) in {"carried","pouch"}|eq.HAND,"consumable not accessible")
        data=c.record(db,g["entry"],{"consumable"})
        factor=(50,75,100,115,130,150)[eq.QUALITIES.index(g.get("quality","standard"))]
        if "area" in a:
            from .catalogue_map import area_dose as dose_terms
            result = area_dose(db, actor, ident, a["area"], dose_terms(g["entry"], data), factor, rolls)
        else:
            prog=consumable(g["entry"],data)
            require(prog,"missing executable consumable")
            treated = None
            if "wear_treatment" in prog:
                treated = eq.lot(actor, identifier(a.get("target_lot")))
                require(eq.where(treated) in eq.ON_BODY, "treatment target is not accessible")
                eq.require_leather_vessel(db, treated)
            else:
                require("target_lot" not in a, "unexpected treatment target")
            if prog.get("application"):
                # A decision can stop world advancement before the required application time.
                combat.interrupt_work(db, ident, actor)
                _, elapsed = combat.timed_activity(db,ident,actor,prog["application"],a.get("safe",False))
                require(elapsed == prog["application"], "application interrupted before completion")
            else:
                combat.consume_turn(db,ident)
            if treated is not None:
                expires = kernel.state(db)["seconds"] + eq.LEATHER_WAX_SECONDS
                treated["leather_wax_until"] = expires
                result = {"treated": eq.identity(treated), "expires": expires}
            elif "use" in prog:
                use=prog["use"]
                pool=use["pool"];maxima=c.derived(db,actor)["maxima"]
                require(maxima[pool] is not None,"unavailable resource")
                cap=maxima[pool]-(actor.get("vitality",0) if pool=="hp" else 0)
                spent=prog.get("lockout") and db.execute("select 1 from effect where target=? and spell=? and channel=?",(ident,g["entry"]["id"],"lockout:"+g["entry"]["id"])).fetchone()
                if spent:
                    gain=0  # the authored interval: another dose has no effect, and is still consumed
                else:
                    magnitude=rolls.dice("Manufactured potency",use["count"],use["sides"],use["flat"])
                    gain=min(cap-actor["resources"][pool],(magnitude*factor+99*(use["rounding"]=="up"))//100)
                    if prog.get("lockout"): consumable_effect(db,ident,g["entry"],"lockout:"+g["entry"]["id"],0,prog["lockout"])
                actor["resources"][pool]+=gain
                result={"pool":pool,"restored":gain}
            else:
                effects={}
                for e in prog["effects"]:
                    seconds=e["seconds"]*factor//100 if prog["scaled"] else e["seconds"]
                    channel=e["op"]+":"+e["channel"]
                    effects[channel]=dict(effect_id=consumable_effect(db,ident,g["entry"],channel,e["flat"],seconds),seconds=seconds)
                result={"effects":effects}
            if prog["blocked"]: result["not_modelled"]=sorted(prog["blocked"])
        eq.take(actor,g,1)
    actor["carried_g"]=eq.mass(db,actor);c.clamp(db,actor,ident);combat.save(db,ident,actor)
    if rolls.records: db.execute("insert into dice values(?,?,?,?)",(aid,slot,kernel.encode(a),kernel.encode(rolls.records)))
    if public and rolls.records: result["rolls"]=projection(rolls.records,visibility)
    return result if public else {"concealed":True}


QUEUE_PREFIX="production/"
ACTIONS.update({"queue_project","pause_project"})


def queue_id(ident,key):
    return QUEUE_PREFIX+kernel.encode([ident,key])


def queue_work(db,actor,ident,a):
    key=identifier(a["project"]);p=actor.get("projects",{}).get(key)
    require(p,"unknown project")
    event=queue_id(ident,key)
    clock=kernel.state(db)["seconds"]
    if a["op"]=="queue_project":
        require("assigned_work" not in actor and p["status"]=="working","worker or project unavailable")
        data=recipe(db,p["recipe"]);resources_for_work(db, actor, p, data)
        seconds=integer(a["seconds"],1,p["required"]-p["worked"])
        actor["assigned_work"]={"project":key,"since":clock,"due":integer(clock+seconds)}
        db.execute("insert into scheduled(id,due,prompt,decision,visible,resolved) values(?,?,?,0,0,0) on conflict(id) do update set due=excluded.due,resolved=0",
                   (event,clock+seconds,"Production interval elapsed"))
        actor["rest_until"]=None
    else:
        assignment=actor.get("assigned_work",{})
        require(assignment.get("project")==key,"worker is not assigned to this project")
        p["worked"]+=clock-assignment["since"]
        del actor["assigned_work"]
        db.execute("update scheduled set resolved=1 where id=?",(event,))
    return {"worked":p["worked"],"assignment":actor.get("assigned_work")}


def settle_due(db,event):
    import json
    ident,key=json.loads(event[len(QUEUE_PREFIX):])
    actor=c.load(db,ident)
    from . import atlas
    location=atlas.presence(db,ident)
    require(location["kind"]=="place" and atlas.accessible(db,location["place"]),"worksite unavailable")
    combat.living(actor, True)
    project = actor["projects"][key]
    resources_for_work(db, actor, project, recipe(db, project["recipe"]))
    assignment=actor.pop("assigned_work")
    require(assignment["due"] == kernel.state(db)["seconds"], "production interval mismatch")
    require(assignment["project"]==key,"production assignment mismatch")
    actor["projects"][key]["worked"]+=assignment["due"]-assignment["since"]
    combat.save(db,ident,actor)


def quick_draw(db, ident, actor, line):
    """M8.2 Quick Draw: once per turn, a weapon or handheld focus moves between hand and carried as a free minor
    action once the round's native free draw is spent; with that draw it completes one switch. Never a packed
    item (the native carried/hand rule) or armor (torso is refused above)."""
    from . import limited
    if kernel.lookup(db, line["entry"]["id"], line["entry"]["version"])["kind"] not in ("weapon", "focus"):
        return False
    use = limited.available(db, ident, actor, "quick_draw")
    if use:
        limited.spend(db, ident, use)
    return bool(use)
