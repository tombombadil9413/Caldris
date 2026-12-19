"""Pinned production recipes, material expenditure and persistent work."""
from . import characters as c, equipment as eq, encounter as combat, kernel
from . import quantities as qty
from .resolution import ATTRIBUTES, boolean, fields, identifier, integer, label, require

ACTIONS={"move_item","transfer_item","wear_item","learn_recipe","start_project","work_project",
         "finish_project","resolve_project","use_item","unbind_item"}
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
        fields(b,("scope","group"),("attribute","bonus","damage_flat"))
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
    fields(p,("type","attribute","base_dc","quality_limit","mp","tier","severe","exceptional","extraordinary"),("binding","repair_points","vessel_entry"))
    typ=p["type"];tier=integer(p["tier"],0,5)
    require(typ in ("craft","alchemy","enchant","repair") and p["attribute"] in ATTRIBUTES and p["quality_limit"] in eq.QUALITIES,"invalid production terms")
    integer(p["mp"]);integer(p["base_dc"],1,100)
    require(p["severe"]=="lose_inputs" and p["exceptional"] in ("target","improve") and p["extraordinary"] in ("target","improve"),"unmapped production outcome")
    require(data["inputs"] and bool(data["outputs"])==(typ in ("alchemy","craft")),"missing inputs or invalid outputs")
    for key in ("inputs","outputs"):
        c.distinct([q["entry"] for q in data[key]])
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
    require("production" in data and not data["requirements"],"recipe needs executable terms")
    return data


def station(db,actor,key,data,batch):
    line=eq.lot(actor,key)
    require(eq.where(line) in eq.ON_BODY and line.get("condition",1)>0,"workshop unavailable")
    w=c.record(db,line["entry"],{"equipment"}).get("workshop",{})
    require(w.get("facility")==data["facility"] and batch<=w["batch_limit"],"facility or batch capacity mismatch")
    return w


def duration(data,batch):
    if data["production"]["type"]=="alchemy":
        return ((data["work_seconds"]*(5+3*(batch-1))+299)//300)*60
    return data["work_seconds"]*batch


def debit(db,actor,data,batch,station_id,vessel):
    for needed in data["inputs"]:
        remaining=qty.amount(needed)*batch
        for g in list(actor["gear"]):
            if g["entry"]!=needed["entry"] or eq.where(g) not in {"carried","pouch","backpack"}: continue
            if eq.identity(g) in (station_id,vessel) or g.get("enchants") or eq.identity(g) in actor.get("charges",{}): continue
            n=min(remaining,qty.amount(g))
            eq.take_subunits(actor,g,n);remaining-=n
            if not remaining: break
        require(remaining==0,"insufficient usable ingredients")
    mp=data["production"]["mp"]*batch
    require(not mp or mp<=(actor["resources"]["mp"] or 0),"insufficient personal mana")
    if mp: actor["resources"]["mp"]-=mp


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
        binding=c.record(db,p["binding"],{"enchantment"})
        require("binding" in binding and binding["tier"]==p["tier"],"binding recipe mismatch")
        if binding["binding"]["scope"]=="intrinsic":
            c.record(db,item["entry"],{"weapon"})
        require(all(ref["id"]!=p["binding"]["id"] for ref in item.get("enchants",[])),"binding already present on vessel")
        used=sum(c.record(db,ref,{"enchantment"})["item_capacity"] for ref in item.get("enchants",[]))
        require(used+binding["item_capacity"]<=eq.item_info(db,item)["capacity"],"D10: overcapacity needs an authored risk outcome")
        require(quality==item.get("quality","standard"),"use existing vessel quality")
    elif p["type"]=="repair":
        item=eq.lot(actor,vessel)
        info=eq.item_info(db,item)
        require(batch==1 and item["entry"]==p["vessel_entry"] and eq.where(item) in eq.ON_BODY and qty.amount(item)==qty.SCALE and
                info["condition"] is not None and 0<info["condition"]<info["maximum"] and info["quality"]==quality,"unsuitable repair target")
    else: require(vessel is None,"unexpected vessel")
    if vessel is not None:
        require(not any(proj["vessel"]==vessel and proj["status"] in ("working","choice") for proj in projects.values()),"vessel already committed")
    debit(db,actor,data,batch,a["station"],vessel)
    project=dict(recipe=a["recipe"],station=a["station"],batch=batch,quality=quality,vessel=vessel,
                 required=duration(data,batch),worked=0,status="working")
    projects[key]=project
    return dict(project=key,required_seconds=project["required"],spent_mp=p["mp"]*batch)


def complete(db,actor,key,project,data,quality):
    if project["vessel"] is not None:
        g=eq.lot(actor,project["vessel"])
        require(eq.where(g) in eq.ON_BODY and g.get("condition",1)>0,"vessel unavailable")
        if data["production"]["type"]=="repair":
            require(g["entry"]==data["production"]["vessel_entry"],"repair vessel mismatch")
            eq.condition(db,g,{"op":"repair","points":data["production"]["repair_points"]})
        else: g.setdefault("enchants",[]).append(data["production"]["binding"])
    else:
        for i,output in enumerate(data["outputs"]):
            actor["gear"].append(qty.put(dict(lot="output/"+key+"/"+str(i),entry=output["entry"],quality=quality),qty.amount(output)*project["batch"]))
    project.update(status="complete",quality=quality)


def project_action(db,actor,a,rolls):
    key=identifier(a["project"]);project=actor.get("projects",{}).get(key)
    require(project,"unknown project")
    data=recipe(db,project["recipe"]);p=data["production"]
    w=station(db,actor,project["station"],data,project["batch"])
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
        check=rolls.check("Complete production",attr,c.derived(db,actor)["effective"][attr],combat.rank(actor,data["skill"]),
                          WORKSHOP[w["grade"]],p["base_dc"]+(QUALITY_DC[q] if p["type"]=="craft" else 0))
        degree=check["degree"]
        if degree=="severe failure": project["status"]="failed"
        elif degree in ("near success","failure"):
            project.update(status="choice",extension_percent=10 if degree=="near success" else 25)
        else:
            improve=degree in ("extraordinary success","exceptional success") and p[degree.split()[0]]=="improve"
            target=min(q+int(improve),eq.QUALITIES.index(p["quality_limit"]))
            complete(db,actor,key,project,data,eq.QUALITIES[target])
        project["last_degree"]=degree
    return dict(project)


def validate_projects(db,actor):
    recipes=actor.get("recipes",[])
    c.distinct(recipes)
    for ref in recipes: recipe(db,ref)
    assignment=actor.get("assigned_work")
    if assignment:
        fields(assignment,("project","since","due"))
        proj=actor["projects"].get(assignment["project"])
        require(proj and proj["status"]=="working","missing assigned project")
        since=integer(assignment["since"],0,kernel.state(db)["seconds"])
        integer(assignment["due"],since+1,since+proj["required"]-proj["worked"])
    for key,proj in actor.get("projects",{}).items():
        identifier(key)
        fields(proj,("recipe","station","batch","quality","vessel","worked","required","status"),("last_degree","extension_percent"))
        require(proj["recipe"] in recipes and proj["quality"] in eq.QUALITIES,"invalid project terms")
        data=recipe(db,proj["recipe"])
        batch=integer(proj["batch"],1,10000)
        label(proj["station"])
        if proj["vessel"] is not None: identifier(proj["vessel"])
        require((proj["vessel"] is not None)==(data["production"]["type"] in ("repair","enchant")),"vessel mismatch")
        integer(proj["worked"],0,integer(proj["required"],duration(data,batch)))
        require(proj["status"] in ("working","complete","failed","choice"),"invalid project state")
        require(proj["status"]=="working" or proj["worked"]==proj["required"],"incomplete settled project")
        require(("extension_percent" in proj)==(proj["status"]=="choice"),"invalid rework state")
        if proj["status"]=="choice": require(proj["extension_percent"] in (10,25),"invalid rework terms")


def dispatch(db,a,aid,slot,rng):
    from .adjudication import projection
    a=dict(a);visibility=a.pop("roll_visibility",{})
    op=a["op"]
    params={"move_item":("lot","count","location"),"transfer_item":("lot","count","target","new_lot"),"wear_item":("lot","points","event"),
            "learn_recipe":("recipe","source"),"start_project":("project","recipe","station","quality","batch"),
            "queue_project":("project","seconds"),"pause_project":("project",),"work_project":("project","seconds"),"finish_project":("project",),"resolve_project":("project","choice"),
            "use_item":("lot",),"unbind_item":("lot","binding")}
    optional={"resolve_project":("quality",),"start_project":("vessel",),"move_item":("new_lot","micros"),"transfer_item":("micros",)}
    fields(a,("op","actor","public")+params[op],optional.get(op,()))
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
            else: combat.consume_turn(db,ident)
        eq.move(db,actor,a)
    elif op=="transfer_item":
        require(a["target"]!=ident,"use move_item for owned inventory")
        target=c.load(db,a["target"])
        require(target["place"]==actor["place"],"recipient not at same place")
        line=eq.lot(actor,a["lot"]);n=qty.validate(a,kernel.lookup(db,line["entry"]["id"],line["entry"]["version"]))
        require(eq.where(line) in eq.ON_BODY,"item not present")
        require(not any(proj["vessel"]==eq.identity(line) and proj["status"] in ("working","choice") for proj in actor.get("projects",{}).values()),"vessel committed to ongoing work")
        key=identifier(a["new_lot"])
        target["gear"].append(qty.put({**line,"lot":key,"location":"carried"},n))
        name=eq.identity(line)
        if name in actor.get("charges",{}):
            require(key not in target.get("charges",{}),"ambiguous reservoir")
            target.setdefault("charges",{})[key]=actor["charges"].pop(name)
        eq.take_subunits(actor,line,n)
        target["carried_g"]=eq.mass(db,target);c.clamp(db,target,a["target"]);combat.save(db,a["target"],target)
    elif op=="wear_item": result=eq.condition(db,eq.lot(actor,a["lot"]),a)
    elif op=="start_project": result=start(db,actor,a)
    elif op in ("work_project","finish_project","resolve_project"): result=project_action(db,actor,a,rolls)
    elif op=="unbind_item":
        require(combat.rank(actor,"Enchanting")>0,"trained enchanter required")
        g=eq.lot(actor,a["lot"])
        require(eq.where(g) in eq.ON_BODY and a["binding"] in g.get("enchants",[]),"binding unavailable")
        g["enchants"].remove(a["binding"])
    else:
        g=eq.lot(actor,a["lot"])
        require(eq.where(g) in {"carried","pouch"}|eq.HAND,"consumable not accessible")
        use=c.record(db,g["entry"],{"consumable"}).get("use")
        require(use,"missing executable consumable")
        combat.consume_turn(db,ident)
        pool=use["pool"];maxima=c.derived(db,actor)["maxima"]
        require(maxima[pool] is not None,"unavailable resource")
        cap=maxima[pool]-(actor.get("vitality",0) if pool=="hp" else 0)
        magnitude=rolls.dice("Manufactured potency",use["count"],use["sides"],use["flat"])
        factor=(50,75,100,115,130,150)[eq.QUALITIES.index(g.get("quality","standard"))]
        gain=min(cap-actor["resources"][pool],(magnitude*factor+99*(use["rounding"]=="up"))//100)
        actor["resources"][pool]+=gain
        eq.take(actor,g,1);result={"pool":pool,"restored":gain}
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
        data=recipe(db,p["recipe"]);station(db,actor,p["station"],data,p["batch"])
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
    assignment=actor.pop("assigned_work")
    require(assignment["project"]==key,"production assignment mismatch")
    actor["projects"][key]["worked"]+=assignment["due"]-assignment["since"]
    combat.save(db,ident,actor)
