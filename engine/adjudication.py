"""Binding M3 review rulings. Shared adjudication, projection and copy upgrade."""
import json
import uuid
from . import characters as c,kernel as k
from .resolution import fields,integer,label,require

DOWNTIME={"advance","train","study_spell","practice_spell","rest","activity","research","charge_reservoir",
          "start_project","queue_project","work_project","finish_project","resolve_project","unbind_item","learn_recipe",
          "meditate","undertake","prepare_perk","choose_relic"}
CAUSE={"restrained":"grapple","prone":"shove","displaced":"shove","disarmed":"disarm"}
ROUTES={"grapple":("release","escape","assist","source_loss","expiry"),"shove":("recover","assist","expiry"),
        "disarm":("recover","assist","expiry"),"spell":("escape","source_loss","expiry"),
        "creature":("escape","expiry")}   # C3: a creature's hold that no concentration maintains (web, glare)
from .spells import HOLDS as SPELL_CONDITIONS  # cause 'spell': linked by id to the maintaining effect row


def condition(db,target,source,kind,cause,seconds=None,live=True):
    require(CAUSE.get(kind)==cause and target!=source,"invalid condition provenance")
    require(not db.execute("select 1 from condition_instance where target=? and source=? and kind=?",(target,source,kind)).fetchone(),"condition already applied by source")
    key=uuid.uuid4().hex
    expiry=None
    if seconds is not None:
        expiry="condition/"+key
        db.execute("insert into scheduled(id,due,prompt,decision,visible) values(?,?,?,0,0)",(expiry,k.state(db)["seconds"]+integer(seconds,1),"Condition expires"))
    db.execute("insert into condition_instance values(?,?,?,?,?,?)",(key,target,source,kind,cause,expiry))
    if kind=="restrained" and live:  # a copy upgrade restores conditions; it never moves anyone
        from .encounter import hold_journey
        hold_journey(db,target)
    return key


def free_stand(db,ident,a,row):
    """Acrobatic Recovery: once a turn, on the character's own turn, standing up costs no action."""
    if row["kind"]!="prone" or a.get("route")!="recover" or ident!=a["target"]: return False
    from . import limited
    actor=c.load(db,ident)
    use=limited.available(db,ident,actor,"free_stand")
    if not use or not db.execute("select 1 from combatant join battle on position=turn where actor=?",(ident,)).fetchone(): return False
    limited.spend(db,ident,use)
    return True


def remove_condition(db,row):
    if row["expiry"]: db.execute("update scheduled set resolved=1 where id=?",(row["expiry"],))
    db.execute("delete from condition_instance where id=?",(row["id"],))
    from .techniques import drop_limbs
    drop_limbs(db)
    from .encounter import released
    released(db,[row["target"]])


def release(db,a,rolls):
    from . import encounter as e
    fields(a,("op","actor","target","condition","reason","public"),("source","route","adjacent","ability"))
    ident=a["actor"];target=a["target"];label(a["reason"])
    source=a.get("source",ident);route=a.get("route","release")
    row=db.execute("select * from condition_instance where target=? and kind=? and source=?",(target,a["condition"],source)).fetchone()
    require(row and route in ROUTES[row["cause"]] and route not in ("expiry","source_loss"),"unauthorized condition termination")
    actor=c.load(db,ident);other=c.load(db,source)
    if route=="release": require(ident==source,"only grappler may let go")
    else:
        require((ident==target and route in ("escape","recover")) or
                (ident not in (source,target) and route=="assist" and a.get("adjacent") is True),"invalid condition assistance or escape")
        from .atlas import colocated
        require(colocated(db,[ident,target]),"target out of reach")
        if not free_stand(db,ident,a,row): e.consume_turn(db,ident)
        if row["cause"]=="creature":
            from .creatures import escape
            return escape(db,a,row,actor,rolls)
        if row["cause"]=="spell":
            return spell_escape(db,a,row,actor,rolls)
        if row["cause"]=="grapple":
            total=[]
            from .creatures import grapple_rank
            for who,person in (("escape",actor),("grappler",other)):
                hold=grapple_rank(db,person) if who=="grappler" else e.rank(person,"Athletics")   # C3 authored rank
                # M8.1 perks: Escape Artist for the escaper themself (not an assistant), Iron Grip for the grappler.
                if who=="grappler": hold+=c.perk_effect(db,person,"maintain_grapple")
                elif ident==target: hold+=c.perk_effect(db,person,"escape_mundane")
                total.append(rolls.dice(who,1,20,c.derived(db,person)["effective"]["STR"]+hold))
            if total[0]<=total[1]: return {"released":False}
    remove_condition(db,row)
    return {"released":True}


def spell_escape(db,a,row,actor,rolls):
    """R-M8-05: one genuine attempt per action; the escaper's declared authored contest against the caster's INT,
    current proficiency and affinity. Ties keep the restraint."""
    from . import encounter as e
    from .catalogue_map import spell_program
    effect=db.execute("select * from effect where id=?",(row["id"],)).fetchone()
    require(effect,"restraint has no maintaining effect")
    if effect["spell"].startswith("creature."):
        from .creatures import escape
        return escape(db,a,row,actor,rolls)
    ref={"id":effect["spell"],"version":effect["version"]}
    entry=c.record(db,ref,{"spell"})
    caster=c.load(db,effect["caster"])
    ability=a.get("ability")
    fields(ability,("attribute","skill"),("feasible",))
    stage=c.mastery_stage(caster,ref)
    program=spell_program(ref,entry)
    restraint=dict(program["restraint"])
    for key in ("refined","mastered")[:("Learned","Refined","Mastered").index(stage)]:
        delta=program.get("stages",{}).get(key,{})
        later=delta.get("restraint",{})
        if later.get("when") and later["condition"]!=row["kind"]: later={}   # its scene condition was not declared
        restraint.update(later)
        for alt in delta.get("alternatives",{}).values():                     # an authored alternative hold
            if alt.get("restraint",{}).get("condition")==row["kind"]!=restraint["condition"]: restraint.update(alt["restraint"])
    option=next((x for x in restraint["escapes"] if (x["attribute"],x["skill"])==(ability["attribute"],ability["skill"])),None)
    require(option,"this restraint does not allow that escape")
    if option["feasibility"]: require(ability.get("feasible") is True,"slipping out must be declared feasible")
    stats=c.derived(db,caster)["effective"]
    affinity=set(entry["currents"])<=set(caster["affinities"])
    mine=rolls.dice("Escape",1,20,c.derived(db,actor)["effective"][ability["attribute"]]+e.rank(actor,ability["skill"]))
    theirs=rolls.dice("Restraint hold",1,20,stats["INT"]+min(e.rank(caster,x) for x in entry["currents"])+2*affinity)
    if mine<=theirs: return {"released":False,"escape":mine,"hold":theirs}
    rest=row["id"].rpartition(":")
    other=db.execute("select 1 from condition_instance where id=? and cause='spell'",(rest[0] if rest[2]=="2" else row["id"]+":2",)).fetchone()
    if rest[2]=="2" and not other: e.stop_effect(db,rest[0])   # the last creature held: the whole working ends
    elif other and rest[2]!="2": remove_condition(db,row)      # the second creature stays held by the same concentration
    else: e.stop_effect(db,row["id"])
    return {"released":True,"escape":mine,"hold":theirs}


def validate_life(db,ident,actor):
    life=actor.get("life","alive")
    require((life=="alive")==bool(actor["resources"]["hp"]),"HP and life state disagree")
    version=db.execute("pragma user_version").fetchone()[0]
    if version<3: return
    row=db.execute("select s.deadline,q.due,q.resolved,q.decision,q.prompt from survival s left join scheduled q on s.deadline=q.id where s.actor=?",(ident,)).fetchone()
    require((life=="dying")==bool(row),"survival/life mismatch")
    if row:
        now=k.state(db)["seconds"]
        require(row["resolved"]==0 and row["due"]>=now and row["decision"]==int(version==3),"invalid active survival deadline")
        if version>=4: require(row["prompt"]=="Survival deadline" and row["due"]>now,"expired or invalid survival linkage")


def learning_bonus(db,actor,ref,degree):
    credit_currents(db,actor,ref,{"success":0,"exceptional success":3,"extraordinary success":5}[degree])


def credit_currents(db,actor,ref,amount):
    units=integer(amount)*3600
    currents=c.record(db,ref,{"spell"})["currents"]
    for name in currents:
        p=actor["skills"].setdefault(name,{"allocated":0,"earned_units":0})
        # 3600*7 is divisible by every supported current count (1 through 8).
        added,remainder=divmod(units*7//len(currents)+p.get("sevenths",0),7)
        p["earned_units"]+=added
        if remainder: p["sevenths"]=remainder
        else: p.pop("sevenths",None)


def upgrade(db):
    db.executescript((k.ROOT/"engine/m4-schema.sql").read_text())
    for row in db.execute("select id,document from actor").fetchall():
        actor=json.loads(row["document"]);ident=row["id"]
        for kind,source in actor.pop("combat_conditions",{}).items():
            require(kind in CAUSE,"unknown legacy condition")
            condition(db,ident,source,kind,CAUSE[kind],live=False)
        if actor.get("wounds"):
            actor["injuries"]=[injury(kind,{}) for kind in actor["wounds"]]
        settled=set()
        for bonus in actor.pop("pending_learning_awards",[]):
            key=bonus["spell"]["id"]
            require(key not in settled,"duplicate legacy learning award")
            learning_bonus(db,actor,bonus["spell"],bonus["degree"]);settled.add(key)
        db.execute("update actor set document=? where id=?",(k.encode(actor),ident))
    for row in db.execute("select actor,deadline from survival").fetchall():
        db.execute("update scheduled set decision=0,visible=0,prompt='Survival deadline' where id=?",(row["deadline"],))
        if k.state(db)["waiting"]==row["deadline"]:
            from . import encounter as e
            actor=c.load(db,row["actor"])
            e.set_life(db,row["actor"],actor,"dead");e.save(db,row["actor"],actor)
            db.execute("update state set waiting=null")


def injury(kind,terms):
    return {"id":uuid.uuid4().hex,"type":kind,"location":label(terms.get("location","unspecified")),
            "severity":label(terms.get("severity",kind)),"threat":label(terms.get("threat","unspecified")),
            "structural":label(terms.get("structural","unspecified"))}


def projection(records,visibility):
    require(isinstance(visibility,dict),"invalid roll visibility")
    result=[]
    for i,r in enumerate(records):
        access=visibility.get(str(i),"public")
        require(access in ("public","concealed","faces","secret_dc","secret_modifier"),"invalid roll visibility")
        if access=="concealed": continue
        out=r.get("result",r)
        show={"faces":out["faces"]}
        if access not in ("faces","secret_modifier"):
            show["total"]=out["total"]
            show["modifier"]=out.get("bonus",r.get("flat",0))
            if access=="public" and "dc" in out: show["dc"]=out["dc"]
        if access=="public":
            for key in ("hit","lucky_reroll","double_base_dice","degree","met_dc","selected"):
                if key in out: show[key]=out[key]
            show["reason"]=r.get("why",r.get("terms",{}).get("stakes"))
        result.append(show)
    return result


def mitigation(components,dr,penetration,braced=0):
    """Exact contributions. Only the hit boundary may discard fractional HP. braced: a flat reduction of the physical
    remainder after DR and before resistance or vulnerability, untouched by penetration (Block techniques)."""
    from fractions import Fraction
    require(isinstance(components,list) and 0<len(components)<=64,"invalid components")
    weights=[]
    factors=[]
    for comp in components:
        fields(comp,("type","raw","armor","traits"))
        label(comp["type"])
        raw=integer(comp["raw"])
        require(type(comp["armor"]) is bool,"invalid armor eligibility")
        traits=comp["traits"]
        require(isinstance(traits,list) and all(x in ("immune","resistant","vulnerable") for x in traits),"invalid susceptibility")
        factors.append(0 if "immune" in traits else 2+int("vulnerable" in traits)-int("resistant" in traits))
        weights.append(raw if comp["armor"] and factors[-1] else 0)
    total=sum(weights)
    block=min(total,max(0,integer(dr)-integer(penetration)))
    left=[Fraction(part["raw"]*(total or 1)-weight*block,total or 1) for part,weight in zip(components,weights)]
    if integer(braced):
        body=[value if part["type"] in ("bludgeoning","piercing","slashing","physical") and factor else 0 for value,part,factor in zip(left,components,factors)]
        whole=sum(body);cut=min(whole,braced)
        if whole: left=[value-Fraction(mine)*cut/whole for value,mine in zip(left,body)]
    return [value*factor/2 for value,factor in zip(left,factors)]
