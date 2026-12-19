"""Binding M3 review rulings. Shared adjudication, projection and copy upgrade."""
import json
import uuid
from . import characters as c,kernel as k
from .resolution import fields,integer,label,require

DOWNTIME={"advance","train","study_spell","practice_spell","rest","activity","research","charge_reservoir",
          "start_project","queue_project","work_project","finish_project","resolve_project","unbind_item","learn_recipe"}
CAUSE={"restrained":"grapple","prone":"shove","displaced":"shove","disarmed":"disarm"}
ROUTES={"grapple":("release","escape","assist","source_loss","expiry"),"shove":("recover","assist","expiry"),
        "disarm":("recover","assist","expiry")}


def condition(db,target,source,kind,cause,seconds=None):
    require(CAUSE.get(kind)==cause and target!=source,"invalid condition provenance")
    require(not db.execute("select 1 from condition_instance where target=? and source=? and kind=?",(target,source,kind)).fetchone(),"condition already applied by source")
    key=uuid.uuid4().hex
    expiry=None
    if seconds is not None:
        expiry="condition/"+key
        db.execute("insert into scheduled(id,due,prompt,decision,visible) values(?,?,?,0,0)",(expiry,k.state(db)["seconds"]+integer(seconds,1),"Condition expires"))
    db.execute("insert into condition_instance values(?,?,?,?,?,?)",(key,target,source,kind,cause,expiry))
    return key


def remove_condition(db,row):
    if row["expiry"]: db.execute("update scheduled set resolved=1 where id=?",(row["expiry"],))
    db.execute("delete from condition_instance where id=?",(row["id"],))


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
        require(actor["place"]==c.load(db,target)["place"],"target out of reach")
        e.consume_turn(db,ident)
        if row["cause"]=="grapple":
            total=[]
            for who,person in (("escape",actor),("grappler",other)):
                total.append(rolls.dice(who,1,20,c.derived(db,person)["effective"]["STR"]+e.rank(person,"Athletics")))
            if total[0]<=total[1]: return {"released":False}
    remove_condition(db,row)
    return {"released":True}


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
        if version==4: require(row["prompt"]=="Survival deadline" and row["due"]>now,"expired or invalid survival linkage")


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
            condition(db,ident,source,kind,CAUSE[kind])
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
            for key in ("hit","double_base_dice","degree","met_dc","selected"):
                if key in out: show[key]=out[key]
            show["reason"]=r.get("why",r.get("terms",{}).get("stakes"))
        result.append(show)
    return result


def mitigation(components,dr,penetration):
    """Largest fractional remainders first. Authored component order breaks ties."""
    require(isinstance(components,list) and 0<len(components)<=64,"invalid components")
    eligible=[]
    for comp in components:
        fields(comp,("type","raw","armor","traits"))
        label(comp["type"]);integer(comp["raw"]);require(type(comp["armor"]) is bool,"invalid armor eligibility")
        require(isinstance(comp["traits"],list) and all(x in ("immune","resistant","vulnerable") for x in comp["traits"]),"invalid susceptibility")
        eligible.append(comp["raw"] if comp["armor"] else 0)
    total=sum(eligible);pool=min(total,max(0,integer(dr)-integer(penetration)))
    blocked=[x*pool//total if total else 0 for x in eligible]
    if total:
        order=sorted(range(len(eligible)),key=lambda i:-(eligible[i]*pool%total))
        for i in order[:pool-sum(blocked)]: blocked[i]+=1
    result=[]
    for comp,absorbed in zip(components,blocked):
        traits=comp["traits"]
        factor=0 if "immune" in traits else 2+int("vulnerable" in traits)-int("resistant" in traits)
        result.append((comp["raw"]-absorbed)*factor//2)
    return result
