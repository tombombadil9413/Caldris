"""Shared player/NPC combat and casting dispatch. All writes use the caller's transaction."""
import json
import uuid
from . import characters as c, kernel as k
from .resolution import boolean, check, fields, integer, label, require

ACTIONS={"cast","attack","trauma","decisive","dismiss","activity","award_mastery","practice_spell",
         "release_condition","maneuver","charge_reservoir","start_battle","end_turn","end_battle","move","study_spell","research","stabilize"}
DEFAULT_PROGRESS={"allocated":0,"earned_units":0}


def rank(actor,skill):
    return c.skill_rank(actor["skills"].get(skill,DEFAULT_PROGRESS))


def living(actor,able=False):
    require(actor.get("life","alive")!="dead","true death is irreversible")
    if able: require(actor["resources"]["hp"]>0,"actor incapacitated")


def save(db,ident,actor):
    c.validate_actor(db,ident,actor)
    db.execute("update actor set document=? where id=?",(k.encode(actor),ident))


class Rolls:
    def __init__(self,rng):
        self.rng=rng
        self.records=[]

    def dice(self,why,count,sides,flat=0):
        faces=[self.rng.randint(1,sides) for _ in range(count)]
        result=sum(faces)+flat
        self.records.append({"why":why,"count":count,"sides":sides,"flat":flat,"faces":faces,"total":result})
        return result

    def check(self,why,stat,bonus,prof,mod,dc,kind="skill",adv=False,dis=False):
        terms=dict(op="check",kind=kind,attribute=stat,attribute_modifier=bonus,proficiency=prof,
                   modifier=mod,dc=dc,stakes=why,public=False,advantage=adv,disadvantage=dis)
        result=check(terms,self.rng)
        self.records.append({"terms":terms,"result":result})
        return result


def binary(result,policy):
    require(policy in ("threshold","degree"),"declare D01 binary interpretation for this adjudication")
    return result["met_dc"] if policy=="threshold" else result["degree"] in ("success","exceptional success","extraordinary success")


def maintained(db,caster):
    return [r[0] for r in db.execute("select id from effect where concentration=1 and caster=? order by id",(caster,))]


def stop_effect(db,ident):
    row=db.execute("select expiry from effect where id=?",(ident,)).fetchone()
    require(row,"unknown active effect")
    if row[0]: db.execute("update scheduled set resolved=1 where id=?",(row[0],))
    db.execute("delete from effect where id=?",(ident,))


def stop_concentration(db,caster):
    for ident in maintained(db,caster): stop_effect(db,ident)


def on_due(db,event):
    db.execute("delete from effect where expiry=?",(event,))


def protection(db,target,channel):
    return db.execute("select coalesce(sum(strongest),0) from (select max(power) as strongest from effect where target=? and channel=? group by spell)",(target,channel)).fetchone()[0]


def cancel_deadline(db,ident):
    row=db.execute("select deadline from survival where actor=?",(ident,)).fetchone()
    if row:
        db.execute("update scheduled set resolved=1 where id=?",(row[0],))
        db.execute("delete from survival where actor=?",(ident,))


def set_life(db,ident,actor,status):
    actor["life"]=status
    if status in ("dying","dead","stable"):
        actor["resources"]["hp"]=0
        stop_concentration(db,ident)
    cancel_deadline(db,ident)
    if status=="dying":
        event=uuid.uuid4().hex
        due=k.state(db)["seconds"]+18
        db.execute("insert into scheduled(id,due,prompt,decision,visible) values(?,?,?,1,1)",
                   (event,due,"A consequential event requires resolution.",))
        db.execute("insert into survival values(?,?)",(ident,event))


def resolve_deadline(db,event,choice):
    row=db.execute("select actor from survival where deadline=?",(event,)).fetchone()
    if row:
        require(choice in ("confirmed death","confirmed stabilization"),"explicit survival adjudication required")
        actor=c.load(db,row[0])
        set_life(db,row[0],actor,"dead" if choice=="confirmed death" else "stable")
        save(db,row[0],actor)


def harm_terms(terms):
    fields(terms,("dr","penetration","susceptibility","wound","lethal","injury_dc","binary"),
           ("concentration_loss","further","overkill"))
    integer(terms["dr"]); integer(terms["penetration"])
    require(terms["susceptibility"] in ("ordinary","resistant","immune","vulnerable"),"declare typed susceptibility")
    require(terms["wound"] in ("acute","hemorrhage","structural","catastrophic"),"invalid injury class")
    boolean(terms["lethal"]);integer(terms["injury_dc"],1)
    require(terms["binary"] in ("threshold","degree"),"declare binary adjudication before dice")
    if "further" in terms: integer(terms["further"],0,18)
    if "overkill" in terms: boolean(terms["overkill"])


def wound(actor,kind):
    wounds=actor.setdefault("wounds",[])
    if kind not in wounds: wounds.append(kind)


def damage(db,ident,actor,raw,channel,terms,rolls,traumatic=False):
    harm_terms(terms)
    living(actor)
    shield=protection(db,ident,"ward:"+channel)
    after=max(0,raw-max(0,terms["dr"]+shield-terms["penetration"]))
    amount=after*{"ordinary":2,"resistant":1,"immune":0,"vulnerable":3}[terms["susceptibility"]]//2
    if not amount: return 0
    info=c.derived(db,actor)
    prior=actor["resources"]["hp"]
    actor["resources"]["hp"]=max(0,prior-amount)
    actor["rest_until"]=None
    if traumatic:
        wound(actor,terms["wound"])
    elif amount*2>=info["maxima"]["hp"] or amount>=prior:
        test=rolls.check("Resist injury","VIT",info["effective"]["VIT"],0,0,terms["injury_dc"])
        if not binary(test,terms["binary"]): wound(actor,terms["wound"])
    if actor["resources"]["hp"]==0:
        if terms.get("overkill") and 2*(amount-prior)>=info["maxima"]["hp"]:
            set_life(db,ident,actor,"dead")
        elif actor.get("life")=="dying":
            loss=terms.get("further")
            require(loss is not None,"D02: predeclare survival-window change for further harm")
            db.execute("update scheduled set due=max(?,due-?) where id=(select deadline from survival where actor=?)",
                       (k.state(db)["seconds"],loss,ident))
        else: set_life(db,ident,actor,"dying" if terms["lethal"] else "stable")
    else:
        active=maintained(db,ident)
        if active:
            # Multiple effects require a declared case ruling. Never auto-select a loss.
            loss=active if len(active)==1 else terms.get("concentration_loss",[])
            require(loss and all(x in active for x in loss),"D05: predeclare concentration loss choice")
            roll=rolls.check("Maintain concentration","SPI",info["effective"]["SPI"],rank(actor,"Concentration"),0,max(10,amount//2))
            if not binary(roll,terms["binary"]):
                for effect in loss: stop_effect(db,effect)
    return amount


def consume_turn(db,actor,reaction=False):
    battle=db.execute("select turn from battle").fetchone()
    if not battle: return
    row=db.execute("select * from combatant where actor=?",(actor,)).fetchone()
    require(row,"actor outside encounter")
    if reaction:
        require(not row["reacted"],"reaction spent")
        db.execute("update combatant set reacted=1 where actor=?",(actor,))
    else:
        require(row["position"]==battle[0] and not row["acted"],"no action available")
        db.execute("update combatant set acted=1 where actor=?",(actor,))


def recover_mana(db,actor,seconds,view):
    if actor["resources"]["mp"] is None: return
    hours,remainder=divmod(actor.get("mana_seconds",0)+seconds,3600)
    actor["mana_seconds"]=remainder
    actor["resources"]["mp"]=min(view["maxima"]["mp"],actor["resources"]["mp"]+hours*(2+2*(max(0,view["effective"]["SPI"])//2)))


def timed_activity(db,ident,actor,seconds,safe):
    require(boolean(safe),"safe nonstrenuous activity required")
    require(not db.execute("select active from encounter_guard").fetchone()[0],"activity unavailable in combat")
    start=k.state(db)["seconds"]
    # A single concentration effect can expire inside a long quiet activity.
    focus=db.execute("select max(s.due) from effect e join scheduled s on s.id=e.expiry where e.caster=? and e.concentration=1",(ident,)).fetchone()[0]
    out=k.advance(db,integer(seconds,1))
    elapsed=out["seconds"]-start
    recover_mana(db,actor,max(0,out["seconds"]-max(start,focus or start)),c.derived(db,actor))
    actor["rest_until"]=None
    return out,elapsed


def spell_plan(db,a,caster,ref,entry):
    require(ref in caster["spells"] and caster["aptitude"]=="Kindled","requires known Kindled spell")
    require("program" in entry,"authored spell awaits executable mapping")
    stats=c.derived(db,caster)["effective"]
    require(stats["INT"]>=entry["int_gate"],"INT gate unmet")
    p=entry["program"]
    require(set(a["requirements"])==set(p["requirements"]),"unconfirmed casting conditions")
    stage=c.mastery_stage(caster,ref)
    mode=dict(p,accuracy=0)
    for key in ("refined","mastered")[:("Learned","Refined","Mastered").index(stage)]:
        mode.update(p.get("stages",{}).get(key,{}))
    require(integer(a["distance_m"])<=mode["range_m"],"target out of range")
    affinity=set(entry["currents"])<=set(caster["affinities"])
    prof=min(rank(caster,current) for current in entry["currents"])
    cost=entry["mp"]
    mode.update(affinity=affinity,prof=prof,stat=stats)
    if "proposal" in a or "modification" in a:
        require(not ("proposal" in a and "modification" in a),"choose one modification")
        if "proposal" in a:
            from .spells import validate_program
            proposal=a["proposal"]
            fields(proposal,("scope","justification","change"))
            require(set(proposal["scope"])==set(entry["currents"]),"improvisation exceeds current scope")
            label(proposal["justification"],2000)
            change=proposal["change"]
            validate_program({**p,"modifications":{"proposal":change}},entry["tier"],entry["concentration"])
        else:
            change=p.get("modifications",{}).get(a["modification"])
        require(change,"unreviewed modification parameters")
        kind=change["degree"]
        dc,extra={"cosmetic":(0,0),"minor":(12,1),"moderate":(16,2),"major":(20,4),
                  "fundamental":(change.get("dc"),change.get("surcharge"))}[kind]
        mode.update(effect=change["effect"],control_dc=dc,failure_mp=change["failure_mp"])
        cost+=extra
    if "overcast" in a:
        require("modification" not in a and "proposal" not in a,"D04: combined modifier ordering unresolved")
        intensity=a["overcast"]
        v=p.get("overcast",{}).get(intensity)
        require(v and v["perk"] in caster["perks"],"Overcast perk or reviewed scaling missing")
        factor={"enhanced":3,"greater":4,"extreme":6}[intensity]
        scaled=(cost*factor+1)//2
        if affinity and cost:
            require(max(1,scaled-1)==(max(1,cost-1)*factor+1)//2,"D04: affinity/Overcast ordering changes price")
        cost=scaled
        mode.update(effect=v["effect"])
        if "dc" in v: mode.update(control_dc=v["dc"],failure_mp=v["failure_mp"])
    mode["cost"]=max(1,cost-int(affinity)) if cost else 0
    return mode


def reservoir_draws(actor,choices,cost):
    draws={}
    for line in choices:
        fields(line,("focus","limit"))
        ident=label(line["focus"])
        require(ident not in draws and ident in actor.get("charges",{}),"unavailable or duplicate reservoir")
        draws[ident]=min(integer(line["limit"],1),actor["charges"][ident],cost)
        cost-=draws[ident]
    return draws,cost


def pay(db,ident,actor,cost,allow_vitality,reservoirs):
    draws,cost=reservoir_draws(actor,reservoirs,cost)
    for focus,charge in draws.items(): actor["charges"][focus]-=charge
    current=actor["resources"]["mp"]
    missing=max(0,cost-current)
    hp=2*missing
    require(not hp or boolean(allow_vitality),"vitality payment requires consent")
    require(actor["resources"]["hp"]>=hp,"insufficient combined resources")
    actor["resources"]["mp"]=max(0,current-cost)
    if hp:
        actor["resources"]["hp"]-=hp
        actor["vitality"]=actor.get("vitality",0)+hp
        if not actor["resources"]["hp"]: set_life(db,ident,actor,"stable")
    return {"mp":min(current,cost),"hp":hp,**({"reservoirs":draws} if draws else {})}


def cast(db,a,rolls):
    fields(a,("op","actor","target","spell","distance_m","requirements","vitality","public"),
           ("harm","dismiss","modification","proposal","overcast","binary","sacrificial_outcome","reservoirs"))
    ident=a["actor"]; target=a["target"]
    caster=c.load(db,ident)
    other=caster if ident==target else c.load(db,target)
    living(caster,True);living(other)
    ref=a["spell"]
    entry=c.record(db,ref,{"spell"})
    plan=spell_plan(db,a,caster,ref,entry)
    e=plan["effect"]
    boolean(a["vitality"])
    price=plan["cost"]
    reservoirs=a.get("reservoirs",[])
    _,remainder=reservoir_draws(caster,reservoirs,price)
    life_cost=2*max(0,remainder-caster["resources"]["mp"])
    require(life_cost<=caster["resources"]["hp"] and (not life_cost or a["vitality"]),"insufficient authorized payment")
    if life_cost==caster["resources"]["hp"]:
        require(a.get("sacrificial_outcome") in ("stable","dying","dead"),"D02/D03: declare outcome of last-HP sacrifice before roll")
    if entry["concentration"]:
        active=maintained(db,ident)
        capacity=1+sum(c.record(db,p,{"perk"}).get("bonuses",{}).get("extra_concentration",0) for p in caster["perks"])
        if len(active)>=min(3,capacity):
            require(a.get("dismiss") in active,"choose concentration to dismiss")
    consume_turn(db,ident)
    if e["op"]=="damage": harm_terms(a["harm"])
    succeeds=True
    if plan.get("control_dc"):
        require(a.get("binary") in ("threshold","degree"),"declare control outcome policy")
        test=rolls.check("Spell modification or Overcast control","INT",plan["stat"]["INT"],plan["prof"],2*plan["affinity"],plan["control_dc"])
        succeeds=binary(test,a["binary"])
    if succeeds and "dismiss" in a:
        require(a["dismiss"] in maintained(db,ident),"cannot dismiss another caster's effect")
        stop_effect(db,a["dismiss"])
    payment=pay(db,ident,caster,price if succeeds or plan.get("failure_mp")=="quoted" else 0,a["vitality"],reservoirs)
    if payment["hp"] and caster["resources"]["hp"]==0: set_life(db,ident,caster,a["sacrificial_outcome"])

    crit=False
    if succeeds and plan["resolve"]!="automatic":
        view=c.derived(db,other)
        physical=plan["resolve"]=="physical"
        channel="defense" if physical else "resistance"
        dc=view["physical_defense" if physical else "magical_resistance"]+protection(db,target,channel)
        roll=rolls.check("Spell attack","INT",plan["stat"]["INT"],plan["prof"],plan["accuracy"]+2*plan["affinity"],dc,"attack")
        succeeds=roll["hit"];crit=roll["double_base_dice"]
    result={"applied":succeeds,"payment":payment}
    if succeeds and other.get("life")!="dead":
        raw=max(0,rolls.dice("Spell magnitude",e["count"]*(1+crit),e["sides"],e["flat"]+(plan["stat"]["SPI"] if e["spi"] else 0))) if e["count"] else max(0,e["flat"]+(plan["stat"]["SPI"] if e["spi"] else 0))
        if e["op"]=="damage": result["damage"]=damage(db,target,other,raw,e["channel"],a["harm"],rolls)
        elif e["op"] in ("heal","mend"):
            old=other["resources"]["hp"]
            if e["op"]=="mend":
                other["wounds"]=[w for w in other.get("wounds",[]) if w not in ("acute","hemorrhage")]
                if other.get("life")=="dying": set_life(db,target,other,"stable")
            cap=max(0,c.derived(db,other)["maxima"]["hp"]-other.get("vitality",0))
            other["resources"]["hp"]=min(cap,old+raw)
            if other["resources"]["hp"]>0:
                cancel_deadline(db,target);other["life"]="alive"
            result["healed"]=other["resources"]["hp"]-old
        elif e["seconds"] and (not entry["concentration"] or caster["resources"]["hp"]>0):
            key=uuid.uuid4().hex
            due=k.state(db)["seconds"]+e["seconds"]
            channel=e["op"] if e["op"] in ("defense","resistance") else e["op"]+":"+e["channel"]
            db.execute("insert into scheduled(id,due,prompt,decision,visible) values(?,?,?,0,0)",(key,due,"Private effect expires"))
            db.execute("insert into effect values(?,?,?,?,?,?,?,?,?)",(key,ident,target,ref["id"],ref["version"],channel,raw,int(entry["concentration"]),key))
            result["effect_id"]=key
    caster["rest_until"]=None
    save(db,ident,caster)
    if target!=ident: save(db,target,other)
    return result


def dispatch(db,a,aid,slot,rng):
    op=a["op"]; rolls=Rolls(rng)
    public=boolean(a.get("public",False))
    if op=="cast":
        result=cast(db,a,rolls)
    elif op=="start_battle":
        fields(a,("op","actors","public"),("tie_order","ambush"))
        ids=a["actors"]
        require(isinstance(ids,list) and len(ids)>=2 and len(set(ids))==len(ids),"invalid combatants")
        require(not db.execute("select 1 from battle").fetchone(),"encounter already active")
        order=a.get("tie_order",ids)
        require(len(order)==len(ids) and set(order)==set(ids),"declare initiative tie ordering")
        ambush=a.get("ambush",[])
        require(set(ambush)<=set(ids),"unknown ambush participant")
        totals={}
        for ident in ids:
            actor=c.load(db,ident);living(actor,True)
            face=rolls.dice("Initiative",1,20)
            if ident in ambush: face=max(face,rolls.dice("Initiative advantage",1,20))
            totals[ident]=face+c.derived(db,actor)["effective"]["AGI"]
            actor["rest_until"]=None
            save(db,ident,actor)
        ids=sorted(order,key=lambda ident:-totals[ident])
        db.executemany("insert into combatant(actor,position,initiative) values(?,?,?)",((p,i,totals[p]) for i,p in enumerate(ids)))
        db.execute("insert into battle(singleton,turn,round) values(1,0,1)")
        db.execute("update encounter_guard set active=1")
        result={"order":ids,"round":1}
    elif op in ("end_turn","end_battle","move"):
        fields(a,("op","actor","public","meters") if op=="move" else ("op","actor","public"))
        b=db.execute("select turn,round,remaining from battle").fetchone()
        require(b,"no active battle")
        row=db.execute("select actor,moved,movement_limit from combatant where position=?",(b[0],)).fetchone()
        require(a["actor"]==row[0],"not active combatant")
        if op=="end_battle":
            db.execute("delete from combatant");db.execute("delete from battle");db.execute("update encounter_guard set active=0")
            result={"ended":True}
        elif op=="move":
            mover=c.load(db,row[0]);living(mover,True)
            require("restrained" not in mover.get("combat_conditions",{}),"movement restricted")
            meters=integer(a["meters"],0,row[2]-row[1])
            db.execute("update combatant set moved=moved+? where actor=?",(meters,row[0]))
            result={"moved_m":meters}
        else:
            total=db.execute("select count(*) from combatant").fetchone()[0]
            pos=(b[0]+1)%total
            result={}
            if pos==0:
                start=k.state(db)["seconds"]
                result=k.advance(db,b["remaining"])
                remaining=b["remaining"]-(result["seconds"]-start)
                if result["decision_required"]:
                    db.execute("update battle set remaining=?",(remaining,))
                    return result if public else {"concealed":True}
                db.execute("update battle set remaining=6")
                db.execute("update combatant set reacted=0,acted=0,moved=0,movement_limit=10,standard_weapon=null,offhand_used=0")
            db.execute("update battle set turn=?,round=round+?",(pos,int(pos==0)))
            result["active"]=db.execute("select actor from combatant where position=?",(pos,)).fetchone()[0]
    elif op=="maneuver":
        result=maneuver(db,a,rolls)
    elif op in ("attack","trauma","decisive"):
        result=physical(db,a,rolls)
    else:
        result=work(db,a,rolls)
    if rolls.records:
        db.execute("insert into dice values(?,?,?,?)",(aid,slot,k.encode(a),k.encode(rolls.records)))
    return result if public else {"concealed":True}


def physical(db,a,rolls,consume=True):
    op=a["op"]
    common=("op","actor","target","public","reason")
    if op=="attack":
        fields(a,common+("harm","weapon","skill","attribute","modifier","advantage","disadvantage"),
               ("reaction","maneuver","category","defending_item","cover","distance_m","effective_range_m"))
    elif op=="trauma":
        fields(a,common+("harm","count","sides","flat","category"))
        require(a["category"] in ("traumatic","catastrophic environment"),"exceptional justification required")
    else:
        fields(a,common+("defenseless","feasible","unprotected","uncertainty","outcome"),("test",))
    ident=a["actor"];target=a["target"]
    require(ident!=target,"use separate attacker and defender")
    actor=c.load(db,ident); other=c.load(db,target)
    living(actor,True);living(other)
    label(a["reason"],2000)
    if consume: consume_turn(db,ident)
    if op=="decisive":
        actor["rest_until"]=None
        save(db,ident,actor)
        require(all(a[key] is True for key in ("defenseless","feasible","unprotected")),"decisive preconditions unmet")
        require(a["outcome"] in ("stable","dying","dead"),"invalid decisive outcome")
        uncertain=boolean(a["uncertainty"])
        if uncertain:
            t=a["test"];fields(t,("stat","skill","dc","modifier","binary"))
            c.known_skill(db,t["skill"],actor["aptitude"])
            test=rolls.check("Decisive uncertainty",t["stat"],c.derived(db,actor)["effective"][t["stat"]],rank(actor,t["skill"]),integer(t["modifier"],-100,100),integer(t["dc"],1))
            if not binary(test,t["binary"]): return {"applied":False}
        wound(other,"catastrophic" if a["outcome"]=="dead" else "acute")
        set_life(db,target,other,a["outcome"])
        out={"life":other["life"]}
    else:
        terms=a["harm"]
        harm_terms(terms)
        if op=="trauma":
            raw=rolls.dice("Circumstantial traumatic damage",integer(a["count"],0,100),integer(a["sides"],2,100),integer(a["flat"],0))
            channel="physical"
        else:
            weapon={"damage":{"count":1,"sides":4},"properties":[],"damage_type":"bludgeoning"}
            if a["weapon"] is not None:
                require("disarmed" not in actor.get("combat_conditions",{}),"recover weapon before use")
                require(any(g["entry"]==a["weapon"] for g in actor["gear"]),"weapon not held in inventory")
                weapon=c.record(db,a["weapon"],{"weapon"})
            stat=a["attribute"];skill=a["skill"]
            require(skill in ("Unarmed","Bladed Weapons","Blunt Weapons","Polearms","Archery"),"unknown weapon proficiency")
            require(a["weapon"] is not None or skill=="Unarmed","invalid unarmed proficiency")
            ranged=skill=="Archery"
            require(stat=="AGI" if ranged else stat=="STR" or (stat=="AGI" and ("finesse" in weapon["properties"] or a["weapon"] is None)),"invalid attack attribute")
            bonus=c.derived(db,actor)["effective"][stat]
            dc=c.derived(db,other)["physical_defense"]+protection(db,target,"defense")
            defense=a.get("reaction")
            adv=boolean(a["advantage"]);dis=boolean(a["disadvantage"])
            category=a.get("category","ready")
            require(category in ("ready","unaware","compromised","restrained","defenseless"),"invalid readiness")
            adv=adv or category=="unaware"
            cover=a.get("cover","none")
            require(cover in ("none","partial","substantial"),"direct attack blocked by cover")
            dc+={"none":0,"partial":2,"substantial":5}[cover]
            if ranged and ("effective_range_m" in a or "distance_m" in a):
                reach=integer(a["effective_range_m"],1);distance=integer(a["distance_m"])
                require(distance<=2*reach,"beyond maximum range")
                dis=dis or distance>reach
            if "heavy" in weapon["properties"] and c.derived(db,actor)["effective"]["STR"]<2: dis=True
            if defense:
                require(defense in ("dodge","parry","shield_block") and (defense!="parry" or not ranged),"invalid defense reaction")
                living(other,True);consume_turn(db,target,True)
                reaction_cost=2
                if defense=="shield_block" or "defending_item" in a:
                    item=a["defending_item"]
                    require(any(g["entry"]==item for g in other["gear"]),"missing defending equipment")
                    if defense=="shield_block": dc+=2*c.record(db,item,{"shield"})["defense"]
                    elif defense=="parry" and "defensive" in c.record(db,item,{"weapon"})["properties"]: reaction_cost=1
                require(other["resources"]["sp"]>=reaction_cost,"insufficient reaction stamina")
                other["rest_until"]=None
                other["resources"]["sp"]-=reaction_cost
                if defense=="dodge": dis=True
                elif defense=="parry": dc+=3
            maneuver=a.get("maneuver","standard")
            require(maneuver in ("standard","heavy","called") or (not consume and maneuver=="offhand"),"unsupported maneuver")
            cost={"standard":0,"heavy":2,"called":3,"offhand":0}[maneuver]
            require(actor["resources"]["sp"]>=cost,"insufficient stamina")
            actor["rest_until"]=None
            actor["resources"]["sp"]-=cost
            mod=integer(a["modifier"],-100,100)
            dice=weapon["damage"]; channel=weapon["damage_type"]
            require(maneuver!="heavy" or dice["count"]==1,"D07 multi-die heavy attack unresolved")
            hit=rolls.check("Standard attack",stat,bonus,rank(actor,skill),mod-2*(maneuver=="heavy"),dc+5*(maneuver=="called"),"attack",adv,dis)
            if consume and maneuver=="standard":
                db.execute("update combatant set standard_weapon=? where actor=?",(k.encode(a["weapon"]),ident))
            save(db,ident,actor)
            if not hit["hit"]:
                save(db,target,other)
                return {"hit":False}
            damage_bonus=0 if ranged else bonus
            if not consume and a["op"]=="attack" and a.get("maneuver")=="offhand":
                damage_bonus=min(0,damage_bonus)
            raw=rolls.dice("Base damage",(dice["count"]+(maneuver=="heavy"))*(1+hit["double_base_dice"]),dice["sides"],damage_bonus)
        harm=damage(db,target,other,max(0,raw),channel,terms,rolls,op=="trauma" or a.get("maneuver")=="called")
        out={"damage":harm,"hit":True}
    save(db,target,other)
    return out


def work(db,a,rolls):
    ident=a["actor"];actor=c.load(db,ident);living(actor,True)
    op=a["op"]
    if op=="release_condition":
        fields(a,("op","actor","target","condition","reason","public"))
        label(a["reason"])
        target=c.load(db,a["target"])
        require(a["condition"] in target.get("combat_conditions",{}),"no matching condition")
        del target["combat_conditions"][a["condition"]]
        save(db,a["target"],target)
        return {"released":True}
    if op=="dismiss":
        fields(a,("op","actor","effect","public"))
        row=db.execute("select caster from effect where id=?",(a["effect"],)).fetchone()
        require(row and row[0]==ident,"cannot dismiss effect")
        stop_effect(db,a["effect"])
        return {"dismissed":True}
    if op=="stabilize":
        fields(a,("op","actor","target","dc","binary","public"))
        target=c.load(db,a["target"]);require(target.get("life")=="dying","target is not dying")
        consume_turn(db,ident)
        check=rolls.check("Stabilization","INT",c.derived(db,actor)["effective"]["INT"],rank(actor,"Medicine"),0,integer(a["dc"],1))
        passed=binary(check,a["binary"])
        if passed:
            set_life(db,a["target"],target,"stable")
            save(db,a["target"],target)
        return {"stabilized":passed}
    if op=="charge_reservoir":
        fields(a,("op","actor","focus","amount","seconds","public"))
        focus=a["focus"]
        require(any(g["entry"]==focus for g in actor["gear"]),"reservoir not carried")
        d=c.record(db,focus,{"focus"})
        rate=d.get("charge_seconds_per_mp")
        require(rate,"reservoir needs authored transfer rate")
        charges=actor.setdefault("charges",{})
        old=charges.get(focus["id"],0)
        amount=integer(a["amount"],1)
        require(actor["resources"]["mp"] is not None and amount<=actor["resources"]["mp"] and old+amount<=d["reservoir_mp"],"insufficient mana or capacity")
        seconds=integer(a["seconds"],1)
        require(seconds==amount*rate and not db.execute("select active from encounter_guard").fetchone()[0],"invalid transfer interval")
        start=k.state(db)["seconds"]
        out=k.advance(db,seconds)
        transferred=(out["seconds"]-start)//rate
        actor["resources"]["mp"]-=transferred
        charges[focus["id"]]=old+transferred
        out["transferred"]=transferred
        actor["rest_until"]=None
    elif op=="activity":
        fields(a,("op","actor","seconds","safe","public"))
        out,_=timed_activity(db,ident,actor,a["seconds"],a["safe"])
    elif op in ("award_mastery","practice_spell"):
        timed=op=="practice_spell"
        fields(a,("op","actor","spell","source","reason","public","seconds" if timed else "difficulty"))
        require(a["spell"] in actor["spells"],"unknown spell")
        spell=a["spell"]["id"];label(a["reason"])
        c.unique_award(db,ident,a["source"],"mastery:"+spell)
        out={}
        if timed:
            start=k.state(db)["seconds"]
            out=k.advance(db,integer(a["seconds"],1))
            units=2*(out["seconds"]-start)
            actor["rest_until"]=None
        else: units=c.AWARDS[a["difficulty"]]*3600
        bucket=actor.setdefault("mastery",{})
        bucket[spell]=bucket.get(spell,0)+units
        out["stage"]=c.mastery_stage(actor,a["spell"])
    elif op=="study_spell":
        fields(a,("op","actor","spell","method","seconds","source","public"),("exceptional_sxp","hybrid_allocation"))
        ref=a["spell"]; entry=c.record(db,ref,{"spell"})
        require(actor["aptitude"]=="Kindled" and ref not in actor["spells"],"ineligible study")
        require(all(dep in actor["spells"] for dep in k.lookup(db,ref["id"],ref["version"])["dependencies"] if k.lookup(db,dep["id"],dep["version"])["kind"]=="spell"),"missing spell prerequisite")
        require(actor["stats"]["INT"]>=entry["int_gate"],"natural learning gate unmet")
        label(a["source"])
        tier=entry["tier"]
        authored=entry.get("authored",{})
        hours=authored.get("learning_hours",(1,2,6,16,40,100)[tier])
        dc=authored.get("learning_dc",(5,10,14,18,22,26)[tier])
        rate={"independent":2,"qualified":4,"master":6,"incomplete":1}[a["method"]]
        progress=actor.setdefault("study",{}).setdefault(ref["id"],{"version":ref["version"],"credit":0,"required":hours*3600*20})
        require(progress["version"]==ref["version"],"study revision changed")
        eff=c.derived(db,actor)["effective"]["INT"]
        speed=rate*(10+eff)
        require(speed>0,"learning speed must be positive")
        needed=(progress["required"]-progress["credit"]+speed-1)//speed
        if needed>0:
            out,elapsed=timed_activity(db,ident,actor,min(integer(a["seconds"],1),needed),True)
        else:
            integer(a["seconds"]);out,elapsed={"decision_required":False},0
        progress["credit"]+=elapsed*speed
        if progress["credit"]>=progress["required"] and not out["decision_required"]:
            prof=min(rank(actor,x) for x in entry["currents"])
            test=rolls.check("Learn spell","INT",eff,prof,2*int(set(entry["currents"])<=set(actor["affinities"])),dc)
            degree=test["degree"]
            if degree in ("success","exceptional success","extraordinary success"):
                actor["spells"].append(ref)
                if degree!="success":
                    # Record an outstanding D06 award instead of choosing the amount.
                    actor.setdefault("pending_learning_awards",[]).append({"spell":ref,"degree":degree})
                del actor["study"][ref["id"]]
            else:
                percent={"severe failure":50,"failure":25,"near success":10}[degree]
                progress["required"]+=hours*3600*20*percent//100
            out["degree"]=degree
    elif op=="research":
        fields(a,("op","actor","project","stage","seconds","reason","public"),("spell","dc","binary","currents"))
        label(a["project"]);label(a["reason"])
        require(actor["aptitude"]=="Kindled","research requires channeling")
        stages=("concept","theory","experiment","refinement","register")
        projects=actor.setdefault("research",{})
        item=projects.setdefault(a["project"],{"next":0,"elapsed":0})
        index=item["next"]
        require(index<len(stages) and stages[index]==a["stage"],"research stage out of order")
        if index==0:
            ref=a["spell"]; d=c.record(db,ref,{"spell"})
            require(ref not in actor["spells"] and actor["stats"]["INT"]>=d["int_gate"],"invalid proposed technique")
            item.update(spell=ref)
        entry=c.record(db,item["spell"],{"spell"})
        seconds=integer(a["seconds"],0)
        out={"decision_required":False}
        if seconds:
            out,elapsed=timed_activity(db,ident,actor,seconds,True)
            item["elapsed"]+=elapsed
        if not out["decision_required"]:
            passed=True
            if index in (1,2):
                prof=rank(actor,"Spellcraft") if index==1 else min(rank(actor,x) for x in entry["currents"])
                test=rolls.check("Research stage","INT",c.derived(db,actor)["effective"]["INT"],prof,0,integer(a["dc"],1))
                passed=binary(test,a["binary"])
            if index==4:
                require(item["elapsed"]>=3*(1,2,6,16,40,100)[entry["tier"]]*3600,"insufficient baseline research time")
                require(item["spell"] not in actor["spells"],"already registered")
                actor["spells"].append(item["spell"])
            if passed: item["next"]+=1
            out["advanced"]=passed
    else: raise ValueError("unknown M3 action")
    save(db,ident,actor)
    return out


def audit_world(db):
    now=k.state(db)["seconds"]
    require(not db.execute("select 1 from scheduled where resolved=0 and due<?",(now,)).fetchone(),"overdue unresolved event")
    for row in db.execute("select e.*,s.due,s.resolved from effect e left join scheduled s on e.expiry=s.id"):
        require(row["expiry"] and row["resolved"]==0 and row["due"]>=now,"orphan effect expiry")
        integer(row["power"]); label(row["channel"])
        c.record(db,{"id":row["spell"],"version":row["version"]},{"spell"})
    for row in db.execute("select a.id,a.document,s.deadline,q.due,q.resolved,q.decision from actor a left join survival s on a.id=s.actor left join scheduled q on s.deadline=q.id"):
        dying=json.loads(row["document"]).get("life")=="dying"
        require(dying==(row["deadline"] is not None),"survival/life mismatch")
        if dying: require(row["decision"]==1 and row["resolved"]==0 and row["due"]>=now,"invalid survival deadline")
    members=list(db.execute("select * from combatant order by position"))
    battle=db.execute("select * from battle").fetchone()
    require(bool(members)==bool(battle),"combatant/battle mismatch")
    if battle:
        require(db.execute("select active from encounter_guard").fetchone()[0],"missing encounter lock")
        integer(battle["turn"],0,len(members)-1);integer(battle["round"],1)
        for i,row in enumerate(members):
            require(row["position"]==i and row["acted"] in (0,1) and row["reacted"] in (0,1),"invalid turn state")
            integer(row["moved"],0,row["movement_limit"])


def maneuver(db,a,rolls):
    name=a["name"];ident=a["actor"]
    actor=c.load(db,ident);living(actor,True)
    row=db.execute("select * from combatant where actor=?",(ident,)).fetchone()
    require(row,"maneuver requires an active battle")
    cost={"sprint":2,"disarm":3,"grapple":2,"shove":1,"cleave":4,"offhand":2}[name]
    require(actor["resources"]["sp"]>=cost,"insufficient maneuver stamina")
    actor["resources"]["sp"]-=cost
    if name!="offhand": consume_turn(db,ident)
    save(db,ident,actor)
    if name=="sprint":
        fields(a,("op","name","actor","public"))
        db.execute("update combatant set movement_limit=20 where actor=?",(ident,))
        return {"movement_allowance_m":20}
    if name in ("disarm","grapple","shove"):
        fields(a,("op","name","actor","target","opposition","public","outcome"))
        target=c.load(db,a["target"]);living(target)
        require(a["target"]!=ident,"invalid opposed target")
        require(a["outcome"] in {"disarm":("disarmed",),"grapple":("restrained",),"shove":("displaced","prone")}[name],"invalid maneuver outcome")
        require(a["opposition"].get("binary")=="threshold","D01: declare raw-total opposed adjudication")
        scores=[]
        for who,participant in (("attacker",actor),("defender",target)):
            t=a["opposition"][who];fields(t,("attribute","skill","modifier"))
            c.known_skill(db,t["skill"],participant["aptitude"])
            bonus=c.derived(db,participant)["effective"][t["attribute"]]+rank(participant,t["skill"])+integer(t["modifier"],-100,100)
            scores.append(rolls.dice("Opposed maneuver "+who,1,20,bonus))
        # Opposed ties favor the existing situation. Natural adjustments remain D01.
        won=scores[0]>scores[1]
        if won:
            target.setdefault("combat_conditions",{})[a["outcome"]]=ident
            save(db,a["target"],target)
        return {"applied":won}
    fields(a,("op","name","actor","attacks","public"),("adjacent",))
    hits=a["attacks"]
    require(isinstance(hits,list) and len(hits)==(2 if name=="cleave" else 1),"wrong maneuver attack count")
    if name=="cleave":
        require(a.get("adjacent") is True and hits[0]["target"]!=hits[1]["target"],"cleave requires adjacent distinct targets")
        require(hits[0]["weapon"]==hits[1]["weapon"] and "cleaving" in c.record(db,hits[0]["weapon"],{"weapon"})["properties"],"unsuitable weapon")
    else:
        require(row["standard_weapon"] and not row["offhand_used"],"offhand requires prior standard light attack")
        active=db.execute("select turn from battle").fetchone()[0]
        require(row["position"]==active,"not active combatant")
        first=json.loads(row["standard_weapon"]); second=hits[0]["weapon"]
        require(first and second and all("light" in c.record(db,x,{"weapon"})["properties"] for x in (first,second)),"two light weapons required")
        if first==second: require(any(g["entry"]==first and g["count"]>=2 for g in actor["gear"]),"second light weapon required")
        db.execute("update combatant set offhand_used=1 where actor=?",(ident,))
    return {"attacks":[physical(db,{**hit,"op":"attack","actor":ident,"public":a["public"],
                      "maneuver":"offhand" if name=="offhand" else "standard"},rolls,consume=False) for hit in hits]}


def cast_quote(db,q):
    fields(q,("actor","spell","requirements","distance_m"),("reservoirs","overcast","proposal","modification"))
    actor=c.load(db,q["actor"]);living(actor,True)
    plan=spell_plan(db,q,actor,q["spell"],c.record(db,q["spell"],{"spell"}))
    draws,remainder=reservoir_draws(actor,q.get("reservoirs",[]),plan["cost"])
    personal=min(actor["resources"]["mp"],remainder)
    sacrifice=2*(remainder-personal)
    cap=c.derived(db,actor)["maxima"]["hp"]-actor.get("vitality",0)-sacrifice
    return {"price_mp":plan["cost"],"reservoirs":draws,"personal_mp":personal,"vitality_hp":sacrifice,
            "recoverable_hp_after":max(0,cap),"affordable":actor["resources"]["hp"]>=sacrifice,
            "incapacitating_payment":bool(sacrifice and sacrifice==actor["resources"]["hp"])}


def concentration_view(db,ident):
    c.load(db,ident)
    return {"maintained":[dict(row) for row in db.execute(
        "select e.id,e.spell,e.version,s.due from effect e join scheduled s on s.id=e.expiry where e.caster=? and e.concentration=1 order by s.due,e.id",(ident,))]}
