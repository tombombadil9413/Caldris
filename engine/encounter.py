"""Shared player/NPC combat and casting dispatch. All writes use the caller's transaction."""
import json
import uuid
from . import ancestry as heritage, characters as c, kernel as k, equipment as eq, adjudication as adj
from .resolution import boolean, check, fields, identifier, integer, label, require
from .catalogue_map import BOWS, DRAWN_BOWS
from .people import beastly

ACTIONS={"cast","attack","trauma","decisive","dismiss","activity","award_mastery","practice_spell",
         "release_condition","award_current","maneuver","charge_reservoir","start_battle","end_turn","end_battle","move","study_spell","research","stabilize","reload","creature_ability","ritual"}
DEFAULT_PROGRESS={"allocated":0,"earned_units":0}


def rank(actor,skill):
    return c.skill_rank(actor["skills"].get(skill,DEFAULT_PROGRESS))


def living(actor,able=False):
    require(actor.get("life","alive")!="dead","true death is irreversible")
    if able: require(actor["resources"]["hp"]>0,"actor incapacitated")


def save(db,ident,actor):
    if "consumable.endurance_elixir" in actor["modifiers"]:   # integration B6: a stale in-flight copy cannot outlive the dose
        from .professions import reconcile_endurance
        reconcile_endurance(db,ident,actor)
    c.validate_actor(db,ident,actor)
    from .overload import sync
    sync(db, ident, actor)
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

    def check(self,why,stat,bonus,prof,mod,dc,kind="skill",adv=False,dis=False,who=None,lucky=False):
        terms=dict(op="check",kind=kind,attribute=stat,attribute_modifier=bonus,proficiency=prof,
                   modifier=mod,dc=dc,stakes=why,public=False,advantage=adv,disadvantage=dis)
        if lucky or (who is not None and heritage.lucky(who)): terms["lucky"]=True   # who: the document of the roller
        result=check(terms,self.rng)
        self.records.append({"terms":terms,"result":result})
        return result


def binary(result,policy):
    require(policy in ("threshold","degree"),"declare D01 binary interpretation for this adjudication")
    return result["met_dc"]


def maintained(db,caster):
    return [r[0] for r in db.execute("select id from effect where concentration=1 and caster=? order by id",(caster,))]


# Integration (B6): expiry and explicit removal reconcile the stored actor, and any in-flight copy on save.
ENDURANCE_EXPIRY_V1=True
ITEM_REACTION_V2=True


def endurance_targets(db,where,args):
    return [r[0] for r in db.execute("select target from effect where spell='consumable.endurance_elixir' and channel='attribute:VIT' and "+where,args)]


def stop_effect(db,ident):
    row=db.execute("select expiry from effect where id=?",(ident,)).fetchone()
    require(row,"unknown active effect")
    vit=endurance_targets(db,"id=?",(ident,))
    if row[0]: db.execute("update scheduled set resolved=1 where id=?",(row[0],))
    held=[r[0] for r in db.execute("select target from condition_instance where id=? and cause='spell'",(ident,))]
    db.execute("delete from effect where id=?",(ident,))
    if vit:
        from .professions import reconcile_stored
        for who in vit: reconcile_stored(db,who)
    # A burden, a retaliation, and each further part of one working end with it.
    for (part,) in db.execute("select id from effect where substr(id,1,?)=?",(len(ident)+1,ident+":")).fetchall():
        if db.execute("select 1 from effect where id=?",(part,)).fetchone(): stop_effect(db,part)
    db.execute("delete from condition_instance where id=? and cause='spell'",(ident,))
    released(db,held)


def stop_concentration(db,caster):
    for ident in maintained(db,caster): stop_effect(db,ident)


def on_due(db,event):
    row=db.execute("select actor from survival where deadline=?",(event,)).fetchone()
    if row:
        actor=c.load(db,row[0])
        set_life(db,row[0],actor,"dead");save(db,row[0],actor)
    for due in db.execute("select * from effect where expiry=? and channel like 'regrow:%'",(event,)).fetchall():
        from .professions import finish_regrowth
        finish_regrowth(db,due)
    held=[r[0] for r in db.execute("select target from condition_instance where expiry=? or cause='spell' and id in "
                                    "(select id from effect where expiry=?)",(event,event))]
    db.execute("delete from condition_instance where expiry=?",(event,))
    from .techniques import drop_limbs
    drop_limbs(db)
    db.execute("delete from condition_instance where cause='spell' and id in (select id from effect where expiry=?)",(event,))
    vit=endurance_targets(db,"expiry=?",(event,))
    db.execute("delete from effect where expiry=?",(event,))
    if vit:
        from .professions import reconcile_stored
        for who in vit: reconcile_stored(db,who)
    released(db,held)


ENHANCEMENTS=("defense","resistance","ward:","stride:","resist:","relief:")


def enhancement(db,target,channel):
    return db.execute("select coalesce(max(power),0) from effect where target=? and channel=?",(target,channel)).fetchone()[0]


def protection(db,target,channel):
    # QA-007 and R-M8-07(d): an enhancement channel (one capability, scope and condition) is one identical group
    # whatever its source (spell, dose or item): only the strongest active benefit counts, each source keeping its
    # own expiry. Unlike mechanics stay in distinct channels; hostile conditions still group per source spell.
    if channel=="defense": return shield_wall(db,target)+enhancement(db,target,channel)
    if channel in ENHANCEMENTS[:2] or channel.startswith(ENHANCEMENTS[2:]):
        return enhancement(db,target,channel)
    return db.execute("select coalesce(sum(strongest),0) from (select max(power) as strongest from effect where target=? and channel=? group by spell)",(target,channel)).fetchone()[0]


def cancel_deadline(db,ident):
    row=db.execute("select deadline from survival where actor=?",(ident,)).fetchone()
    if row:
        db.execute("update scheduled set resolved=1 where id=?",(row[0],))
        db.execute("delete from survival where actor=?",(ident,))


def interrupt_work(db, ident, actor):
    if "assigned_work" in actor:
        from .professions import queue_work
        queue_work(db, actor, ident, {"op":"pause_project", "project":actor["assigned_work"]["project"]})


def set_life(db,ident,actor,status,*,cause=None):
    require(actor.get("life")!="dead" or status=="dead","true death is irreversible")
    from . import limited
    if status!="alive" and actor.get("life","alive")=="alive":
        limited.record_defeat(db,ident)   # M8.2: alive to 0 HP inside an encounter (Relentless Assault's history)
    if status!="alive" and "creature" in actor and actor.get("life")!="dead":
        from .creatures import terms, zero_hp
        if terms(db,actor)["remains"]: status=zero_hp(db,ident,actor)   # R-M8-10: typed, terminal, no countdown
    if status == "dying":
        from .bindings import on_dying
        if on_dying(db, actor, cause):
            status = "stable"
    window=18
    if status=="dying" and cause=="lethal_damage" and actor.get("life","alive")=="alive":
        # Refuse Death: the initial dying window from non-instantly-lethal damage, after any ward has declined to
        # stabilize; once per encounter, automatic (conditional). Later damage keeps the native D02 shortening.
        use=limited.available(db,ident,actor,"refuse_death_seconds")
        if use:
            limited.spend(db,ident,use);window+=use[1]
    actor["life"]=status
    if status in ("dying","dead","stable"):
        from . import atlas
        atlas.pause(db,ident,"incapacitated")
    if status in ("dying","dead","stable"):
        interrupt_work(db, ident, actor)
        actor["resources"]["hp"]=0
        stop_concentration(db,ident)
        for link in db.execute("select * from condition_instance where source=? and cause='grapple'",(ident,)).fetchall():
            adj.remove_condition(db,link)
    cancel_deadline(db,ident)
    if status=="dying":
        event=uuid.uuid4().hex
        due=k.state(db)["seconds"]+window
        db.execute("insert into scheduled(id,due,prompt,decision,visible) values(?,?,?,0,0)",
                   (event,due,"Survival deadline",))
        db.execute("insert into survival values(?,?)",(ident,event))


def harm_terms(terms):
    fields(terms,("dr","penetration","susceptibility","wound","lethal","injury_dc","binary"),
           ("concentration_loss","further","overkill","location","severity","threat","structural","bypass_armor","situational_dr",
            "indomitable","shunt","bright_light"))
    require(terms.get("indomitable",True) is True,"Indomitable is declared as true or omitted")
    integer(terms["dr"]); integer(terms["penetration"])
    boolean(terms.get("bright_light",False));boolean(terms.get("bypass_armor",False));integer(terms.get("situational_dr",0))
    require(terms["susceptibility"] in ("ordinary","resistant","immune","vulnerable"),"declare typed susceptibility")
    require(terms["wound"] in ("acute","hemorrhage","structural","catastrophic"),"invalid injury class")
    boolean(terms["lethal"]);integer(terms["injury_dc"],1)
    require(terms["binary"] in ("threshold","degree"),"declare binary adjudication before dice")
    if "further" in terms: integer(terms["further"],0,18)
    if "overkill" in terms: boolean(terms["overkill"])


def harm_for(db,target,terms):
    """Shape and anatomical eligibility of declared harm terms against one target, before any RNG, action or
    payment (R-M8-08 c). damage() repeats the anatomical check as a backstop."""
    harm_terms(terms)
    if "creature" in target:
        from .creatures import injury_eligible, terms as beast
        injury_eligible(db,target,terms)
    require("bright_light" not in terms or "creature" in target and beast(db,target)["incorporeal"],"bright light is declared only against an incorporeal creature")


def wound(actor,kind,terms=None):
    actor.setdefault("injuries",[]).append(adj.injury(kind,terms or {}))
    actor.setdefault("wounds",[]).append(kind)


PHYSICAL=("bludgeoning","piercing","slashing")


def movement_held(db,ident):
    """QA-005: the conditions that limit voluntary movement outside battle. Restrained bars it; hampered halves it,
    so a walk runs at half pace (atlas.pace_divisor). Carriage as a declared passenger is distinct and stays allowed."""
    return sorted({r[0] for r in db.execute("select kind from condition_instance where target=? and kind in ('restrained','hampered')",(ident,))})


def hold_journey(db,ident):
    """A hold applied to a creature already travelling: restrained pauses the journey (existing travel rule); hampered
    halves a walker's pace from now on. A declared passenger's carriage is unaffected."""
    from .atlas import retime
    retime(db,ident)


def released(db,targets):
    """After holds end, a travelling creature's pace is recomputed (a hampered walker resumes full pace)."""
    from .atlas import retime
    for ident in sorted(set(targets)): retime(db,ident)


WEAPON_SKILLS={"bladed":"Bladed Weapons","blunt":"Blunt Weapons","polearms":"Polearms","archery":"Archery","unarmed":"Unarmed"}


def eligible(group,kind,magical=False):
    """Typed damage groups for wards and absorption pools: the whole event, one type, the physical types, or
    (R-M8-04) only the supernatural contribution of the event, never its mundane part."""
    if group=="supernatural": return magical
    return group=="event" or kind==group or (group=="physical" and kind in PHYSICAL)


def absorb(db,ident,parts,raw,pools,magical=None):
    """Absorption takes only HP loss that survives D08 mitigation: reaction pools first, then persistent pools
    in expiry order. Pools are whole HP; the single hit-boundary floor still governs the fractional remainder."""
    rows=db.execute("select e.id,e.channel,e.power from effect e join scheduled s on s.id=e.expiry "
                    "where e.target=? and e.channel like 'absorb:%' order by s.due,e.id",(ident,)).fetchall()
    stack=[(p,None) for p in pools]+[({"group":r["channel"][7:],"pool":r["power"]},r["id"]) for r in rows]
    parts=list(parts);magical=magical or [False]*len(raw)
    for pool,key in stack:
        room=sum(v for v,c,m in zip(parts,raw,magical) if eligible(pool["group"],c["type"],m))
        take=min(pool["pool"],int(room))
        pool["absorbed"]=pool.get("absorbed",0)+take
        left=take
        for i,c in enumerate(raw):
            if left and eligible(pool["group"],c["type"],magical[i]):
                cut=min(parts[i],left);parts[i]-=cut;left-=cut
        if key and take:
            if take>=pool["pool"]: stop_effect(db,key)
            else: db.execute("update effect set power=power-? where id=?",(take,key))
    return parts


def damage(db,ident,actor,raw,channel,terms,rolls,traumatic=False,pools=(),supernatural=False,natural=None,braced=0):
    harm_terms(terms)
    living(actor)
    indomitable=None
    if terms.get("indomitable"):
        # Indomitable, declared for the target before this event's RNG: rerolls a failed injury resistance check
        # once per encounter with the same modifiers; spent only if that check is made and fails.
        from . import limited
        indomitable=limited.require_available(db,ident,actor,"indomitable","Indomitable")
    if not isinstance(raw,list):
        traits=[] if terms["susceptibility"]=="ordinary" else [terms["susceptibility"]]
        raw=[dict(type=channel,raw=raw,armor=True,traits=traits)]
    # Supernatural origin is per component (R-M8-04): a mixed hit's mundane part keeps every protection against
    # mundane harm. A single flag applies to every component of a single-source event.
    flags=list(supernatural) if isinstance(supernatural,(list,tuple)) else [bool(supernatural)]*len(raw)
    require(len(flags)==len(raw) and all(type(f) is bool for f in flags),"one supernatural flag per component")
    if "creature" in actor:  # M8E: natural DR and authored type traits, for every source of harm
        from .creatures import protect
        raw,terms=protect(db,actor,raw,terms,flags,ident,natural)
    shield=protection(db,ident,"ward:"+channel)+(protection(db,ident,"ward:physical") if channel in PHYSICAL else 0)
    # P3: an active resistance effect adds D08's "resistant" trait to that damage type (once: traits do not stack).
    armor, _ = eq.primary_armor(db, actor)
    armor_resistance = armor.get("binding_resistance", ())
    raw = [dict(r, traits=r["traits"]+["resistant"])
           if "resistant" not in r["traits"] and (r["type"] in armor_resistance or r["type"]==heritage.held(actor).get("resist")
                                               or protection(db, ident, "resist:"+r["type"]))
           else r for r in raw]
    if "shunt" in terms:   # Thermal Shunt, declared for the target before the event's RNG
        from .enchanting import shunt
        raw=shunt(db,ident,actor,raw,terms["shunt"])
    parts=adj.mitigation(raw,(0 if terms.get("bypass_armor") else terms["dr"])+terms.get("situational_dr",0)+shield,terms["penetration"],
                         braced+(c.perk_effect(db,actor,"braced_dr") if actor.get("life","alive")=="alive" and actor["resources"]["hp"]>0
                                 and not db.execute("select 1 from condition_instance where target=? and kind='restrained'",(ident,)).fetchone() else 0))
    parts=absorb(db,ident,parts,raw,pools,flags)
    amount=int(sum(parts))
    if amount and "creature" in actor and any(v>0 and r["type"]=="fire" for v,r in zip(parts,raw)):
        actor["creature"]["burned"]=True   # C3: a troll's recovery stops after fire damage
    if not amount: return 0
    if "creature" in actor and any(v>0 and r["type"]=="radiant" for v,r in zip(parts,raw)):
        from .creatures import made_solid
        made_solid(db,ident,actor)
    info=c.derived(db,actor)
    interrupt_work(db, ident, actor)
    prior=actor["resources"]["hp"]
    actor["resources"]["hp"]=max(0,prior-amount)
    actor["rest_until"]=None
    overkill=traumatic and terms["lethal"] and terms.get("overkill") and 2*(amount-prior)>=info["maxima"]["hp"]
    if prior>0 and actor["resources"]["hp"]==0 and not overkill: heritage.relentless_endurance(db,ident,actor)
    if traumatic:
        wound(actor,terms["wound"],terms)
    elif amount*2>=info["maxima"]["hp"] or amount>=prior:
        perks=c.perk_bonuses(db,actor.get("perks",[]))
        test=rolls.check("Resist injury","VIT",info["effective"]["VIT"],0,perks.get("injury",0),terms["injury_dc"],who=actor)
        if not binary(test,terms["binary"]) and indomitable:
            from . import limited
            limited.spend(db,ident,indomitable)
            test=rolls.check("Resist injury (Indomitable reroll)","VIT",info["effective"]["VIT"],0,perks.get("injury",0),terms["injury_dc"],who=actor)
        if not binary(test,terms["binary"]): wound(actor,terms["wound"],terms)
    if actor["resources"]["hp"]==0:
        if overkill:
            set_life(db,ident,actor,"dead")
        elif actor.get("life")=="dying":
            now=k.state(db)["seconds"]
            deadline=db.execute("select deadline,due from survival join scheduled on id=deadline where actor=?",(ident,)).fetchone()
            if deadline["due"]-6<=now: set_life(db,ident,actor,"dead")
            else: db.execute("update scheduled set due=due-6 where id=?",(deadline["deadline"],))
        else: set_life(db,ident,actor,"dying" if terms["lethal"] else "stable",cause="lethal_damage")
    else:
        active=maintained(db,ident)
        for key in active:
            row=db.execute("select spell,version from effect where id=?",(key,)).fetchone()
            # a current focus needs the spell's currents; a creature's innate hold has no spell, so no focus applies
            currents=[] if row[0].startswith(("creature.","enchant.")) else c.record(db,{"id":row[0],"version":row[1]},{"spell"})["currents"]
            from .techniques import use_aid
            steady=c.perk_bonuses(db,actor.get("perks",[])).get("concentration",0)+use_aid(db,ident,"aid:conduit:round")
            roll=rolls.check("Maintain concentration","SPI",info["effective"]["SPI"],rank(actor,"Concentration"),steady+eq.focus_bonus(db,actor,"concentration",currents)-2*(info["arcane_status"]!="stable"),max(10,amount//2),who=actor)
            if not roll["met_dc"]: stop_effect(db,key)
    return amount


def turn_available(db,actor,reaction=False):
    battle=db.execute("select turn from battle").fetchone()
    if not battle: return False
    row=db.execute("select * from combatant where actor=?",(actor,)).fetchone()
    require(row,"actor outside encounter")
    if reaction:
        require(not row["reacted"],"reaction spent")
    else:
        require(row["position"]==battle[0] and not row["acted"],"no action available")
    return True


def consume_turn(db,actor,reaction=False):
    if turn_available(db,actor,reaction):
        column = "reacted" if reaction else "acted"
        db.execute(f"update combatant set {column}=1 where actor=?",(actor,))


def spend_item_reaction(db, defender, actor, prepared):
    from .bindings import spend_event_charge
    guard, state = prepared
    consume_turn(db, defender, True)
    spend_event_charge(actor, guard, state)
    actor["rest_until"] = None
    return guard


def recover_mana(db,actor,seconds,view):
    if actor["resources"]["mp"] is None: return
    hours,remainder=divmod(actor.get("mana_seconds",0)+seconds,3600)
    actor["mana_seconds"]=remainder
    regen=2+2*(max(0,view["effective"]["SPI"])//2)+c.perk_bonuses(db,actor["perks"]).get("mp_regen",0)
    actor["resources"]["mp"]=min(c.mana_ceiling(db,actor),actor["resources"]["mp"]+hours*regen)


def hold(db,held,seconds,**kw):
    """QA-P2-09: advance world time while an action holds actor documents in memory.

    Each held document is saved first, so a scheduled callback (an arrival, an expiry, a settlement) reads and writes
    the authoritative copy, then refreshed in place from what the callbacks left. The action's later deltas apply to
    the post-advance actor instead of overwriting it with a stale copy. Callers re-fetch any sub-object (a lot, a
    ritual, a project) they took before the advance: the refreshed document holds new objects."""
    end=k.state(db)["seconds"]+integer(seconds)
    if not db.execute("SELECT 1 FROM scheduled WHERE resolved=0 AND due<=? LIMIT 1",(end,)).fetchone():
        return k.advance(db,seconds,**kw)   # no event in the interval: no callback can write, so nothing to compose
    for who,doc in held: save(db,who,doc)
    out=k.advance(db,seconds,**kw)
    for who,doc in held:
        fresh=c.load(db,who); doc.clear(); doc.update(fresh)
    return out


def timed_activity(db,ident,actor,seconds,safe,also=(),until=None):
    require(boolean(safe),"safe nonstrenuous activity required")
    require(not db.execute("select active from encounter_guard").fetchone()[0],"activity unavailable in combat")
    start=k.state(db)["seconds"]
    # A single concentration effect can expire inside a long quiet activity.
    focus=db.execute("select max(s.due) from effect e join scheduled s on s.id=e.expiry where e.caster=? and e.concentration=1",(ident,)).fetchone()[0]
    out=hold(db,[(ident,actor),*also],integer(seconds,1),until=until)
    elapsed=out["seconds"]-start
    recover_mana(db,actor,max(0,out["seconds"]-max(start,focus or start)),c.derived(db,actor))
    actor["rest_until"]=None
    return out,elapsed


def staged_restraint(delta,declared,conditional):
    """A stage restraint with an authored `when` applies only if the DM declared that condition; otherwise the
    stage's restraint is dropped and the earlier one stands (e.g. Root Grip restrains only where roots suffice)."""
    r=delta.get("restraint")
    if not r or "when" not in r: return delta
    if r["when"] in declared:
        conditional.add(r["when"])
        return dict(delta,restraint={x:v for x,v in r.items() if x!="when"})
    return {x:v for x,v in delta.items() if x!="restraint"}


def spell_plan(db,a,caster,ref,entry,ritual=False):
    from .workings import Scroll, scroll_plan
    if isinstance(a,Scroll): return scroll_plan(db,a,caster,ref,entry,ritual)
    require(ref in caster["spells"] and caster["aptitude"]=="Kindled","requires known Kindled spell")
    from .catalogue_map import spell_program
    p=spell_program(ref,entry)
    require(p,"authored spell awaits executable mapping")
    require(bool(p.get("ritual"))==ritual,"a ritual spell is cast only through its ritual activity" if p.get("ritual") else "not a ritual spell")
    stats=c.derived(db,caster)["effective"]
    require(stats["INT"]>=entry["int_gate"],"INT gate unmet")
    stage=c.mastery_stage(caster,ref)
    mode=dict(p,accuracy=0,penetration=p.get("penetration",0))
    declared=set(a.get("requirements",()));conditional=set()
    for key in ("refined","mastered")[:("Learned","Refined","Mastered").index(stage)]:
        mode.update(staged_restraint(p.get("stages",{}).get(key,{}),declared,conditional))
    if "alternative" in a:
        require(not any(key in a for key in ("overcast","modification","proposal")),"an authored alternative is not combined with scaling")
        alt=mode.get("alternatives",{}).get(a["alternative"])
        require(alt,"alternative not available at this mastery")
        mode.update(effect=alt["effect"],**{x:alt[x] for x in ("rider","restraint","requirements") if x in alt})
    require(set(a["requirements"])==set(mode["requirements"])|conditional,"unconfirmed casting conditions: this spell needs exactly "+k.encode(sorted(mode["requirements"])))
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
            require(change.get("failure_mp","quoted")!="none" or change in p.get("modifications",{}).values(),"free failure requires a pinned preparation rule")
            validate_program({**p,"modifications":{"proposal":change}},entry["tier"],entry["concentration"])
        else:
            change=p.get("modifications",{}).get(a["modification"])
        require(change,"unreviewed modification parameters")
        kind=change["degree"]
        dc,extra={"cosmetic":(0,0),"minor":(12,1),"moderate":(16,2),"major":(20,4),
                  "fundamental":(change.get("dc"),change.get("surcharge"))}[kind]
        if kind!="cosmetic":   # Spell Architect / Arcane Innovator: creative modifications only, each extra MP minimum 1
            fx=c.perk_effects(db,caster)
            dc-=sum(fx.get("modification_dc_reduction",[]))
            if extra>0: extra=max(1,extra-sum(fx.get("modification_surcharge_reduction",[])))
        mode.update(effect=change["effect"],control_dc=dc,failure_mp=change.get("failure_mp","quoted"),modified=True)
        cost+=extra
    factor=2
    require("overcast_control" not in a or a.get("overcast")=="extreme","only Extreme Overcast declares its own control check")
    if "overcast" in a and "overcast" not in p:
        # Section 5: the general rule for catalogue spells. The one scaled quantity is the rolled magnitude (dice, flat
        # and SPI) of damage, healing or an absorption pool; D04 multiplies the discounted cost by the same intensity.
        intensity=a["overcast"]
        require(intensity in OVERCAST,"unknown Overcast intensity")
        factor=OVERCAST[intensity]
        require(factor in c.perk_effects(db,caster).get("overcast_halves",[]),"Overcast perk missing")
        require(entry["tier"]>0 and scalable(mode),"this spell has no scalable magnitude")
        mode["scale"]=factor
        if "overcast_control" in a:
            fields(a["overcast_control"],("dc","reason"));label(a["overcast_control"]["reason"])
            require(not mode.get("control_dc"),"combined control needs authored risk")
            mode.update(control_dc=integer(a["overcast_control"]["dc"],1,100),failure_mp="quoted")
    elif "overcast" in a:
        intensity=a["overcast"]
        v=p.get("overcast",{}).get(intensity)
        require(v and v["perk"] in caster["perks"],"Overcast perk or reviewed scaling missing")
        factor={"enhanced":3,"greater":4,"extreme":6}[intensity]
        if "modification" in a or "proposal" in a:
            changed={key:value for key,value in v["effect"].items() if value!=p["effect"][key]}
            require(all(mode["effect"][key] in (p["effect"][key],value) for key,value in changed.items()),"combined effect needs authored scaling")
            mode["effect"]={**mode["effect"],**changed}
        else: mode.update(effect=v["effect"])
        if "dc" in v:
            require(not mode.get("control_dc"),"combined control needs authored risk")
            mode.update(control_dc=v["dc"],failure_mp=v.get("failure_mp","quoted"))
    discounts={}
    for d in p.get("discounts",[]):
        source=d["source"]
        eligible=(source in caster["perks"] if d["kind"]=="perk" else
                  (stage=="Mastered" or stage==source) if d["kind"]=="mastery" else
                  any(g["entry"]==source and eq.active(g) for g in caster["gear"]))
        if eligible: discounts[d["group"]]=max(discounts.get(d["group"],0),d["amount"])
    mode["cost"]=(max(1,cost-int(affinity)-sum(discounts.values()))*factor+1)//2 if cost else 0
    from .workings import Prepaid, shaped
    if isinstance(a,Prepaid): mode["cost"]=0   # paid when the matrix was set
    if "actor" in a and ({"somatic","verbal","focus"}&set(mode["requirements"])): require(not shaped(db,a["actor"]),"this animal form has neither voice nor hands to cast with")
    return mode


OVERCAST={"enhanced":3,"greater":4,"extreme":6}   # halves: x1.5, x2, x3


def scalable(mode):
    e=mode["effect"]
    return e["op"] in ("damage","heal","mend","absorb") and bool(e["count"] or e["spi"]) and not any(key in mode for key in ("zone","ritual","reaction","antimagic"))


def scaled(raw,plan):
    """Overcast on the whole rolled magnitude, rounded down once."""
    return raw*plan["scale"]//2 if "scale" in plan else raw


def impaired(db,ident,sight):
    """O1 holds on the attacker itself: a nightmare imposes disadvantage on all its attacks; being unable to see
    or misdirected does so on attacks declared sight-dependent."""
    if db.execute("select 1 from effect where target=? and channel='condition:terror'",(ident,)).fetchone(): return True   # terror field
    kinds=("nightmare","unseeing","misdirected") if sight else ("nightmare",)
    return bool(db.execute(f"select 1 from condition_instance where target=? and cause='spell' and kind in ({','.join('?'*len(kinds))}) limit 1",(ident,*kinds)).fetchone())


def afflictions(db,ident):
    """The attacker's own dread (disadvantage on its next attack roll, then expended), hindrance (its next action,
    C2) and pain (attack penalty)."""
    dreaded=expend_dread(db,ident,1)
    return protection(db,ident,"condition:pain"),expend_hindered(db,ident) or dreaded


def expend_hindered(db,ident,kind="hindered"):
    """C2 shade lash: disadvantage on the creature's next action (attack, spell attack or check), then expended.
    C3 numbing (kind "numbed") is the same, for the next physically demanding check only."""
    row=db.execute("select id from effect where target=? and channel=? order by id limit 1",(ident,"condition:"+kind)).fetchone()
    if not row: return False
    stop_effect(db,row["id"])
    return True


def expend_dread(db,ident,part):
    """Dread parts are bits of the effect's power: 1 = the next attack roll, 2 = the next intimidation-resistance
    check (Mastered). Each is expended separately; the effect ends when nothing is left."""
    row=db.execute("select id,power from effect where target=? and channel='condition:dread' and (power & ?)!=0 order by id limit 1",(ident,part)).fetchone()
    if not row: return False
    if row["power"]==part: stop_effect(db,row["id"])
    else: db.execute("update effect set power=power-? where id=?",(part,row["id"]))
    return True


def sight_guard(db,target,actor):
    """A declared sight-dependent attack against a blurred or duplicated creature has disadvantage. Blur covers its
    first N such attacks each round; otherwise one duplicate is spent. They never stack on the same attack."""
    if db.execute("select 1 from effect where target=? and channel in ('state:invisible','state:invisible_lasting')",(target,)).fetchone(): return True
    rnd=k.state(db)["seconds"]//6
    used=actor.get("sight_guard",{})
    live={r["id"]:r["power"] for r in db.execute("select id,power from effect where target=? and channel='condition:blur' order by id",(target,))}
    used={key:v for key,v in used.items() if key in live and v[0]==rnd}
    hit=next((key for key,n in live.items() if used.get(key,[rnd,0])[1]<n),None)
    if hit: used[hit]=[rnd,used.get(hit,[rnd,0])[1]+1]
    if used: actor["sight_guard"]=used
    else: actor.pop("sight_guard",None)
    if hit: return True
    double=db.execute("select id,power from effect where target=? and channel='condition:double' order by id limit 1",(target,)).fetchone()
    if not double: return False
    if double["power"]<=1: stop_effect(db,double["id"])
    else: db.execute("update effect set power=power-1 where id=?",(double["id"],))
    return True


def reveal(db,ident):
    """A hostile action ends the invisibility that lasts only until one (shadow body); shadow pass survives it."""
    for (key,) in db.execute("select id from effect where target=? and channel='state:invisible'",(ident,)).fetchall(): stop_effect(db,key)


def reaction_spell(db,spec,defender,actor,triggers,kinds,rolls,source):
    """A protective spell cast as a declared reaction to one incoming event, before that event's RNG (D07).
    It protects only that event; nothing persists, so nothing can be replayed or carried into a later attack."""
    from .spells import spi_term
    fields(spec,("caster","spell","distance_m","requirements","vitality"),("reservoirs","willing","relay"))
    who=spec["caster"]
    require(who!=source,"the source of the event cannot react to it")
    caster=actor if who==defender else c.load(db,who)
    living(caster,True)
    ref=spec["spell"];entry=c.record(db,ref,{"spell"})
    plan=spell_plan(db,spec,caster,ref,entry)
    reaction=plan.get("reaction")
    require(reaction and reaction["trigger"] in triggers,"ineligible reaction trigger")
    stored=None
    if "relay" in spec:   # Ward Relay: the bearer's own reaction releases a ward paid for beforehand
        stored=db.execute("select * from effect where id=?",(label(spec["relay"]),)).fetchone()
        require(stored and stored["target"]==defender and stored["caster"]==who and stored["channel"].startswith("relay:"),"no such stored ward")
        _,kept,lot=stored["channel"].split(":",2)
        line=eq.lot(actor,lot)
        require(kept==ref["id"] and eq.where(line) in eq.ON_BODY and line.get("condition",1)>0,"the prepared focus is not at hand")
        require("reservoirs" not in spec,"a stored ward is already paid")
    elif who!=defender:
        require(plan.get("targets")=="self_or_willing" and spec.get("willing") is True,"protected creature must be eligible and willing")
    e=plan["effect"]
    require(e["op"]!="absorb" or any(eligible(e["channel"],kind,"supernatural_damage" in triggers) for kind in kinds),"reaction cannot protect against this damage type")
    boolean(spec["vitality"])
    consume_turn(db,defender if stored else who,True)
    payment=pay(db,who,caster,0 if stored else plan["cost"],spec["vitality"],spec.get("reservoirs",[]))
    if stored: stop_effect(db,stored["id"])
    spi=spi_term(e,plan["stat"]["SPI"])
    power=max(0,rolls.dice("Reaction magnitude",e["count"],e["sides"],e["flat"]+spi) if e["count"] else e["flat"]+spi)
    caster["rest_until"]=None
    if who!=defender: save(db,who,caster)
    out={"spell":ref,"caster":who,"payment":payment}
    if e["op"]=="defense": out["defense"]=power
    elif e["op"]=="condition": out["disadvantage"]=True
    else: out["pool"]={"group":e["channel"],"pool":power}
    return out


def reservoir_draws(*args):
    """Integration (B3): quote base and bound compartments together (explicit lot and compartment) before any mutation.
    reservoir_draws(db, actor, choices, cost). The original three-argument form (actor, choices, cost) is kept for the
    base compartment only (a bound compartment needs the database), so existing callers and tests are unchanged."""
    if len(args)==3:
        actor,choices,cost=args
        require(not any(isinstance(x,dict) and x.get("compartment","base")!="base" for x in choices),"bound compartment needs the database")
        return eq.quote_reservoir_draws(None,actor,choices,cost)
    return eq.quote_reservoir_draws(*args)


def pay(db,ident,actor,cost,allow_vitality,reservoirs):
    draws,cost=reservoir_draws(db,actor,reservoirs,cost)
    eq.spend_reservoir_draws(db,actor,draws)
    current=actor["resources"]["mp"]
    free=c.spendable_mp(actor) or 0   # a ritual's reserved MP cannot fund any other payment
    missing=max(0,cost-free)
    rule=set(c.perk_effects(db,actor).get("vitality_rule",[]))
    # Blood Mastery replaces Blood Channel's rule: 1 HP per missing MP; Blood Channel: 1 for the first, then 2.
    hp=missing if "mastery" in rule else 2*missing-1 if "channel" in rule and missing else 2*missing
    require(not hp or boolean(allow_vitality),"vitality payment requires consent")
    require(actor["resources"]["hp"]>=hp,"insufficient combined resources")
    if cost: actor["resources"]["mp"]=current-min(free,cost)   # a scroll costs nothing, whoever reads it
    if hp:
        actor["resources"]["hp"]-=hp
        actor["vitality"]=actor.get("vitality",0)+hp
        if not actor["resources"]["hp"]: set_life(db,ident,actor,"stable")
    legacy={name:mp for (name,kind),mp in draws.items() if kind=="base"}
    return {"mp":min(free,cost),"hp":hp,**({"reservoirs":legacy} if legacy else {}),
            **({"compartments":[{"lot":name,"compartment":kind,"mp":mp} for (name,kind),mp in draws.items()]} if draws else {})}


def in_stasis(db,ident):
    return bool(db.execute("select 1 from effect where target=? and channel='state:stasis'",(ident,)).fetchone())


def restore(db,target,other,e,raw,self_sacrifice):
    """Heal or Mend one living creature within its recoverable ceiling (D02)."""
    require(not in_stasis(db,target),"a creature in stasis cannot recover")
    from .creatures import biological
    biological(db,other,"ordinary healing")
    old=other["resources"]["hp"]
    if e["op"]=="mend":
        other["injuries"]=[i for i in other.get("injuries",[]) if i["type"] not in ("acute","hemorrhage")]
        other["wounds"]=[i["type"] for i in other["injuries"]]
        if other.get("life")=="dying": set_life(db,target,other,"stable")
    cap=max(0,c.derived(db,other)["maxima"]["hp"]-other.get("vitality",0))
    other["resources"]["hp"]=0 if self_sacrifice and old==0 else min(cap,old+raw)
    if other["resources"]["hp"]>0:
        cancel_deadline(db,target);other["life"]="alive"
    return other["resources"]["hp"]-old


def counter_ready(db,a,entry,plan):
    if "counter" not in a: return None
    from .antimagic import prepare_counter
    return prepare_counter(db,a["counter"],a["actor"],entry,plan)


def countered(db,ident,caster,countering,plan,payment,rolls):
    """The interrupted spell has no effect and no hit or target rolls; both sides have paid."""
    from .antimagic import resolve_counter
    out=resolve_counter(db,countering,plan,rolls)
    if not out["succeeded"]: return None
    caster["rest_until"]=None
    save(db,ident,caster)
    return {"applied":False,"payment":payment,"countered":out}


def cast_group(db,a,rolls):
    """A reviewed restoration on several distinct, declared, willing creatures, each in range; one payment, a
    separate roll and SPI per creature. No area inference: every recipient is named."""
    from .spells import spi_term
    fields(a,("op","actor","targets","spell","requirements","vitality","public"),("reservoirs","overcast","counter"))
    ident=a["actor"];caster=c.load(db,ident);living(caster,True)
    ref=a["spell"];entry=c.record(db,ref,{"spell"})
    group=a["targets"]
    require(isinstance(group,list) and group,"declare the recipients")
    for t in group:
        fields(t,("target","distance_m","willing"))
        require(t["willing"] is True,"recipients must be willing")
    ids=[t["target"] for t in group]
    require(len(set(ids))==len(ids),"recipients must be distinct")
    plan=spell_plan(db,{**a,"distance_m":max(integer(t["distance_m"]) for t in group)},caster,ref,entry)
    require(plan.get("group") and len(group)<=plan["group"]["max"],"too many recipients for this mastery")
    e=plan["effect"]
    people={t:(caster if t==ident else c.load(db,t)) for t in ids}
    from .creatures import biological
    for other in people.values(): living(other);biological(db,other,"ordinary healing")
    countering=counter_ready(db,a,entry,plan)
    consume_turn(db,ident)
    payment=pay(db,ident,caster,plan["cost"],boolean(a["vitality"]),a.get("reservoirs",[]))
    if countering:
        stopped=countered(db,ident,caster,countering,plan,payment,rolls)
        if stopped: return stopped
    healed={}
    for t,other in people.items():
        spi=spi_term(e,plan["stat"]["SPI"])
        raw=scaled(max(0,rolls.dice("Spell magnitude",e["count"],e["sides"],e["flat"]+spi)),plan)
        healed[t]=restore(db,t,other,e,raw,t==ident and payment["hp"])
    caster["rest_until"]=None
    for t,other in people.items():
        if t!=ident: save(db,t,other)
    save(db,ident,caster)
    return {"applied":True,"payment":payment,"healed":healed}


COVER={"none":0,"partial":2,"substantial":5}


def cast_area(db,a,rolls):
    """R-M8-01 area damage. Exposure is declared before RNG with a basis per creature; each must be alive and
    actually present at the caster's place (battle membership is not evidence). One payment; then, per target in
    declared order, its own attack roll, its own base dice (crits double them, never SPI), SPI once and its own
    D08 mitigation. Excluded creatures are recorded with their reason."""
    from .spells import spi_term
    from . import techniques as tq
    fields(a,("op","actor","spell","distance_m","requirements","vitality","public","shape","exposed"),
           ("reservoirs","excluded","sight_dependent","overcast","counter"))
    ident=a["actor"];caster=c.load(db,ident);living(caster,True)
    ref=a["spell"];entry=c.record(db,ref,{"spell"})
    plan=spell_plan(db,a,caster,ref,entry)
    area=plan.get("area")
    require(area,"spell has no reviewed area")
    require(a["shape"] in area["shapes"],"area shape not available at this mastery")
    exposed=a["exposed"]
    require(isinstance(exposed,list) and (0 if plan.get("zone") else 1)<=len(exposed)<=area.get("max",64),"exposure exceeds the authored target limit")
    for t in exposed:
        fields(t,("target","basis","harm"),("cover","separation_m")+tq.SPELL_DEFENSE)
        label(t["basis"]);harm_terms(t["harm"])
        require(t.get("cover","none") in COVER,"a totally covered creature cannot be exposed")
        if "separation_m" in area: require(integer(t.get("separation_m",0))<=area["separation_m"],"chain separation exceeds the authored limit")
    ids=[t["target"] for t in exposed]
    require(len(set(ids))==len(ids),"a creature is exposed only once per cast")
    for x in a.get("excluded",[]):
        fields(x,("target","reason"));label(x["reason"])
        require(x["target"] not in ids,"a creature cannot be both exposed and excluded")
    people={t:(caster if t==ident else c.load(db,t)) for t in ids}
    from .atlas import colocated, fixed_place
    for t,other in people.items():
        living(other)
    # QA-P2-04 audit: effective presence (a journey is not its stored origin), before payment or dice.
    require(colocated(db,[ident]+ids),"exposed creature is not present")
    if plan.get("zone"):
        require(fixed_place(db,ident)==caster.get("place"),"a persistent zone needs a fixed place")
    for t in exposed: harm_for(db,people[t["target"]],t["harm"])   # R-M8-08 (c), before payment or dice
    zone=plan.get("zone")
    if zone:   # A2: a persistent zone is maintained by concentration, within the caster's capacity
        require(entry["concentration"],"a zone is maintained by concentration")
        active=maintained(db,ident)
        capacity=1+c.perk_bonuses(db,caster["perks"]).get("extra_concentration",0)
        require(len(active)<min(3,capacity),"concentration capacity is full: dismiss an effect first")
    countering=counter_ready(db,a,entry,plan)
    consume_turn(db,ident)
    payment=pay(db,ident,caster,plan["cost"],boolean(a["vitality"]),a.get("reservoirs",[]))
    if countering:
        stopped=countered(db,ident,caster,countering,plan,payment,rolls)
        if stopped: return stopped
    defended={t["target"]:tq.spell_defense(db,t["target"],people[t["target"]],t,plan["resolve"]) for t in exposed}
    e=plan["effect"];spi=spi_term(e,plan["stat"]["SPI"])
    pain,dreaded=afflictions(db,ident) if plan["resolve"]!="automatic" else (0,False)
    outcome={}
    key=uuid.uuid4().hex if zone else None
    if zone:
        from . import zones
        due=k.state(db)["seconds"]+zone["seconds"]
        db.execute("insert into scheduled(id,due,prompt,decision,visible) values(?,?,?,0,0)",(key,due,"Private effect expires"))
        db.execute("insert into effect values(?,?,?,?,?,?,?,?,?)",(key,ident,ident,ref["id"],ref["version"],"zone:"+e["channel"],0,1,key))
        from .antimagic import pin_basis
        pin_basis(db,key,entry,plan)
        zterms=zones.open_zone(db,ident,ref,entry,plan,caster,a["shape"],key)
        now=round_key(db)
    if exposed: reveal(db,ident)
    for t in exposed:
        who=t["target"];other=people[who]
        if other.get("life")=="dead": outcome[who]={"hit":False,"dead":True};continue
        crit=False;hit=True
        if plan["resolve"]!="automatic":
            physical=plan["resolve"]=="physical"
            view=c.derived(db,other)
            dc=view["physical_defense" if physical else "magical_resistance"]+protection(db,who,"defense" if physical else "resistance")+COVER[t.get("cover","none")]+(defended[who] or {}).get("resistance",0)
            dis=bool((defended[who] or {}).get("disadvantage")) or dreaded or impaired(db,ident,a.get("sight_dependent") is True);dreaded=False
            if boolean(a.get("sight_dependent",False)) and not dis: dis=sight_guard(db,who,other)
            roll=rolls.check("Area spell attack","INT",plan["stat"]["INT"],plan["prof"],plan["accuracy"]+2*plan["affinity"]+eq.focus_bonus(db,caster,"spell_attack",entry["currents"])-pain,dc,"attack",dis=dis,who=caster)
            told={"defense":tq.spell_defended(db,who,other,defended[who],roll)} if defended[who] else {}
            hit=roll["hit"];crit=roll["double_base_dice"]
        else: told={}
        if not hit:
            if zone: zones.record(db,key,who,now,False)
            outcome[who]={"hit":False,**told};continue
        if zone:
            count,sides,extra=zones.dice_for(db,key,who,zterms)
            raw=max(0,rolls.dice("Area spell damage",count*(1+crit),sides,e["flat"]+extra)) if count else 0
            zones.record(db,key,who,now,True)
            raw=zones.components(raw,zterms,t["harm"])
        else: raw=scaled(max(0,rolls.dice("Area spell damage",e["count"]*(1+crit),e["sides"],e["flat"]+spi)),plan)
        terms=dict(t["harm"],penetration=t["harm"]["penetration"]+plan["penetration"])
        outcome[who]={"hit":True,**told,"damage":damage(db,who,other,raw,e["channel"],terms,rolls,supernatural=True)}
        if zone or plan.get("topple"):
            from .zones import thrown_down
            thrown_down(db,ident,who,other,zterms if zone else dict(topple=True),outcome[who])
        if plan.get("penalty") and other.get("life","alive")=="alive":
            outcome[who]["penalty"]=sense_penalty(db,ident,who,ref,plan["penalty"])
    caster["rest_until"]=None
    for who,other in people.items():
        if who!=ident: save(db,who,other)
    save(db,ident,caster)
    return {"applied":True,"payment":payment,"area":{"shape":a["shape"],"size_m":area["size_m"]},"targets":outcome,
            **({"zone":key,"zone_seconds":zone["seconds"]} if zone else {}),
            **({"excluded":a["excluded"]} if a.get("excluded") else {})}


def cast_second(db,a,rolls):
    """A mastered spell that may include a second creature: one payment and one action, each creature resolved on its
    own. For a hostile spell both stay under the one concentration, and one creature's escape leaves the other held."""
    a=dict(a);extra=a.pop("also")
    fields(extra,("target","distance_m"))
    require(not {"modification","proposal","overcast","backlash","alternative"}&a.keys(),"a second creature is included only in the ordinary casting")
    ident=a["actor"];ref=a["spell"];entry=c.record(db,ref,{"spell"})
    plan=spell_plan(db,{**a,"distance_m":extra["distance_m"]},c.load(db,ident),ref,entry)
    require(plan.get("second"),"this mastery includes no second creature")
    who=extra["target"]
    require(who!=a["target"],"name two different creatures")
    e=plan["effect"];hostile=plan["resolve"]!="automatic"
    require(not hostile or who!=ident,"a caster cannot restrain themselves")
    from .atlas import colocated
    require(colocated(db,[ident,who]),"the second creature is not present");living(c.load(db,who))
    held=plan.get("restraint")
    require(not held or not db.execute("select 1 from condition_instance where target=? and source=? and kind=?",(who,ident,held["condition"])).fetchone(),"condition already applied by source")
    out=cast(db,a,rolls)
    if "countered" in out: return out
    first=out.get("effect_id")
    if hostile:
        caster=c.load(db,ident);other=c.load(db,who)
        dc=c.derived(db,other)["magical_resistance"]+protection(db,who,"resistance")
        pain,dreaded=afflictions(db,ident)
        roll=rolls.check("Spell attack","INT",plan["stat"]["INT"],plan["prof"],plan["accuracy"]+2*plan["affinity"]+eq.focus_bonus(db,caster,"spell_attack",entry["currents"])-pain,dc,"attack",
                         dis=dreaded or impaired(db,ident,a.get("sight_dependent") is True),who=caster)
        if not roll["hit"] or caster["resources"]["hp"]<=0 or other.get("life")=="dead": return {**out,"second":{"target":who,"applied":False}}
    key=first+":2" if first else uuid.uuid4().hex
    if e["op"]=="check":
        for (old,) in db.execute("select id from effect where target=? and spell=? and channel=? and id<>?",(who,ref["id"],"check:"+e["channel"],key)).fetchall(): stop_effect(db,old)
    db.execute("insert into scheduled(id,due,prompt,decision,visible) values(?,?,?,0,0)",(key,k.state(db)["seconds"]+e["seconds"],"Private effect expires"))
    db.execute("insert into effect values(?,?,?,?,?,?,?,?,?)",(key,ident,who,ref["id"],ref["version"],e["op"]+":"+e["channel"],e["flat"],int(entry["concentration"] and not first),key))
    from .antimagic import pin_basis
    pin_basis(db,key,entry,plan)
    if held: db.execute("insert into condition_instance values(?,?,?,?,?,null)",(key,who,ident,held["condition"],"spell"))
    return {**out,"second":{"target":who,"applied":True,"effect_id":key}}


def cast(db,a,rolls,ritual=False):
    from . import techniques as tq
    if "feature" in a:
        from .features import cast_on
        return cast_on(db,a,rolls)
    if "scene" in a:   # section 7: a working the DM frames
        from .workings import cast as working
        return working(db,a,rolls,ritual)
    if "also" in a: return cast_second(db,a,rolls)
    if "targets" in a: return cast_group(db,a,rolls)
    if "exposed" in a: return cast_area(db,a,rolls)
    if "effect_id" in a:   # A3: Dispel / Greater Dispel against one observed ongoing effect
        from .antimagic import dispel
        return dispel(db,a,rolls)
    fields(a,("op","actor","target","spell","distance_m","requirements","vitality","public"),
           ("harm","dismiss","modification","proposal","overcast","binary","sacrificial_outcome","reservoirs","condition_id","backlash","target_reaction","reaction_item","injury_id","alternative","displacement_feasible","sight_dependent","amount","displacement_m","reconstructible","counter","willing","overcast_control")+tq.SPELL_DEFENSE)
    ident=a["actor"]; target=a["target"]
    caster=c.load(db,ident)
    other=caster if ident==target else c.load(db,target)
    living(caster,True);living(other)
    ref=a["spell"]
    entry=c.record(db,ref,{"spell"})
    plan=spell_plan(db,a,caster,ref,entry,ritual)
    if plan["effect"]["op"]=="scene":
        from .workings import ask
        raise ValueError("the DM frames the scene of this spell: "+ask(ref["id"],plan["level"]))
    require(not plan.get("reaction"),"reaction spell is cast only against its triggering event")
    require(not plan.get("group"),"declare every recipient of a group restoration")
    require(not plan.get("area"),"declare the area's exposed creatures")
    require(not plan.get("antimagic"),"anti-magic targets an observed effect or a live cast")
    scope=plan.get("targets","self_or_willing")
    require(scope!="feature","this spell targets a closed container feature")
    require(target==ident or scope in ("self_or_willing","willing_living","willing_animal"),"this spell targets only its caster at this mastery")
    require(("willing" in a)==(scope=="willing_animal"),"declare the animal's willingness" if scope=="willing_animal" else "no willingness declaration applies")
    if scope=="willing_animal":   # A6: reviewed pinned eligibility, then the separate authored willingness, before payment
        from .creatures import animal_eligible
        require(target!=ident,"this spell targets an animal")
        animal_eligible(db,other,False)
        require(a["willing"] is True,"the animal must be willing")
    if scope=="willing_living":
        from .creatures import biological
        biological(db,other,"this spell")   # R-M8-08 (c): a living body, before payment or dice
    e=plan["effect"]
    condition=None
    if e["op"]=="release":
        condition=db.execute("select * from condition_instance where id=? and target=? and kind=?",(label(a["condition_id"]),target,e["channel"])).fetchone()
        require(condition,"ineligible condition target")
    boolean(a["vitality"])
    price=plan["cost"]
    reservoirs=a.get("reservoirs",[])
    _,remainder=reservoir_draws(db,caster,reservoirs,price)
    life_cost=2*max(0,remainder-(caster["resources"]["mp"] or 0))
    require(life_cost<=caster["resources"]["hp"] and (not life_cost or a["vitality"]),"insufficient authorized payment")
    if life_cost==caster["resources"]["hp"]:
        require(a.get("sacrificial_outcome","stable")=="stable","sacrifice alone is nonlethal")
    if entry["concentration"]:
        active=maintained(db,ident)
        capacity=1+c.perk_bonuses(db,caster["perks"]).get("extra_concentration",0)
        if len(active)>=min(3,capacity):
            require(a.get("dismiss") in active,"choose concentration to dismiss")
    if e["op"] in ("heal","mend"):
        from .creatures import biological
        biological(db,other,"ordinary healing")   # R-M8-08 (c), before any payment or dice
    if "reconstructible" in a or (e["op"]=="heal" and "injury_id" in a):
        # Round two A9: one identified structural or catastrophic injury, only on typed DM feasibility (tissue
        # reconstructible), before payment or dice. Absent anatomy is never regrown here.
        require(e["op"]=="heal" and e["channel"]=="reconstruct" and a.get("reconstructible") is True
                and any(i["id"]==a.get("injury_id") and i["type"] in ("structural","catastrophic") for i in other.get("injuries",[])),
                "ineligible injury for this restoration")
    if e["op"]=="damage": harm_for(db,other,a["harm"])   # R-M8-08 (c), before payment or dice
    item_reaction = None
    if "reaction_item" in a:
        from .bindings import item_reaction as prepare_item_reaction
        require("target_reaction" not in a and target != ident, "declare only one target reaction")
        triggers = ({"physical_attack"} if e["op"] == "damage" and plan["resolve"] == "physical" else set()) \
            | ({"sight_attack"} if a.get("sight_dependent") is True and plan["resolve"] != "automatic" else set())   # A-I4
        item_reaction = prepare_item_reaction(db, target, other, a["reaction_item"], triggers)
    require(not set(tq.SPELL_DEFENSE)&a.keys() or (target!=ident and not {"reaction_item","target_reaction"}&a.keys()),"declare only one target reaction")
    countering=None
    if "counter" in a:   # A3 / R-M8-06 (a): a declared counterspell, both sides validated before any RNG
        from .antimagic import prepare_counter
        countering=prepare_counter(db,a["counter"],ident,entry,plan)
    if entry["tier"]>0: consume_turn(db,ident)   # A4: an immediate cosmetic minor technique uses no action
    if e["op"]=="transfer":
        from .spells import spi_term
        limit=max(1,e["flat"]+spi_term(e,plan["stat"]["SPI"]))
        amount=integer(a.get("amount"),1,limit)
        require(target!=ident and other["resources"]["mp"] is not None,"recipient must be another compatible mage")
        require(other["resources"]["mp"]+amount<=c.mana_ceiling(db,other),"transfer exceeds the recipient's capacity")
    rider=plan.get("rider")
    if (rider and rider["kind"]!="slow") or e["op"]=="displace":
        require(isinstance(a.get("displacement_feasible"),bool),"declare displacement feasibility before rolling")
    if e["op"]=="displace":
        from .spells import spi_term
        reach=max(1,e["flat"]+spi_term(e,plan["stat"]["SPI"]))
        meters=reach if e["channel"]=="exact" else integer(a.get("displacement_m"),1,reach)
        require(target!=ident,"displacement targets another creature")
    succeeds=True
    backlash = boolean(a.get("backlash", False))
    if backlash:
        require(plan.get("control_dc") and c.derived(db,caster)["arcane_status"] in ("unstable","overloaded","critical"),
                "backlash requires unstable control")
    if plan.get("control_dc"):
        require(a.get("binary") in ("threshold","degree"),"declare control outcome policy")
        # A spell_modification focus aids the modification check only, not Overcast-only control.
        aid=eq.focus_bonus(db,caster,"spell_modification",entry["currents"]) if plan.get("modified") else 0
        test=rolls.check("Spell modification or Overcast control","INT",plan["stat"]["INT"],plan["prof"],2*plan["affinity"]+aid,plan["control_dc"],dis=c.derived(db,caster)["arcane_status"] in ("unstable", "overloaded", "critical"),who=caster)
        succeeds=binary(test,a["binary"])
    if succeeds and "dismiss" in a:
        require(a["dismiss"] in maintained(db,ident),"cannot dismiss another caster's effect")
        stop_effect(db,a["dismiss"])
    payment=pay(db,ident,caster,price if succeeds or plan.get("failure_mp")=="quoted" else 0,a["vitality"],reservoirs)
    if countering:
        from .antimagic import resolve_counter
        countered=resolve_counter(db,countering,plan,rolls)
        if countered["succeeded"]:   # the interrupted spell has no effect and no hit or target rolls
            caster["rest_until"]=None
            save(db,ident,caster)
            return {"applied":False,"payment":payment,"countered":countered}


    guard=None
    if "target_reaction" in a:
        require(e["op"]=="damage" and target!=ident and succeeds,"no incoming spell damage to react to")
        from .catalogue_map import MATERIAL_PROJECTILES
        triggers={"supernatural_damage","damage"}|({"physical_attack"} if plan["resolve"]=="physical" else set())\
            |({"material_projectile"} if ref["id"] in MATERIAL_PROJECTILES and plan["resolve"]!="automatic" else set())\
            |({"sight_attack"} if a.get("sight_dependent") is True and plan["resolve"]!="automatic" else set())
        guard=reaction_spell(db,a["target_reaction"],target,other,triggers,{e["channel"]},rolls,ident)
    elif item_reaction and succeeds:
        guard = spend_item_reaction(db, target, other, item_reaction)
    crit=False
    defended=tq.spell_defense(db,target,other,a,plan["resolve"]) if succeeds else None
    if succeeds and plan["resolve"]!="automatic":
        view=c.derived(db,other)
        physical=plan["resolve"]=="physical"
        channel="defense" if physical else "resistance"
        dc=view["physical_defense" if physical else "magical_resistance"]+protection(db,target,channel)+(guard or {}).get("defense",0)+(defended or {}).get("resistance",0)
        if not physical and e["channel"]=="dread":
            from .creatures import fear_guard
            dc+=fear_guard(other)
        pain,dreaded=afflictions(db,ident)
        dis=dreaded or bool((guard or {}).get("disadvantage")) or bool((defended or {}).get("disadvantage")) or impaired(db,ident,a.get("sight_dependent") is True)
        if boolean(a.get("sight_dependent",False)) and not dis: dis=sight_guard(db,target,other)
        roll=rolls.check("Spell attack","INT",plan["stat"]["INT"],plan["prof"],plan["accuracy"]+2*plan["affinity"]+(0 if plan.get("stored") else eq.focus_bonus(db,caster,"spell_attack",entry["currents"]))-pain,dc,"attack",dis=dis,who=caster)
        told=tq.spell_defended(db,target,other,defended,roll) if defended else None
        succeeds=roll["hit"];crit=roll["double_base_dice"]
    result={"applied":succeeds,"payment":payment}
    if defended: result["defense"]=told
    if target!=ident and plan["resolve"]!="automatic": reveal(db,ident)
    if guard: result["reaction"]=guard
    if backlash and not test["met_dc"]:
        from .overload import harm
        result["backlash"] = harm(db, ident, caster, rolls.dice("Failed control", 1, 4), rolls)
    if succeeds and other.get("life")!="dead":
        from .spells import spi_term
        spi=spi_term(e,plan["stat"]["SPI"])
        if e["op"]=="recovery": raw=spi   # A8: the dice resolve once, when the next qualifying rest block completes
        else: raw=scaled(max(0,rolls.dice("Spell magnitude",e["count"]*(1+crit),e["sides"],e["flat"]+spi)) if e["count"] else max(0,e["flat"]+spi),plan)
        if e["op"]=="damage":
            terms=dict(a["harm"],penetration=a["harm"]["penetration"]+plan["penetration"])  # Spell penetration adds once.
            pools=[guard["pool"]] if guard and "pool" in guard else []
            result["damage"]=damage(db,target,other,raw,e["channel"],terms,rolls,pools=pools,supernatural=True)
            if pools: guard["absorbed"]=pools[0].get("absorbed",0)
            if rider and other.get("life","alive")=="alive":
                if rider["kind"]=="slow":
                    # Until the caster's next turn: cleared at that turn's start, with a two-round backstop.
                    key=uuid.uuid4().hex
                    db.execute("insert into scheduled(id,due,prompt,decision,visible) values(?,?,?,0,0)",(key,k.state(db)["seconds"]+12,"Private effect expires"))
                    db.execute("insert into effect values(?,?,?,?,?,?,?,?,?)",(key,ident,target,ref["id"],ref["version"],"slow",rider["meters"],0,key))
                    result["slowed_m"]=rider["meters"]
                else:
                    result["displaced_m"]=rider["meters"] if a["displacement_feasible"] else 0
                    result["displacement"]=rider["kind"]
        elif e["op"]=="release": adj.remove_condition(db,condition);result["released"]=True
        elif e["op"]=="displace":
            # Away from the caster; no scene geometry, so the feasible distance is recorded, never inferred.
            result["displaced_m"]=meters if a["displacement_feasible"] else 0
            result["displacement"]="push"
        elif e["op"]=="transfer":
            # Personal MP only, beyond the casting cost: never vitality, never reservoir charge.
            require(c.spendable_mp(caster)>=amount,"insufficient personal mana to transfer")
            caster["resources"]["mp"]-=amount;other["resources"]["mp"]+=amount
            result["transferred_mp"]=amount
        elif e["op"] in ("heal","mend"):
            old=other["resources"]["hp"]
            if e["op"]=="mend":
                if "injury_id" in a:
                    # Greater restoration repairs one identified structural injury; catastrophic injury stays (D02).
                    require(e["channel"]=="structural" and any(i["id"]==a["injury_id"] and i["type"]=="structural" for i in other.get("injuries",[])),"ineligible injury for this restoration")
                    other["injuries"]=[i for i in other["injuries"] if i["id"]!=a["injury_id"]]
                    result["repaired"]=a["injury_id"]
                other["injuries"]=[i for i in other.get("injuries",[]) if i["type"] not in ("acute","hemorrhage")]
                other["wounds"]=[i["type"] for i in other["injuries"]]
                if other.get("life")=="dying": set_life(db,target,other,"stable")
            elif "injury_id" in a:   # A9 (validated before payment): the attested reconstructible injury
                other["injuries"]=[i for i in other["injuries"] if i["id"]!=a["injury_id"]]
                other["wounds"]=[i["type"] for i in other["injuries"]]
                result["repaired"]=a["injury_id"]
            cap=max(0,c.derived(db,other)["maxima"]["hp"]-other.get("vitality",0))
            other["resources"]["hp"]=0 if target==ident and payment["hp"] and old==0 else min(cap,old+raw)
            if other["resources"]["hp"]>0:
                cancel_deadline(db,target);other["life"]="alive"
            result["healed"]=other["resources"]["hp"]-old
            if plan.get("recovery"):   # A8: the authored rest benefit that accompanies this heal
                result["recovery_effect"]=recovery_effect(db,ident,target,ref,plan["recovery"],spi_term(plan["recovery"],plan["stat"]["SPI"]))
                from .antimagic import pin_basis
                pin_basis(db,result["recovery_effect"],entry,plan)
        elif e["seconds"] and (not entry["concentration"] or caster["resources"]["hp"]>0):
            restraint=plan.get("restraint")
            if restraint:
                require(target!=ident,"a caster cannot restrain themselves")
                require(not db.execute("select 1 from condition_instance where target=? and source=? and kind=?",(target,ident,restraint["condition"])).fetchone(),"condition already applied by source")
                hp=restraint.get("hp")
                raw=max(hp["min"],hp["base"]+(plan["stat"]["SPI"] if hp["spi"] else 0)) if hp else 0
            if e["op"]=="sense":   # Stream A S7: the authored range; perception itself stays adjudicated
                from .spells import sense_range
                raw=sense_range(plan["sense"],plan["stat"]["SPI"])
                result["sense"]={"kind":plan["sense"]["kind"],"range_m":raw,**({"detail":plan["sense"]["detail"]} if "detail" in plan["sense"] else {})}
            if e["op"] in ("absorb","check","relief","sense","recovery","linked"):  # identical pools, blessings, relief, senses and rest benefits never stack: a recast replaces
                for old in db.execute("select id from effect where target=? and spell=? and substr(channel,1,?)=?",(target,ref["id"],len(e["op"])+1,e["op"]+":")).fetchall():
                    stop_effect(db,old[0])
            key=uuid.uuid4().hex
            rounds=e.get("rounds")
            in_battle=bool(db.execute("select 1 from battle").fetchone())
            # Round-limited: ends at the start of the caster's Nth next turn (end_turn), one round's backstop.
            due=k.state(db)["seconds"]+(6*(rounds+1) if rounds and in_battle else e["seconds"])
            channel=(e["op"] if e["op"] in ("defense","resistance") else e["op"]+":"+e["channel"])+(":round" if rounds else "")
            if e["op"]=="recovery": channel=f"recovery:{e['count']}d{e['sides']}"
            db.execute("insert into scheduled(id,due,prompt,decision,visible) values(?,?,?,0,0)",(key,due,"Private effect expires"))
            db.execute("insert into effect values(?,?,?,?,?,?,?,?,?)",(key,ident,target,ref["id"],ref["version"],channel,raw,int(entry["concentration"]),key))
            from .antimagic import pin_basis
            pin_basis(db,key,entry,plan)   # A3: the originating magic's opposition terms
            result["effect_id"]=key
            if plan.get("retaliation"):   # A5: the authored contact retaliation of the same effect, the same expiry
                r=plan["retaliation"]
                db.execute("insert into scheduled(id,due,prompt,decision,visible) values(?,?,?,0,0)",(key+":retaliation",due,"Private effect expires"))
                db.execute("insert into effect values(?,?,?,?,?,?,?,?,?)",(key+":retaliation",ident,target,ref["id"],ref["version"],f"retaliation:{r['channel']}:{r['count']}d{r['sides']}",0,0,key+":retaliation"))
            if plan.get("burden"):   # the authored movement cost of the same effect: one row, the same expiry
                db.execute("insert into scheduled(id,due,prompt,decision,visible) values(?,?,?,0,0)",(key+":burden",due,"Private effect expires"))
                db.execute("insert into effect values(?,?,?,?,?,?,?,?,?)",(key+":burden",ident,target,ref["id"],ref["version"],"burden",plan["burden"]["meters"],0,key+":burden"))
                result["burden_m"]=plan["burden"]["meters"]
            if restraint:
                db.execute("insert into condition_instance values(?,?,?,?,?,null)",(key,target,ident,restraint["condition"],"spell"))
                if hp:   # M8.3: the restraint's authored HP is a persistent feature (R-M8-03/05); unauthored DR is 0
                    from .features import create_hold
                    create_hold(db,key,"spell",ref,ident,target,raw,0,restraint["condition"])
                if restraint["condition"] in ("restrained","hampered"): hold_journey(db,target)
                result["restraint"]={"condition":restraint["condition"],**({"hp":raw} if hp else {})}
    caster["rest_until"]=None
    save(db,ident,caster)
    if target!=ident: save(db,target,other)
    return result


def recovery_effect(db,caster,target,ref,r,power):
    """A8: a pending rest benefit (one per spell: a recast replaces), resolved by the rest consumer."""
    for old in db.execute("select id from effect where target=? and spell=? and substr(channel,1,9)='recovery:'",(target,ref["id"])).fetchall():
        stop_effect(db,old[0])
    key=uuid.uuid4().hex
    db.execute("insert into scheduled(id,due,prompt,decision,visible) values(?,?,?,0,0)",(key,k.state(db)["seconds"]+r["seconds"],"Private effect expires"))
    db.execute("insert into effect values(?,?,?,?,?,?,?,?,?)",(key,caster,target,ref["id"],ref["version"],f"recovery:{r['count']}d{r['sides']}",power,0,key))
    return key


class _Probe(Exception):
    """Raised by the commencement probe at the first die: every legality check precedes the RNG."""


class _ProbeRolls(Rolls):
    def dice(self,*a): raise _Probe()
    def check(self,*a,**k): raise _Probe()


def interrupt_ritual(db,ident,actor,why):
    """A1: an interrupted ritual releases its reservation, produces no spell and refunds no elapsed time."""
    r=actor.pop("ritual")
    return {"interrupted":why,"spell":r["spell"],"released_mp":r["cost"],"elapsed":r["at"]-r["started"]}


def ritual(db,a,rolls):
    """Round two A1: one native timed, interruptible ritual per caster. Commencement validates the whole cast
    (requirements, mastery, range, legal target, payability) exactly as completion will and reserves the quote;
    the caster's continuous activity then advances to the exact authored due time; completion revalidates and
    casts once. Time spent otherwise (another activity, battle) interrupts it."""
    ident=a["actor"];step=a.get("step")
    actor=c.load(db,ident)
    now=k.state(db)["seconds"]
    if step=="begin":
        fields(a,("op","actor","step","cast","public"),("attested","seconds"))
        require("ritual" not in actor,"a ritual is already in progress")
        spec=a["cast"]
        require(isinstance(spec,dict) and not {"op","actor","public","targets","exposed","feature"}&set(spec),"declare one ritual cast")
        action=dict(spec,op="cast",actor=ident,public=False)   # the ritual op carries visibility
        entry=c.record(db,action["spell"],{"spell"})
        plan=spell_plan(db,action,actor,action["spell"],entry,True)
        attested=a.get("attested",[])
        require(isinstance(attested,list) and sorted(attested)==sorted(plan["ritual"]["attested"]),"attest the ritual's site and material prerequisites")
        require(not db.execute("select active from encounter_guard").fetchone()[0],"activity unavailable in combat")
        db.execute("savepoint ritual_probe")
        try:
            cast(db,action,_ProbeRolls(None),True)
        except _Probe:
            pass
        finally:
            db.execute("rollback to ritual_probe");db.execute("release ritual_probe")
        # Ritual Architect: the caster's own preparation and execution work, at this percentage.
        due_in=-(-plan["ritual"]["seconds"]*100//max([100]+c.perk_effects(db,actor).get("ritual_work_pct",[])))
        actor["ritual"]=dict(spell=action["spell"],cast=spec,attested=attested,cost=plan["cost"],started=now,at=now,due=now+due_in)
        actor["rest_until"]=None
        result={"ritual":"begun","due_in":due_in,"reserved_mp":plan["cost"]}
        seconds=a.get("seconds",0)
    elif step in ("continue","cancel"):
        fields(a,("op","actor","step","public"),("seconds",) if step=="continue" else ("reason",))
        require("ritual" in actor,"no ritual in progress")
        if step=="cancel":
            if "reason" in a: label(a["reason"])
            result=interrupt_ritual(db,ident,actor,"cancelled")
            save(db,ident,actor)
            return result
        if actor["ritual"]["at"]!=now:   # time passed outside this ritual's activity
            result=interrupt_ritual(db,ident,actor,"activity broken")
            save(db,ident,actor)
            return result
        result={"ritual":"continued"}
        seconds=integer(a["seconds"],1)
    else:
        raise ValueError("unknown ritual step")
    r=actor["ritual"]
    out={"decision_required":False}
    step_s=min(integer(seconds),r["due"]-r["at"])
    if step_s>0:
        out,elapsed=timed_activity(db,ident,actor,step_s,True)
        r=actor["ritual"]   # the refreshed document's ritual
        r["at"]+=elapsed
    result.update(remaining=r["due"]-r["at"])
    if r["at"]<r["due"] or out.get("stop"):   # QA-P2-13: any interruption defers payment and the cast
        save(db,ident,actor)
        return result
    # Completion: revalidate and cast once. An invalid completion produces no spell and spends nothing.
    action=dict(r["cast"],op="cast",actor=ident,public=False)
    actor.pop("ritual");save(db,ident,actor)
    mark=len(rolls.records)
    db.execute("savepoint ritual_completion")
    try:
        entry=c.record(db,action["spell"],{"spell"})
        require(spell_plan(db,action,c.load(db,ident),action["spell"],entry,True)["cost"]==r["cost"],"the ritual's quote changed")
        result.update(ritual="completed",cast=cast(db,action,rolls,True))
        db.execute("release ritual_completion")
    except ValueError as err:
        db.execute("rollback to ritual_completion");db.execute("release ritual_completion")
        del rolls.records[mark:]
        result.update(ritual="failed",reason=str(err),released_mp=r["cost"])
    return result


def dispatch(db,a,aid,slot,rng):
    a=dict(a);visibility=a.pop("roll_visibility",{})
    op=a["op"]; rolls=Rolls(rng)
    public=boolean(a.get("public",False))
    if op=="cast":
        result=cast(db,a,rolls)
    elif op=="ritual":
        result=ritual(db,a,rolls)
    elif op=="creature_ability":
        from .creatures import ability
        result=ability(db,a,rolls)
    elif op=="start_battle":
        fields(a,("op","actors","public"),("tie_order","ambush"))
        ids=a["actors"]
        require(isinstance(ids,list) and len(ids)>=2 and len(set(ids))==len(ids),"invalid combatants")
        require(not db.execute("select 1 from battle").fetchone(),"encounter already active")
        order=a.get("tie_order",ids)
        require(len(order)==len(ids) and set(order)==set(ids),"declare initiative tie ordering")
        ambush=a.get("ambush",[])
        continuing=bool(db.execute("select active from encounter_guard").fetchone()[0])
        require(set(ambush)<=set(ids),"unknown ambush participant")
        from . import limited
        if not continuing: limited.begin_encounter(db)   # M8.2: restarting combat in a continuing encounter keeps it
        limited.begin_battle(db)
        totals={};interrupted={}
        for ident in ids:
            actor=c.load(db,ident);living(actor,True)
            face=rolls.dice("Initiative",1,20)
            if ident in ambush: face=max(face,rolls.dice("Initiative advantage",1,20))
            require("assigned_work" not in actor,"pause production before battle")
            actor.pop("draw_round",None)
            # C3: once-per-encounter abilities refresh with a new encounter, never by restarting combat inside a
            # continuing one (R-M8-09(b) anti-reset); the encounter's termination also clears them.
            if "creature" in actor and not continuing: actor["creature"]["spent"]=[]
            totals[ident]=face+c.derived(db,actor)["effective"]["AGI"]
            actor["rest_until"]=None
            if "ritual" in actor: interrupted[ident]=interrupt_ritual(db,ident,actor,"battle")   # A1
            save(db,ident,actor)
        ids=sorted(order,key=lambda ident:-totals[ident])
        from .creatures import movement as base_move
        db.executemany("insert into combatant(actor,position,initiative,movement_limit) values(?,?,?,?)",
                       ((p,i,totals[p],base_move(db,c.load(db,p))) for i,p in enumerate(ids)))
        db.execute("insert into battle(singleton,turn,round) values(1,0,1)")
        db.execute("update encounter_guard set active=1")
        result={"order":ids,"round":1,**({"interrupted_rituals":interrupted} if interrupted else {})}
    elif op in ("end_turn","end_battle","move"):
        if op=="move": fields(a,("op","actor","public","meters"),("mode","medium","ground","passage","carrying","roots","footing","iron_advance"))
        else: fields(a,("op","actor","public","resolution","reason") if op=="end_battle" else ("op","actor","public"),("encounter_continues",) if op=="end_battle" else ())
        b=db.execute("select turn,round,remaining from battle").fetchone()
        require(b,"no active battle")
        row=db.execute("select actor,moved,movement_limit from combatant where position=?",(b[0],)).fetchone()
        require(a["actor"]==row[0],"not active combatant")
        if op=="end_battle":
            require(a["resolution"] in ("withdrawal","surrender","victory","truce") and label(a["reason"]),"adjudicated encounter resolution required")
            for (key,) in db.execute("select id from effect where channel='dr:shell'").fetchall(): stop_effect(db,key)
            for (who,) in db.execute("select actor from combatant").fetchall():
                body=c.load(db,who)
                if (body.get("creature") or {}).pop("round_used",None) is not None: save(db,who,body)
            from .creatures import end_encounter, end_turn_marks
            end_turn_marks(db)
            db.execute("delete from combatant");db.execute("delete from battle")
            from . import limited
            limited.end_battle(db)
            from .creatures import battle_end_venom
            venom=battle_end_venom(db,rolls)
            # R-M8-09(b): ending the battle ends the encounter unless the DM declares it continues (the scene goes
            # on, its guard stays and its riders survive); the encounter op then ends it.
            continues=boolean(a.get("encounter_continues",False))
            if not continues:
                end_encounter(db);limited.end_encounter(db);db.execute("update encounter_guard set active=0")
            result={"ended":True,**({"venom":venom} if venom else {}),**({"encounter_continues":True} if continues else {})}
        elif op=="move":
            mover=c.load(db,row[0]);living(mover,True)
            require(not db.execute("select 1 from condition_instance where target=? and kind='restrained'",(row[0],)).fetchone(),"movement restricted")
            from .creatures import declare_mode, round_share, movement as base_speed
            hampered=db.execute("select 1 from condition_instance where target=? and kind='hampered'",(row[0],)).fetchone()
            budget=lambda cap:max(0,eq.movement(db,mover,cap)//(2 if hampered else 1)-protection(db,row[0],"slow")-protection(db,row[0],"slow:through")-protection(db,row[0],"burden")+protection(db,row[0],"stride:ordinary"))
            before=budget(row[2])
            flying="creature" not in mover and a.get("mode")=="flight"
            if flying:   # sky current: flight at the ordinary 10 m, so no separate share and no walking bonus
                require(protection(db,row[0],"state:flight") and "medium" not in a and "ground" not in a,"characters move on the ground without controlled flight")
                moved,limit,change=row[1],row[2],None
            else: moved,limit,change=declare_mode(db,mover,a,row[1],row[2])
            used=round_share(mover)
            if change:   # R-M8-09(g): bank the exact share spent in the old mode; the new mode starts its own count
                from fractions import Fraction
                used+=Fraction(moved,before) if before else 0
                if used: mover["creature"]["round_used"]=[used.numerator,used.denominator]
                moved=0
            from math import floor
            allowance=max(0,floor((1-used)*budget(limit))-moved)
            if flying: allowance=min(allowance,max(0,protection(db,row[0],"state:flight")*limit//base_speed(db,mover)-moved))
            meters=integer(a["meters"],0,allowance)
            tangled=0
            if "ground" in a:   # root tangle: metres over the affected ground cost double
                from .features import tangled_metres
                tangled=tangled_metres(db,row[0],a["ground"],meters)
                integer(meters+tangled,0,allowance)
            from .creatures import move_scene
            passed,beyond=move_scene(db,row[0],mover,a,meters)   # passage, a carried hold, the thorn maw's roots
            tangled+=passed
            if "footing" in a:   # difficult ground the DM prices in extra metres; Iron Advance ignores debris and mud
                fields(a["footing"],("kind","extra_m"));extra=integer(a["footing"]["extra_m"],1,meters)
                require(a["footing"]["kind"] in ("loose_debris","mud","other"),"unknown footing")
                tangled+=0 if a.get("iron_advance") and a["footing"]["kind"]!="other" else extra
            if "iron_advance" in a:
                from . import limited
                from .techniques import aid,pay_sp
                require(a["iron_advance"] is True,"Iron Advance is declared as true or omitted")
                use=limited.require_available(db,row[0],mover,"iron_advance_sp","Iron Advance")
                pay_sp(mover,use[1]);save(db,row[0],mover);beyond={**beyond,**limited.spend(db,row[0],use)}
                aid(db,row[0],row[0],use[0],"aid:footing",2)
            integer(meters+tangled,0,allowance)
            db.execute("update combatant set moved=?,movement_limit=? where actor=?",(moved+meters+tangled,limit,row[0]))
            result={"moved_m":meters,**({"spent_m":meters+tangled} if tangled else {}),**({"mode":"flight"} if flying else {}),**beyond}
            if change:
                save(db,row[0],mover);result["mode"]=change
        else:
            from .techniques import end_turn as end_aids
            end_aids(db,a["actor"])
            total=db.execute("select count(*) from combatant").fetchone()[0]
            pos=(b[0]+1)%total
            result={}
            if pos==0:
                start=k.state(db)["seconds"]
                result=k.advance(db,b["remaining"],round_transition=True)
                remaining=b["remaining"]-(result["seconds"]-start)
                # BB-03: any early stop (public decision, private settlement or event-budget continuation) holds
                # the round at its exact remaining seconds; the next round opens only after every due event.
                if result.get("stop"):
                    db.execute("update battle set boundary_pending=1,remaining=?",(remaining,))
                    return result if public else {"concealed":True}
                db.execute("update battle set remaining=6,boundary_pending=0")
                db.execute("update combatant set reacted=0,acted=0,moved=0,movement_limit=10,standard_weapon=null,standard_lot=null,offhand_used=0")
                from .creatures import movement as base_move
                for (who,) in db.execute("select actor from combatant").fetchall():
                    body=c.load(db,who)
                    if (body.get("creature") or {}).pop("round_used",None) is not None: save(db,who,body)
                    db.execute("update combatant set movement_limit=? where actor=?",(base_move(db,body),who))
            for (key,) in db.execute("select id from effect where target=? and channel='slow:through'",(a["actor"],)).fetchall():
                stop_effect(db,key)   # C3 chill: through the target's next turn
            for held in db.execute("select * from condition_instance where target=? and cause='creature' and expiry is not null",(a["actor"],)).fetchall():
                adj.remove_condition(db,held)   # C3 glare: until the target's turn ends
            db.execute("update battle set turn=?,round=round+?",(pos,int(pos==0)))
            result["active"]=db.execute("select actor from combatant where position=?",(pos,)).fetchone()[0]
            from .creatures import turn_start
            for (key,) in db.execute("select id from effect where caster=? and channel like 'guard:%'",(result["active"],)).fetchall(): stop_effect(db,key)
            dealt=turn_start(db,result["active"],rolls)
            if dealt: result["venom"]=dealt
            now=k.state(db)["seconds"]
            for ident in [r[0] for r in db.execute("select e.id from effect e left join scheduled s on s.id=e.expiry where e.caster=? and (e.channel in ('slow','state:solid') or (e.channel like '%:round' and s.due<=?))",(result["active"],now+6))]:
                stop_effect(db,ident)
    elif op=="reload":
        fields(a,("op","actor","public","weapon_lot"))
        actor=c.load(db,a["actor"]);living(actor,True)
        g=eq.lot(actor,a["weapon_lot"])
        require(eq.where(g) in eq.HAND and eq.active(g),"hold the weapon to reload it")
        require("reload" in c.record(db,g["entry"],{"weapon"})["properties"] and g.get("unloaded"),"nothing to reload")
        b=db.execute("select turn from battle").fetchone()
        if b:
            # The reload uses this turn's movement opportunity (no reload perk is mapped yet).
            row=db.execute("select actor,moved,movement_limit from combatant where position=?",(b[0],)).fetchone()
            require(row[0]==a["actor"] and row[1]==0,"reloading needs this turn's unused movement")
            db.execute("update combatant set moved=movement_limit where actor=?",(row[0],))
        del g["unloaded"]
        save(db,a["actor"],actor)
        result={"reloaded":eq.identity(g)}
    elif op=="maneuver":
        result=maneuver(db,a,rolls)
        if a["name"]!="sprint": reveal(db,a["actor"])
    elif op in ("attack","trauma","decisive"):
        result=physical(db,a,rolls)
        if op!="trauma": reveal(db,a["actor"])
    else:
        result=work(db,a,rolls)
    if rolls.records:
        db.execute("insert into dice values(?,?,?,?)",(aid,slot,k.encode(a),k.encode(rolls.records)))
        if public:
            if visibility and "order" not in result:
                # A secret learning/control threshold also conceals its computed degree.
                if "degree" in result and any(v!="public" for v in visibility.values()): result.pop("degree")
            result["rolls"]=adj.projection(rolls.records,visibility)
    return result if public else {"concealed":True}


def prepare_physical_item(db, attack, defender):
    if "reaction_item" not in attack:
        return None
    from .bindings import item_reaction
    require(attack.get("reaction") in (None, "item") and "reaction_spell" not in attack
            and "defending_item" not in attack, "declare only one target reaction")
    require(attack.get("category") != "unaware", "an unaware defender cannot react")
    # A-I4: the attack's declared sight dependence joins the item-reaction trigger set (Mirror Guard, Stream B).
    return item_reaction(db, attack["target"], defender, attack["reaction_item"],
                         {"physical_attack"} | ({"sight_attack"} if attack.get("sight_dependent") is True else set()))


def relentless_terms(db,a,ident,actor,target,other):
    """Relentless Assault, validated before any RNG: a DM-adjudicated claim (kernel.relentless_claim) that the target
    is a hostile creature posing a meaningful threat, plus every natively checkable condition: a melee attack in a
    managed battle against a combatant who is alive and above 0 HP, not defenseless, and not already defeated in
    this encounter (whose defeat history must be complete). Spent only if this attack reduces the target to 0 HP."""
    from . import limited
    claim=a["relentless"]
    fields(claim,("reason",));label(claim["reason"],2000)
    require(a["op"]=="attack" and not (a.get("skill")=="Archery" or a.get("thrown") is True),"Relentless Assault needs a melee attack")
    require(db.execute("select 1 from combatant where actor=?",(target,)).fetchone(),"Relentless Assault needs a combatant target")
    require(other.get("life","alive")=="alive" and other["resources"]["hp"]>0,"no defeat of an already incapacitated creature")
    require(a.get("category","ready")!="defenseless","no reward for a helpless victim")
    require(limited.serial(db)["defeats"]==1,"this encounter's defeat history predates M8.2")
    require(not limited.defeated(db,target),"no reward for a repeat defeat in this encounter")
    return limited.require_available(db,ident,actor,"relentless_sp","Relentless Assault")


def relentless_reward(db,ident,use):
    from . import limited
    actor=c.load(db,ident)
    cap=c.derived(db,actor)["maxima"]["sp"]
    gain=max(0,min(use[1],cap-actor["resources"]["sp"]))
    actor["resources"]["sp"]+=gain
    save(db,ident,actor)
    return {**limited.spend(db,ident,use),"recovered_sp":gain}


def unflagging(db,ident,actor,cost):
    """Unflagging: once per turn, one paid physical maneuver costs 1 SP less after every other discount and the
    armor surcharge, never below 1. A maneuver already at 1 SP (or free) leaves the use unspent. Battle turns only."""
    from . import limited
    if cost<2: return cost,None
    use=limited.available(db,ident,actor,"unflagging_sp")
    return (cost-use[1],use) if use else (cost,None)


def hold_the_line(db,a):
    """Hold the Line, the defender's declared reaction before the opposed roll: against a shove (displacement or
    prone) or a grapple that declares a pull, 1 SP (0 with Immovable) and the reaction give advantage on the
    defender's roll. Validated and paid before any RNG; the use is the reaction itself (no limited-use record)."""
    require(a["hold_the_line"] is True,"Hold the Line is declared as true or omitted")
    require(isinstance(a.get("target"),str) and a["target"]!=a["actor"],"invalid opposed target")
    require(a["name"]=="shove" or "pull_m" in a,"Hold the Line answers displacement or being knocked prone")
    who=a["target"];body=c.load(db,who);living(body,True)
    require(c.perk_effect(db,body,"hold_the_line_sp"),"Hold the Line not held")
    cost=0 if c.perk_effect(db,body,"hold_the_line_free") else c.perk_effect(db,body,"hold_the_line_sp")
    require(db.execute("select 1 from combatant where actor=?",(who,)).fetchone(),"actor outside encounter")
    consume_turn(db,who,True)
    require(body["resources"]["sp"]>=cost,"insufficient reaction stamina")
    body["resources"]["sp"]-=cost
    body["rest_until"]=None
    save(db,who,body)
    return {"reaction":"hold_the_line","sp":cost}


def physical(db,a,rolls,consume=True,bash=False):
    op=a["op"]
    common=("op","actor","target","public","reason")
    if op=="attack":
        fields(a,common+("harm","weapon","skill","attribute","modifier","advantage","disadvantage"),
               ("reaction","maneuver","category","defending_item","cover","distance_m","effective_range_m","interceptable","weapon_lot","strenuous","reaction_spell","reaction_item","sight_dependent","supernatural","thrown","rider_harm","rider_resistance","profile","relentless","retaliation_harm","charge","pack_ally","exposed",
                "guardian","peerless","spellblade","driving_charge","regrip","riposte","perfect_evasion","injury_pain"))
    elif op=="trauma":
        fields(a,common+("harm","category"),("count","sides","flat","components","reaction_spell","cause"))
        require(a.get("cause","other") in ("fall","other"),"unknown trauma cause")
        require(a["category"] in ("traumatic","catastrophic environment"),"exceptional justification required")
    else:
        fields(a,common+("defenseless","feasible","unprotected","uncertainty","outcome"),("test",))
    ident=a["actor"];target=a["target"]
    require(ident!=target,"use separate attacker and defender")
    actor=c.load(db,ident); other=c.load(db,target)
    require(not ({"rider_harm","rider_resistance","profile"}&a.keys()) or (a["weapon"] is None and "creature" in actor),"rider terms belong to a natural attack")
    living(actor,True);living(other)
    label(a["reason"],2000)
    from . import limited,techniques as tq
    guarded=0
    if "guardian" in a:   # Guardian and Last Bastion, declared before every roll
        stand,guarded=tq.guard_ally(db,a,ident,target)
        spec=a["guardian"];a={key:v for key,v in a.items() if key!="guardian"}
        if stand:
            mine=("reaction","reaction_spell","reaction_item","defending_item","interceptable","perfect_evasion","riposte","exposed","category")
            a={**{key:v for key,v in a.items() if key not in mine},"target":stand,"harm":spec["harm"]}
            return {**physical(db,a,rolls,consume,bash),"protector":stand}
    if op in ("attack","trauma"):
        harm_for(db,other,a["harm"])
        if "rider_harm" in a: harm_for(db,other,a["rider_harm"])
        if "creature" in actor and a.get("weapon") is None:
            from .creatures import rider_scene, terms
            rider_scene(db,bool(((terms(db,actor) or {}).get("rider") or {}).get("numbed")))
    from .creatures import attack_scene
    scene=attack_scene(db,a,ident,actor,target,other) if op=="attack" else {}   # charge, pack, exposed parts
    relentless=relentless_terms(db,a,ident,actor,target,other) if "relentless" in a else None
    item_reaction = prepare_physical_item(db, a, other)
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
            test=rolls.check("Decisive uncertainty",t["stat"],c.derived(db,actor)["effective"][t["stat"]],rank(actor,t["skill"]),integer(t["modifier"],-100,100)+heritage.skill_bonus(actor,t["skill"]),integer(t["dc"],1),who=actor)
            if not binary(test,t["binary"]): return {"applied":False}
        from .creatures import terms as creature_terms
        living_body=not ("creature" in other and creature_terms(db,other)["remains"])
        wound(other,"catastrophic" if a["outcome"]=="dead" else "acute" if living_body else "structural")
        set_life(db,target,other,a["outcome"],cause="decisive_dying")
        out={"life":other["life"]}
    else:
        terms=a["harm"]
        harm_terms(terms)
        guard=None
        supernatural = op == "attack" and a.get("supernatural") is True
        if op=="trauma":
            if "reaction_spell" in a:  # declared before the event's RNG (D07)
                parts=a.get("components",[])
                require(isinstance(parts,list) and all(isinstance(p,dict) for p in parts),"invalid components")
                kinds={label(p.get("type")) for p in parts} or set(PHYSICAL)
                guard=reaction_spell(db,a["reaction_spell"],target,other,{"damage"}|({"fall"} if a.get("cause")=="fall" else set()),kinds,rolls,ident)
            if "components" in a:
                require(not any(key in a for key in ("count","sides","flat")),"choose one damage definition")
                raw=[]
                for comp in a["components"]:
                    fields(comp,("type","count","sides","flat","armor","traits"))
                    value=rolls.dice("Typed damage",integer(comp["count"],0,100),integer(comp["sides"],2,100),integer(comp["flat"],0))
                    raw.append({key:comp[key] for key in ("type","armor","traits")}|{"raw":value})
            else: raw=rolls.dice("Circumstantial traumatic damage",integer(a["count"],0,100),integer(a["sides"],2,100),integer(a["flat"],0))
            channel="physical"
            armor,rating=eq.primary_armor(db,other)
            if armor and not terms.get("bypass_armor"): terms={**terms,"dr":rating}
        else:
            accuracy=intrinsic=binding_penetration=0
            binding_components = []
            weapon={"damage":{"count":1,"sides":4},"properties":[],"damage_type":"bludgeoning"}
            if a["weapon"] is None and "creature" in actor:  # M8E: the authored natural attack
                from .creatures import natural_attack
                weapon=natural_attack(db,actor,a["skill"],a["attribute"],a,ident)
                if "distance_m" in a: require(integer(a["distance_m"])<=weapon["reach_m"],"beyond natural reach")
            elif a["weapon"] is None and not bash and heritage.held(actor).get("claws"):   # Beastkin
                weapon=dict(weapon,damage={"count":1,"sides":heritage.held(actor)["claws"]},damage_type="slashing")
            if a["weapon"] is not None:
                require(not db.execute("select 1 from condition_instance where target=? and kind='disarmed'",(ident,)).fetchone(),"recover weapon before use")
                equipped=eq.held(actor,a["weapon"])
                if "weapon_lot" in a:
                    equipped=eq.lot(actor,a["weapon_lot"])
                    require(equipped["entry"]==a["weapon"] and eq.active(equipped) and eq.where(equipped) in eq.HAND,"unavailable weapon lot")
                from .workings import shaped
                require(not shaped(db,ident),"an animal form wields no weapon")
                accuracy, intrinsic, binding_penetration, binding_components = eq.weapon_terms(db, equipped, other)
                from .enchanting import first_strike
                ghost=first_strike(db, actor, equipped)
                weapon=c.record(db,a["weapon"],{"weapon"})
            stat=a["attribute"];skill=a["skill"]
            require(skill in ("Unarmed","Bladed Weapons","Blunt Weapons","Polearms","Archery"),"unknown weapon proficiency")
            require(a["weapon"] is not None or skill=="Unarmed" or a.get("profile")=="volley","invalid unarmed proficiency")
            profile=weapon.get("profile",{})
            # QA-004: the proficiency and delivery come from the held weapon's authored profile, never the request.
            thrown=boolean(a.get("thrown",False))
            if a["weapon"] is not None:
                authored=WEAPON_SKILLS.get(profile.get("skill"))
                require(authored,"weapon has no authored proficiency")
                require(skill==authored,"skill does not match the held weapon")
            if thrown:
                require(a["weapon"] is not None and "thrown" in weapon["properties"] and profile.get("effective_range_m"),"weapon is not authored as thrown")
                require("distance_m" in a,"declare the throwing distance")
            ranged=skill=="Archery" or thrown
            # M8.1 perk tranche: held-perk effects apply only where this attack's own profile is the trigger.
            effects=c.perk_effects(db,actor)
            perk=lambda key:sum(effects.get(key,[]))
            melee_weapon=a["weapon"] is not None and not ranged
            if not ranged:   # Ghost Edge: only the first melee attack of the encounter, and only against a seeing target
                if a["weapon"] is not None and a.get("sight_dependent") is not False: accuracy+=ghost
                from .enchanting import mark_strike
                mark_strike(db, actor)
            # A5 Fire Shield: the attacker's own harm terms for a contact retaliation are validated before any RNG.
            retaliation=retaliation_due(db,target,not ranged and a.get("profile")!="volley" and
                                        not ({"reach","extended-reach"}&set(weapon.get("properties",()))) and weapon.get("reach_m",1)<=2)
            if retaliation:
                require("retaliation_harm" in a,"declare the attacker's harm terms for the defender's retaliation")
                harm_for(db,actor,a["retaliation_harm"])
            else:
                require("retaliation_harm" not in a,"no retaliation applies to this attack")
            heavy_melee=melee_weapon and "heavy" in weapon["properties"]
            versatile=melee_weapon and "versatile" in weapon["properties"]
            deft=a["weapon"] is not None and (ranged or "finesse" in weapon["properties"])
            if a["weapon"] is not None: tq.limb_free(db,ident,equipped)
            uses=[];tech_sp=tech_hit=tech_damage=0;charging=None
            if "peerless" in a:
                require(a["peerless"] is True and a.get("maneuver")=="called" and deft,"Peerless Precision needs a finesse or ranged Called Strike")
                uses.append(limited.require_available(db,ident,actor,"peerless_dr","Peerless Precision"))
                tech_sp+=2;tech_hit+=2
                terms=dict(terms,dr=max(0,terms["dr"]-uses[-1][1]))
            if "spellblade" in a:
                require(a["spellblade"] is True and melee_weapon,"Spellblade empowers a melee weapon attack")
                require("Arcane" in actor["affinities"] or any(d["tier"]>0 and "Arcane" in d["currents"] for d in (c.record(db,x,{"spell"}) for x in actor["spells"])),
                        "Spellblade needs Arcane affinity or a known Arcane spell")
                uses.append(limited.require_available(db,ident,actor,"spellblade_dice","Spellblade"))
                require((c.spendable_mp(actor) or 0)>=2,"insufficient personal mana")
                binding_components=[*binding_components,{"component":"force","dice":(uses[-1][1],6)}]
            if "driving_charge" in a:
                charging=a["driving_charge"]
                fields(charging,("approach_m",),("shove","others"))
                run=db.execute("select moved from combatant where actor=?",(ident,)).fetchone()
                require(consume and not ranged and a.get("maneuver","standard")=="standard" and run and 5<=integer(charging["approach_m"])<=run["moved"],
                        "Driving Charge needs 5 m of straight movement this turn and one melee attack")
                uses.append(limited.require_available(db,ident,actor,"driving_charge_damage","Driving Charge"))
                tech_sp+=2;tech_damage+=uses[-1][1]
                charging=charge_plan(db,ident,actor,target,charging)
            if "regrip" in a:
                require(versatile and a["regrip"] in eq.HAND and a["regrip"]!=eq.where(equipped),"change the grip of a versatile weapon")
                hands={"left","right"} if a["regrip"]=="both" else {a["regrip"]}
                require(not any(g is not equipped and (eq.where(g) in hands or eq.where(g)=="both") for g in actor["gear"]),"the other hand is not free")
                regrip=limited.require_available(db,ident,actor,"regrip_parry","Adaptive Blade")
            # QA-006 (master VI, amended by B-1): bows add half of AGI to damage, crossbows and slings nothing; a thrown melee weapon keeps
            # its melee attribute choice (STR, or AGI with finesse) and its applicable melee damage.
            archery=skill=="Archery"
            require(stat=="AGI" if archery else stat=="STR" or (stat=="AGI" and ("finesse" in weapon["properties"] or a["weapon"] is None)),"invalid attack attribute")
            if profile.get("effective_range_m") and ranged:
                require("distance_m" in a and a.get("effective_range_m",profile["effective_range_m"])==profile["effective_range_m"],"use authored weapon range")
            if profile.get("ammunition_id"):
                eq.ammunition(db,actor,profile)
            if a["weapon"] is not None and "reload" in weapon["properties"]:
                # VIII.2 reload: a shot in battle leaves the weapon unloaded until a reload spends a movement
                # opportunity. Outside a battle there is no turn economy, so reloading is incidental.
                if db.execute("select 1 from battle").fetchone():
                    require(not equipped.get("unloaded"),"reload before firing")
                    equipped["unloaded"]=True
                else:
                    equipped.pop("unloaded",None)
            armor,armor_dr=eq.primary_armor(db,other)
            if armor and weapon["damage_type"] in ("piercing","slashing","bludgeoning") and a.get("maneuver")!="called":
                # Armor Breaker: +2 penetration against the worn armor alone (never natural DR, wards or barriers).
                terms={**terms,"dr":max(0,armor_dr-perk("heavy_melee_armor_penetration")) if heavy_melee else armor_dr}
            pen=next((int(x.split("-")[1]) for x in weapon["properties"] if x in ("penetration-1","penetration-2")),0)
            if pen or binding_penetration:
                terms = dict(terms, penetration=(pen or terms["penetration"]) + binding_penetration)
            bonus=c.derived(db,actor)["effective"][stat]
            dc=c.derived(db,other)["physical_defense"]+protection(db,target,"defense")+guarded
            defense=a.get("reaction")
            parried=0;evasion=None
            require("perfect_evasion" not in a or defense=="dodge","Perfect Evasion follows a Dodge")
            require("riposte" not in a or defense=="parry","Riposte follows a Parry")
            shields=[g for g in other["gear"] if eq.where(g) in eq.HAND and eq.active(g) and k.lookup(db,g["entry"]["id"],g["entry"]["version"])["kind"]=="shield"]
            shield_bonus=0
            if shields:
                intercept=boolean(a.get("interceptable",defense=="shield_block"))
                if intercept: shield_bonus=max(c.record(db,g["entry"],{"shield"})["defense"] for g in shields)
                dc+=shield_bonus
            adv=boolean(a["advantage"]);dis=boolean(a["disadvantage"])
            category=a.get("category","ready")
            require(category in ("ready","unaware","compromised","restrained","defenseless"),"invalid readiness")
            adv=adv or category=="unaware"
            cover=a.get("cover","none")
            require(cover in ("none","partial","substantial"),"direct attack blocked by cover")
            cover_bonus={"none":0,"partial":2,"substantial":5}[cover]
            if a.get("interceptable") is True and on_guard(db,target,other,"take_cover"): cover_bonus=5   # only from the side it faces
            if ranged and a["weapon"] is not None:   # Deadeye: partial or substantial cover only, minimum 0
                cover_bonus=max(0,cover_bonus-perk("ranged_cover_reduction"))
            dc+=cover_bonus
            if not ranged and a["weapon"] is not None and "distance_m" in a:   # master VI: reach 3 m, extended reach 5 m
                properties=set(weapon.get("properties",()))
                require(integer(a["distance_m"])<=(5 if "extended-reach" in properties else 3 if "reach" in properties else 2),"beyond this weapon's reach")
            if ranged and ("effective_range_m" in a or "distance_m" in a):
                reach=integer(profile.get("effective_range_m") or a["effective_range_m"],1);distance=integer(a["distance_m"])
                if a["weapon"] is not None and a["weapon"]["id"] in BOWS and effects.get("bow_effective_range_pct"):
                    reach=reach*max(effects["bow_effective_range_pct"])//100   # Longshot: round down; maximum stays 2x
                require(distance<=2*reach,"beyond maximum range")
                dis=dis or distance>reach
            armor_mod,armor_dis=eq.impaired_check(db,actor,{"skill":skill,"strenuous":True})
            dis=dis or armor_dis
            if "heavy" in weapon["properties"] and c.derived(db,actor)["effective"]["STR"]<2: dis=True
            require((defense=="spell")==("reaction_spell" in a),"declare the reaction spell with its reaction")
            if item_reaction:
                guard = spend_item_reaction(db, target, other, item_reaction)
                dc += guard["defense"]
                dis = dis or bool(guard.get("disadvantage"))   # Mirror Guard: disadvantage on the weapon path too
            elif defense=="spell":
                require(category!="unaware","an unaware defender cannot react")
                triggers={"physical_attack","damage"}|({"material_projectile"} if ranged else set())\
                    |({"supernatural_damage"} if boolean(a.get("supernatural",False)) or binding_components else set())|({"sight_attack"} if a.get("sight_dependent") is True else set())
                types = {weapon["damage_type"]} | {effect["component"] for effect in binding_components}
                guard=reaction_spell(db,a["reaction_spell"],target,other,triggers,types,rolls,ident)
                dc+=guard.get("defense",0)
                dis=dis or bool(guard.get("disadvantage"))
            elif defense:
                require(defense in ("dodge","parry","shield_block") and (defense!="parry" or not ranged),"invalid defense reaction")
                living(other,True)
                evasion=tq.evasion_terms(db,target,other,a,2)
                if defense=="shield_block": consume_turn(db,target,True)
                else: tq.take_reaction(db,target,other)
                reaction_cost=2
                from .creatures import builtin_shield
                built=builtin_shield(db,other) if defense=="shield_block" else 0
                if built:   # C3 bronze guard: a built-in shield, +2, only toward the declared direction
                    require(a.get("interceptable") is True and "defending_item" not in a,"declare that the built-in shield faces the attack")
                    dc+=built
                elif defense=="shield_block" or "defending_item" in a:
                    item=a["defending_item"]
                    shielding=eq.held(other,item);tq.limb_free(db,target,shielding)
                    if defense=="shield_block":
                        require(shield_bonus and a.get("interceptable",True),"shield cannot intercept")
                        dc+=c.record(db,item,{"shield"})["defense"]
                    elif defense=="parry" and "defensive" in c.record(db,item,{"weapon"})["properties"]: reaction_cost=1
                if defense=="parry":
                    parried=3
                    if "defending_item" in a and "versatile" in c.record(db,a["defending_item"],{"weapon"})["properties"] and eq.where(shielding)!="both":
                        parried+=c.perk_effect(db,other,"weaponmaster")
                    reaction_cost=max(0,reaction_cost-tq.use_aid(db,target,"aid:regrip:round"))
                if "riposte" in a: riposte_ready(db,a,ident,target,other,reaction_cost)
                require(other["resources"]["sp"]>=reaction_cost,"insufficient reaction stamina")
                other["rest_until"]=None
                other["resources"]["sp"]-=reaction_cost
                if defense=="dodge": dis=True
                dc+=parried
            maneuver=a.get("maneuver","standard")
            require(maneuver in ("standard","heavy","called") or (not consume and maneuver=="offhand"),"unsupported maneuver")
            cost={"standard":0,"heavy":2,"called":3,"offhand":0}[maneuver]+weapon.get("sp",0)   # C3 volley: 3 SP
            if boolean(a.get("strenuous",maneuver=="heavy")): cost+=eq.strenuous_cost(db,actor)
            unflagged=None
            cost+=tech_sp
            if maneuver in ("heavy","called"): cost,unflagged=unflagging(db,ident,actor,cost)
            require(actor["resources"]["sp"]>=cost,"insufficient stamina")
            actor["rest_until"]=None
            actor["resources"]["sp"]-=cost
            if unflagged:
                from . import limited
                limited.spend(db,ident,unflagged)
            for use in uses: limited.spend(db,ident,use)
            if "spellblade" in a: actor["resources"]["mp"]-=2
            pain,dreaded=afflictions(db,ident)
            if "injury_pain" in a: pain+=tq.injury_pain(db,actor,a["injury_pain"])
            dis=dis or dreaded or impaired(db,ident,a.get("sight_dependent") is True)
            if boolean(a.get("sight_dependent",False)) and not (guard or {}).get("disadvantage"): dis=sight_guard(db,target,other) or dis
            stationary=0
            if ranged and a["weapon"] is not None and "distance_m" in a and integer(a["distance_m"])>2:
                moved=db.execute("select moved from combatant where actor=?",(ident,)).fetchone()
                if moved is not None and moved[0]==0: stationary=perk("stationary_ranged_accuracy")   # Marksman's Eye
            mod=integer(a["modifier"],-100,100)+accuracy+armor_mod-pain+stationary+scene.get("accuracy",0)+tech_hit+tq.attack_aid(db,ident,target,a["weapon"] is not None,not ranged)
            if versatile and eq.where(equipped)=="both": mod+=perk("weaponmaster")
            called=5
            if a["weapon"] is not None and (ranged or "finesse" in weapon["properties"]):
                called-=perk("called_strike_dc_reduction")   # Precision Strike: finesse melee or ranged weapon
            dice=weapon["damage"]; channel=weapon["damage_type"]
            if a["weapon"] is not None:
                from .workings import edge
                intrinsic+=edge(db,ident,equipped,channel)
            hit=rolls.check("Standard attack",stat,bonus,weapon["rank"] if a["weapon"] is None and "rank" in weapon else max(rank(actor,skill),rank(actor,"Blunt Weapons")) if bash else rank(actor,skill),mod-2*(maneuver=="heavy"),dc+called*(maneuver=="called"),"attack",adv,dis,who=actor)
            if evasion and hit["hit"]: tq.evade(db,target,other,evasion,hit)
            if a["weapon"] is not None and "versatile" in weapon["properties"] and eq.where(equipped)=="both":
                step={4:6,6:8,8:10,10:12}
                require(dice["sides"] in step,"versatile die needs authored step")
                dice={**dice,"sides":step[dice["sides"]]}
            if consume and maneuver=="standard":
                db.execute("update combatant set standard_weapon=?,standard_lot=? where actor=?",(k.encode(a["weapon"]),eq.identity(equipped) if a["weapon"] else None,ident))
            save(db,ident,actor)
            if not hit["hit"]:
                save(db,target,other)
                out={"hit":False,**({"reaction":guard} if guard else {})}
                if "riposte" in a and hit["total"]>=hit["dc"]-parried: out["riposte"]=riposte(db,a,ident,target,rolls)
                return out
            damage_bonus=(int(bonus/2) if a["weapon"] and a["weapon"]["id"] in DRAWN_BOWS else 0) if archery else bonus   # B-1: half, toward zero
            if not consume and a["op"]=="attack" and a.get("maneuver")=="offhand":
                damage_bonus=min(0,damage_bonus)
            # Brutal Critical: one extra base die after natural-20 doubling (STR melee weapon). Heavy Hitter: +2 once.
            brutal=perk("brutal_critical_dice")+heritage.held(actor).get("savage_dice",0) if hit["double_base_dice"] and stat=="STR" and melee_weapon else 0
            raw=rolls.dice("Base damage",(dice["count"]+(maneuver=="heavy"))*(1+hit["double_base_dice"])+brutal,dice["sides"],
                           damage_bonus+intrinsic+scene.get("damage",0)+tech_damage+(perk("heavy_melee_damage") if heavy_melee else 0))
            opportunist=None
            if a["weapon"] is not None and (ranged or "finesse" in weapon["properties"]) and adv and not dis:
                # Opportunist: once per round, 1d6 precision damage on a hit with a finesse or ranged weapon made
                # with advantage on the roll; added before DR as its own roll, never doubled by the critical.
                from . import limited
                opportunist=limited.available(db,ident,actor,"opportunist_d6")
                if opportunist:
                    limited.spend(db,ident,opportunist)
                    raw=max(0,raw)+rolls.dice("Opportunist precision damage",opportunist[1],6,0)
            if binding_components:
                traits = [] if terms["susceptibility"] == "ordinary" else [terms["susceptibility"]]
                raw = [dict(type=channel, raw=max(0, raw), armor=True, traits=traits)]
                for effect in binding_components:
                    element = effect["component"]
                    if "dice" in effect:
                        count, sides = effect["dice"]
                        value = rolls.dice(f"Binding damage: {element}", count, sides, 0)
                    else:
                        value = effect["component_flat"]
                    raw.append(dict(type=element, raw=value, armor=False, traits=[]))
                supernatural = [supernatural, *([True] * len(binding_components))]
        if op=="trauma" and a.get("cause")=="fall":   # windlift: the first ordinary fall only
            from .professions import soften_fall
            raw,softened=soften_fall(db,target,raw,rolls)
            from .enchanting import fallcatch
            raw,caught=fallcatch(db,target,other,raw)
        else: softened=None;caught=False
        pools=[guard["pool"]] if guard and "pool" in guard else []
        unspent=other.get("ancestry_used")
        harm=damage(db,target,other,raw if isinstance(raw,list) else max(0,raw),channel,terms,rolls,op=="trauma" or a.get("maneuver")=="called",pools,
                  supernatural=supernatural,natural=scene.get("natural"),
                  braced=c.perk_effect(db,other,"block_dr") if op=="attack" and a.get("reaction")=="shield_block" else 0)
        out={"damage":harm,"hit":True}
        if softened is not None: out["fall_reduced"]=softened
        if caught: out["fall_halved"]=True
        if other.get("ancestry_used")!=unspent: out["relentless_endurance"]=True
        if op=="attack" and opportunist: out["opportunist"]=True
        if relentless and other["resources"]["hp"]==0:
            out["relentless"]=relentless_reward(db,ident,relentless)
        if op=="attack" and a["weapon"] is None and "creature" in actor:
            from .creatures import on_hit
            rider=on_hit(db,ident,actor,target,other,a,harm,rolls)
            if rider: out["rider"]=rider
        if scene.get("shove"):
            from .creatures import charge_shove
            out["charge"]=charge_shove(db,ident,target,other,scene["shove"],hit["total"],rolls)
        if op=="attack" and a["weapon"] is not None and "coat" in equipped:
            from .professions import coated_hit
            coat=coated_hit(db,ident,eq.identity(equipped),target,other,harm,rolls)
            if coat: out["coating"]=coat
        if guard:
            if pools: guard["absorbed"]=pools[0].get("absorbed",0)
            out["reaction"]=guard
        if op=="attack" and "spellblade" in a:
            use=limited.available(db,ident,c.load(db,ident),"conduit_concentration")
            if use:
                limited.spend(db,ident,use);tq.aid(db,ident,ident,use[0],"aid:conduit:round",use[1]);out["conduit"]=use[1]
        if op=="attack" and "regrip" in a:
            limited.spend(db,ident,regrip)
            holder=c.load(db,ident);eq.lot(holder,eq.identity(equipped))["location"]=a["regrip"];save(db,ident,holder)
            tq.aid(db,ident,ident,regrip[0],"aid:regrip:round",regrip[1]);out["grip"]=a["regrip"]
        if op=="attack" and charging:
            save(db,target,other)
            out["driving_charge"]=charge_through(db,ident,target,charging,rolls)
        if op=="attack" and retaliation:
            save(db,target,other)
            out["retaliation"]=retaliate(db,ident,retaliation,a["retaliation_harm"],rolls)
            return out
    save(db,target,other)
    return out


def follow_shove(db,ident,actor,target,spec):
    """A shove that follows a hit at no action or SP cost: every term is checked before the attack's dice."""
    fields(spec,("outcome","opposition"),("warlord",))
    living(c.load(db,target))
    order=dict(op="maneuver",name="shove",actor=ident,target=target,public=True,**{key:spec[key] for key in ("outcome","opposition")})
    from .techniques import warlord_terms
    return dict(target=target,order=order,warlord=(spec["warlord"],warlord_terms(db,ident,actor,spec["warlord"],0)) if "warlord" in spec else None,
                terms=contest_terms(db,"shove",ident,actor,order))


def shove_through(db,ident,plan,rolls):
    if c.load(db,plan["target"]).get("life","alive")=="dead": return {"applied":False}
    out=contest(db,"shove",ident,plan["order"],plan["terms"],rolls)
    if out["applied"] and plan["warlord"]:
        from .techniques import warlord
        out["warlord"]=warlord(db,ident,*plan["warlord"],plan["target"])
    return out


def charge_plan(db,ident,actor,target,spec):
    """Driving Charge's shove, and Unstoppable Force's one or two more against creatures beside the first target."""
    others=spec.get("others",[])
    require(isinstance(others,list) and len(others)<=c.perk_effect(db,actor,"charge_targets"),"too many charge targets")
    ids=[x.get("target") for x in others]
    require(len(set(ids))==len(ids) and not {ident,target}&set(ids),"name distinct further targets")
    from .techniques import together
    if ids: together(db,ident,ids)
    warlords=[x for x in ([spec["shove"]] if "shove" in spec else [])+others if "warlord" in x]
    require(len(warlords)<=1,"Warlord answers one shove a round")
    return dict(shove=follow_shove(db,ident,actor,target,spec["shove"]) if "shove" in spec else None,
                others=[follow_shove(db,ident,actor,x["target"],{key:v for key,v in x.items() if key!="target"}) for x in others],
                follow=c.perk_effect(db,actor,"charge_follow_m"))


def charge_through(db,ident,target,plan,rolls):
    out={}
    if plan["shove"]:
        out=shove_through(db,ident,plan["shove"],rolls)
        if out["applied"] and plan["shove"]["order"]["outcome"]=="displaced" and plan["follow"]: out["may_follow_m"]=plan["follow"]   # Linebreaker
    if plan["others"]: out["others"]={x["target"]:shove_through(db,ident,x,rolls) for x in plan["others"]}
    return out


RIPOSTE=("harm","weapon","skill","attribute","modifier","advantage","disadvantage")


def riposte_ready(db,a,attacker,ident,actor,spent):
    """Riposte, declared with the Parry: the whole counterattack is proved legal before the attack's die."""
    from . import limited
    spec=a["riposte"]
    fields(spec,RIPOSTE,("weapon_lot",))
    limited.require_available(db,ident,actor,"riposte_sp","Riposte")
    require(actor["resources"]["sp"]>=spent+2,"insufficient reaction stamina")
    require(spec["weapon"] is not None and spec["skill"]!="Archery","Riposte uses a wielded melee weapon")
    db.execute("savepoint riposte_probe")
    try: physical(db,riposte_attack(a,attacker,ident),_ProbeRolls(None),consume=False)
    except _Probe: pass
    finally: db.execute("rollback to riposte_probe");db.execute("release riposte_probe")


def riposte_attack(a,attacker,ident):
    return dict(a["riposte"],op="attack",actor=ident,target=attacker,public=a["public"],reason="Riposte")


def riposte(db,a,attacker,ident,rolls):
    from . import limited
    from .techniques import pay_sp
    actor=c.load(db,ident)
    use=limited.require_available(db,ident,actor,"riposte_sp","Riposte")
    pay_sp(actor,use[1]);save(db,ident,actor);limited.spend(db,ident,use)
    return physical(db,riposte_attack(a,attacker,ident),rolls,consume=False)


def sense_penalty(db,caster,target,ref,p):
    """A5 Thunderclap: the hit target's checks relying on the sense take the penalty for one round, until the caster's
    next turn (with a two-round backstop). Outside a battle there is no round identity: recorded as gated."""
    if not round_key(db): return {"sense":p["sense"],"gated":"no battle round outside a managed battle"}
    key=uuid.uuid4().hex
    db.execute("insert into scheduled(id,due,prompt,decision,visible) values(?,?,?,0,0)",(key,k.state(db)["seconds"]+12,"Private effect expires"))
    db.execute("insert into effect values(?,?,?,?,?,?,?,?,?)",(key,caster,target,ref["id"],ref["version"],f"penalty:{p['sense']}:round",p["power"],0,key))
    return {"sense":p["sense"],"power":p["power"],"effect_id":key}


def sense_penalties(db,ident):
    """The strongest active hostile penalty per sense on this actor (identical penalties never stack)."""
    out={}
    for channel,power in db.execute("select channel,power from effect where target=? and channel like 'penalty:%'",(ident,)):
        sense=channel.split(":")[1]; out[sense]=max(out.get(sense,0),power)
    return out


def round_key(db):
    """A native, monotonic identity for the managed battle's round (0 outside battle)."""
    battle=db.execute("select round from battle").fetchone()
    if not battle: return 0
    from .limited import serial
    return serial(db)["battle"]*100000+battle[0]


def retaliation_due(db,defender,contact):
    """The defender's active contact retaliation not yet used this round, for a contact (adjacent melee) attack in
    battle. Round-limited timing outside a battle stays gated (A5)."""
    if not contact or not round_key(db): return None
    row=db.execute("select * from effect where target=? and substr(channel,1,12)='retaliation:' order by id limit 1",(defender,)).fetchone()
    return row if row and row["power"]!=round_key(db) else None


def retaliate(db,ident,row,terms,rolls):
    """A5: the first qualifying adjacent melee hit each round takes the authored dice automatically: no attack roll."""
    _,channel,size=row["channel"].split(":")
    count,sides=map(int,size.split("d"))
    attacker=c.load(db,ident)
    if attacker.get("life","alive")=="dead": return None
    raw=rolls.dice("Retaliation: "+channel,count,sides,0)
    harm=damage(db,ident,attacker,raw,channel,terms,rolls,supernatural=True)
    db.execute("update effect set power=? where id=?",(round_key(db),row["id"]))
    save(db,ident,attacker)
    return {"spell":row["spell"],"damage":harm}


def work(db,a,rolls):
    ident=a["actor"];actor=c.load(db,ident);living(actor,True)
    op=a["op"]
    if op=="release_condition":
        return adj.release(db,a,rolls)
    if op=="dismiss":
        fields(a,("op","actor","effect","public"))
        row=db.execute("select caster from effect where id=?",(a["effect"],)).fetchone()
        require(row and row[0]==ident,"cannot dismiss effect")
        stop_effect(db,a["effect"])
        return {"dismissed":True}
    if op=="stabilize":
        fields(a,("op","actor","target","dc","binary","public"),("trauma_specialist","precise"))
        target=c.load(db,a["target"]);require(target.get("life")=="dying","target is not dying")
        from .creatures import biological
        biological(db,target,"medical stabilization")
        consume_turn(db,ident)
        # Fine Surgery: +1 on a procedure of precise instruments with an immediate outcome. Trauma Specialist: 1 SP for
        # advantage, once for each dying episode (the patient's survival deadline).
        fine=c.perk_effect(db,actor,"precise_binary") if boolean(a.get("precise",False)) else 0
        expert=boolean(a.get("trauma_specialist",False))
        if expert:
            from .techniques import mark,pay_sp,ref_of
            key=ref_of(db,actor,"trauma_advantage")["id"]
            episode=db.execute("select deadline from survival where actor=?",(a["target"],)).fetchone()[0]
            require(episode not in actor.get("perk_marks",{}).get(key,{}),"already used for this injury")
            pay_sp(actor,1);mark(db,actor,key,episode,k.state(db)["seconds"]+86400);save(db,ident,actor)
        check=rolls.check("Stabilization","INT",c.derived(db,actor)["effective"]["INT"],rank(actor,"Medicine"),heritage.skill_bonus(actor,"Medicine")+fine,integer(a["dc"],1),adv=expert,who=actor)
        # Steady Hands needs no change: stabilization already takes one combat action, the authored minimum.
        # Clinical Authority: a near success on this nonmagical treatment counts as an ordinary success.
        passed=binary(check,a["binary"]) or (check["degree"]=="near success" and c.perk_effect(db,actor,"treatment_near_success")>0)
        if passed:
            set_life(db,a["target"],target,"stable")
            save(db,a["target"],target)
        return {"stabilized":passed}
    if op=="charge_reservoir":
        fields(a,("op","actor","focus","amount","seconds","public"),("lot",))
        focus=a["focus"]
        key=a.get("lot",focus["id"]);g=eq.lot(actor,key)
        require(g["entry"]==focus and g["count"]==1 and eq.where(g) in eq.ON_BODY and g.get("condition",1)>0,"usable individual reservoir required")
        d=c.record(db,focus,{"focus"})
        rate=d.get("charge_seconds_per_mp")
        require(rate,"reservoir needs authored transfer rate")
        charges=actor.setdefault("charges",{})
        old=charges.get(key,0)
        amount=integer(a["amount"],1)
        require(actor["resources"]["mp"] is not None and amount<=c.spendable_mp(actor) and old+amount<=d["reservoir_mp"],"insufficient mana or capacity")
        seconds=integer(a["seconds"],1)
        # Reservoir Keeper: progress per hour at its percentage; MP stays conserved (whole MP, round the time up).
        pct=max([100]+c.perk_effects(db,actor).get("reservoir_transfer_pct",[]))
        require(seconds==-(-amount*rate*100//pct) and not db.execute("select active from encounter_guard").fetchone()[0],"invalid transfer interval")
        start=k.state(db)["seconds"]
        out=hold(db,[(ident,actor)],seconds)
        transferred=min(amount,(out["seconds"]-start)*pct//(100*rate))
        actor["resources"]["mp"]-=transferred
        charges=actor.setdefault("charges",{})
        charges[key]=charges.get(key,0)+transferred
        out["transferred"]=transferred
        actor["rest_until"]=None
    elif op=="activity":
        fields(a,("op","actor","seconds","safe","public"))
        out,_=timed_activity(db,ident,actor,a["seconds"],a["safe"])
    elif op=="award_current":
        fields(a,("op","actor","spell","source","reason","difficulty","public"))
        ref=a["spell"]
        require(ref in actor["spells"],"unknown spell")
        label(a["reason"])
        c.unique_award(db,ident,a["source"],"current_application")
        amount=c.AWARDS[a["difficulty"]]
        adj.credit_currents(db,actor,ref,amount)
        out={"current_sxp":amount}
    elif op in ("award_mastery","practice_spell"):
        timed=op=="practice_spell"
        fields(a,("op","actor","spell","source","reason","public","seconds" if timed else "difficulty"))
        require(a["spell"] in actor["spells"],"unknown spell")
        spell=a["spell"]["id"];label(a["reason"])
        c.unique_award(db,ident,a["source"],"mastery:"+spell)
        out={}
        if timed:
            start=k.state(db)["seconds"]
            out=hold(db,[(ident,actor)],integer(a["seconds"],1))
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
        fx=c.perk_effects(db,actor)
        # Well Read (A10): x1.25 after method and INT multipliers, independent or incomplete study only.
        pct=max([100]+fx.get("spell_study_pct",[])) if a["method"] in ("independent","incomplete") else 100
        speed=rate*(10+eff)
        require(speed>0,"learning speed must be positive")
        needed=-(-(progress["required"]-progress["credit"])*100//(speed*pct))
        if needed>0:
            out,elapsed=timed_activity(db,ident,actor,min(integer(a["seconds"],1),needed),True)
            progress=actor["study"][ref["id"]]
        else:
            integer(a["seconds"]);out,elapsed={"decision_required":False},0
        progress["credit"]+=elapsed*speed*pct//100
        if progress["credit"]>=progress["required"] and not out.get("stop"):   # QA-P2-13: settle first, then roll
            prof=min(rank(actor,x) for x in entry["currents"])
            hybrid=sum(fx.get("hybrid_learning_check",[])) if len(entry["currents"])>1 else 0   # Archmage
            test=rolls.check("Learn spell","INT",eff,prof,2*int(set(entry["currents"])<=set(actor["affinities"]))+eq.focus_bonus(db,actor,"spell_learning",entry["currents"])+hybrid,dc,who=actor)
            degree=test["degree"]
            if degree in ("success","exceptional success","extraordinary success"):
                actor["spells"].append(ref)
                adj.learning_bonus(db,actor,ref,degree)
                del actor["study"][ref["id"]]
            else:
                percent={"severe failure":50,"failure":25,"near success":10}[degree]
                extra=hours*3600*percent//100   # seconds of authored learning work
                if degree!="severe failure" and fx.get("learning_failure_work_pct"):   # Perfect Understanding
                    extra=-(-extra*min(fx["learning_failure_work_pct"])//6000)*60   # this share, rounded up to whole minutes
                progress["required"]+=extra*20
            out["degree"]=degree
    elif op=="research":
        fields(a,("op","actor","project","stage","seconds","reason","public"),("spell","dc","binary","currents","mundane","revolutionary"))
        label(a["project"]);label(a["reason"])
        mundane="mundane" in a or "mundane" in actor.get("research",{}).get(a["project"],{})
        require(mundane or actor["aptitude"]=="Kindled","research requires channeling")
        stages=("concept","theory","experiment","refinement","register")
        projects=actor.setdefault("research",{})
        item=projects.setdefault(a["project"],{"next":0,"elapsed":0})
        index=item["next"]
        require(index<len(stages) and stages[index]==a["stage"],"research stage out of order")
        if index==0 and "mundane" in a:   # original nonmagical research: the DM names its topic, skill and one-stage hours
            fields(a["mundane"],("topic","skill","hours"));label(a["mundane"]["topic"]);integer(a["mundane"]["hours"],1,1000)
            require("spell" not in a and a["mundane"]["skill"] in c.SKILLS and a["mundane"]["skill"] not in ("Spellcraft","Enchanting"),"invalid mundane research")
            item.update(mundane=a["mundane"])
        elif index==0:
            ref=a["spell"]; d=c.record(db,ref,{"spell"})
            require(ref not in actor["spells"] and actor["stats"]["INT"]>=d["int_gate"],"invalid proposed technique")
            item.update(spell=ref)
        entry=None if mundane else c.record(db,item["spell"],{"spell"})
        hours=item["mundane"]["hours"] if mundane else (1,2,6,16,40,100)[entry["tier"]]
        seconds=integer(a["seconds"],0)
        bold=boolean(a.get("revolutionary",False))
        if bold: require(index==1 and not item.get("revolutionary") and c.perk_effect(db,actor,"research_retry_pct"),"Revolutionary Mind answers one failed theory check in a project")
        out={"decision_required":False}
        fx=c.perk_effects(db,actor)
        if seconds:
            out,elapsed=timed_activity(db,ident,actor,seconds,True)
            projects=actor["research"];item=projects[a["project"]]
            # Master Researcher: personally conducted original magical research is credited at its percentage.
            item["elapsed"]+=elapsed*max([100]+fx.get("research_progress_pct",[]))//100
        if not out.get("stop"):   # QA-P2-13: the stage advances only after an uninterrupted interval
            passed=True
            if index in (1,2):
                prof=rank(actor,item["mundane"]["skill"]) if mundane else rank(actor,"Spellcraft") if index==1 else min(rank(actor,x) for x in entry["currents"])
                perks=sum(fx.get("research_theory_check",[])) if index==1 else \
                    sum(fx.get("hybrid_learning_check",[])) if not mundane and len(entry["currents"])>1 else 0   # Experimental Mind / Archmage
                aid=heritage.skill_bonus(actor,item["mundane"]["skill"]) if mundane else eq.focus_bonus(db,actor,"spell_research",entry["currents"])
                test=rolls.check("Research stage","INT",c.derived(db,actor)["effective"]["INT"],prof,aid+perks,integer(a["dc"],1),who=actor)
                passed=binary(test,a["binary"])
                if not passed:   # a failed stage costs the learning schedule's share of one stage's work before registration
                    from .techniques import EXTRA_WORK
                    share=EXTRA_WORK.get(test["degree"],0)
                    if bold and share: share=min(share,c.perk_effect(db,actor,"research_retry_pct"));item["revolutionary"]=True
                    item["extra"]=item.get("extra",0)+hours*3600*share//100
                    out["extra_seconds"]=hours*3600*share//100
            if index==4:
                require(item["elapsed"]>=3*hours*3600+item.get("extra",0),"insufficient baseline research time")
            if index==4 and mundane: out["established"]=item["mundane"]["topic"]
            elif index==4:
                require(item["spell"] not in actor["spells"],"already registered")
                actor["spells"].append(item["spell"])
            if passed: item["next"]+=1
            out["advanced"]=passed
    else: raise ValueError("unknown M3 action")
    save(db,ident,actor)
    return out


def turn_label(db,expiry,who):
    """R-M8-09(d): an inert turn anchor belongs to a current combatant and records a past application second."""
    row=db.execute("select due,resolved,decision from scheduled where id=?",(expiry,)).fetchone()
    require(row and row["resolved"]==1 and row["decision"]==0 and row["due"]<=k.state(db)["seconds"] and who is not None
            and db.execute("select 1 from combatant where actor=?",(who,)).fetchone(),"orphan turn boundary")


def audit_world(db):
    now=k.state(db)["seconds"]
    require(not db.execute("select 1 from scheduled where resolved=0 and due<?",(now,)).fetchone(),"overdue unresolved event")
    for row in db.execute("select e.*,s.due,s.resolved from effect e left join scheduled s on e.expiry=s.id"):
        from .creatures import ENCOUNTER_BOUND, TURN_BOUND, UNLIT, scene_active
        if row["expiry"] is None and row["channel"]=="dr:shell":   # C3: held until released or the battle ends
            require(db.execute("select 1 from combatant where actor=?",(row["target"],)).fetchone() and row["caster"]==row["target"],"orphan shell")
        elif row["expiry"] is None and row["channel"].startswith("limb:"):   # Master of the Clinch: as long as the grapple
            from .techniques import audit_effect
            audit_effect(db,row)
        elif row["expiry"] is None and row["channel"]==UNLIT:   # a lantern moth's dismissed light, until it relights
            require(row["caster"]==row["target"] and row["spell"]=="creature.lantern_moth","orphan dismissed light")
        elif row["expiry"] is None and row["channel"] in ENCOUNTER_BOUND:   # R-M8-09(b): ended with the encounter
            require(scene_active(db) and row["caster"]!=row["target"],"orphan encounter rider")
        elif (row["expiry"] or "").startswith("turn:") and row["resolved"]==1:   # R-M8-09(d): ended at a combatant's turn boundary
            turn_label(db,row["expiry"],row[TURN_BOUND.get(row["channel"],"caster")] if row["channel"] in TURN_BOUND else None)
        else: require(row["expiry"] and row["resolved"]==0 and row["due"]>=now,"orphan effect expiry")
        integer(row["power"],-99 if row["channel"].startswith("recovery:") else 0); label(row["channel"])   # a weak spirit lowers a rest benefit; the rest itself floors at 0
        c.record(db,{"id":row["spell"],"version":row["version"]},{"spell","consumable","creature","enchantment"}|({"perk"} if row["channel"].startswith(("aid:","limb:")) else {"shield"} if row["channel"] in ("guard:brace","guard:take_cover","guard:shield_wall") else set()))
        if row["spell"].startswith("enchant."):
            from .enchanting import audit_effect as audit_binding
            audit_binding(db,row)
        else:
            from .workings import WORKS,audit_effect as audit_working
            if row["spell"] in WORKS: audit_working(db,row)
    for row in db.execute("select a.id,a.document,s.deadline,q.due,q.resolved,q.decision from actor a left join survival s on a.id=s.actor left join scheduled q on s.deadline=q.id"):
        dying=json.loads(row["document"]).get("life")=="dying"
        require(dying==(row["deadline"] is not None),"survival/life mismatch")
        if dying: require(row["decision"]==int(db.execute("pragma user_version").fetchone()[0]==3) and row["resolved"]==0 and row["due"]>=now,"invalid survival deadline")
    if db.execute("pragma user_version").fetchone()[0]>=4:
        require(not db.execute("select 1 from scheduled q left join survival s on s.deadline=q.id where q.prompt='Survival deadline' and q.resolved=0 and s.actor is null limit 1").fetchone(),"orphan survival deadline")
        for cond in db.execute("select c.*,s.resolved,s.due from condition_instance c left join scheduled s on c.expiry=s.id"):
            linked=cond["cause"]=="spell" and cond["kind"] in adj.SPELL_CONDITIONS and db.execute("select 1 from effect where id=? and target=? and caster=?",(cond["id"],cond["target"],cond["source"])).fetchone()
            if cond["cause"]=="creature":
                from .creatures import hold_spec
                spec=hold_spec(db,cond["source"],cond["kind"])
                linked=not spec["seconds"] and bool(cond["expiry"])==bool(spec["until"])
            require((adj.CAUSE.get(cond["kind"])==cond["cause"] or linked) and cond["target"]!=cond["source"],"invalid condition provenance")
            if (cond["expiry"] or "").startswith("turn:") and cond["resolved"]==1: turn_label(db,cond["expiry"],cond["target"] if cond["cause"]=="creature" else None)
            elif cond["expiry"]: require(cond["resolved"]==0 and cond["due"]>=now,"invalid condition expiry")
    for (event,) in db.execute("select id from scheduled where id glob 'venom/*' and resolved=0"):   # R-M8-09(f)
        require(db.execute("select 1 from actor where exists (select 1 from json_each(document,'$.delayed') where "
                           "json_extract(value,'$.id')=?)",(event[6:],)).fetchone(),"orphan venom event")
    members=list(db.execute("select * from combatant order by position"))
    battle=db.execute("select * from battle").fetchone()
    require(bool(members)==bool(battle),"combatant/battle mismatch")
    if battle:
        require(db.execute("select active from encounter_guard").fetchone()[0],"missing encounter lock")
        integer(battle["turn"],0,len(members)-1);integer(battle["round"],1)
        for i,row in enumerate(members):
            require(row["position"]==i and row["acted"] in (0,1) and row["reacted"] in (0,1),"invalid turn state")
            integer(row["moved"],0,row["movement_limit"])


def contest_terms(db,name,ident,actor,a,braced=None):
    """Both sides of one opposed maneuver, validated before either roll."""
    target=c.load(db,a["target"]);living(target)
    require(a["target"]!=ident,"invalid opposed target")
    if name!="crush": require(a["outcome"] in {"disarm":("disarmed",),"grapple":("restrained",),"shove":("displaced","prone")}[name],"invalid maneuver outcome")
    require(a["opposition"].get("binary")=="threshold","D01: declare raw-total opposed adjudication")
    from .creatures import grapple_terms
    authored=grapple_terms(db,actor,a) if name=="grapple" else None   # C3: the creature's authored grapple
    terms=[]
    if "footing" in a: require(a["footing"]=="solid_ground","unknown typed footing")   # DM-declared (kernel)
    for who,participant in (("attacker",actor),("defender",target)):
        t=a["opposition"][who];fields(t,("attribute","skill","modifier"),("creature_scope","ancestry_scope") if who=="defender" and name=="shove" else ())
        c.known_skill(db,t["skill"],participant["aptitude"])
        level=authored if who=="attacker" and authored is not None else rank(participant,t["skill"])
        extra=0
        if "creature_scope" in t:   # C3c: resisting forced movement (giant elk, stone golem)
            from .creatures import scoped
            floor,extra,_=scoped(db,participant,t["creature_scope"],t["skill"],"forced")
            level=max(level,floor)
        mine=c.perk_effects(db,participant)
        keys=({"grapple":("grapple_initiate",),"crush":("maintain_grapple",),"shove":("shove_attack",)} if who=="attacker" else
              {"disarm":("resist_disarm",),"grapple":("resist_grapple_shove",),"crush":("resist_grapple_shove",),
               "shove":("resist_grapple_shove",)+(("resist_prone",) if a.get("outcome")=="prone" else ())}).get(name,())
        extra+=sum(sum(mine.get(key,[])) for key in keys)
        if name=="shove" and who=="defender" and a["outcome"]=="displaced":
            # Shield Arm braces a wielded shield against displacement; Iron Advance holds its footing for the turn.
            if any(eq.where(g) in eq.HAND and eq.active(g) and k.lookup(db,g["entry"]["id"],g["entry"]["version"])["kind"]=="shield" for g in participant["gear"]):
                extra+=sum(mine.get("brace_shield",[]))
            extra+=protection(db,a["target"],"aid:footing")
        if name=="shove" and who=="defender":   # Unyielding Shield, with the same bracing as Shield Arm
            from .enchanting import braced as shield_braced
            extra+=shield_braced(db,a["target"],participant)
        lineage=None
        if "ancestry_scope" in t:   # Stream A/B2: a defender-only ancestry scope with a native typed cause
            fields(t["ancestry_scope"],("claim",))
            require(a["outcome"]=="displaced" and a.get("footing")=="solid_ground","no native cause for this ancestry scope")
            from . import ancestry
            require(hasattr(ancestry,"opposition"),"ancestry opposition scope awaits integration")
            gain,favored,lineage=ancestry.opposition(db,participant,label(t["ancestry_scope"]["claim"]),t["skill"],t["attribute"],
                                                     cause="solid_ground_displacement")
            extra+=integer(gain,0,10);require(type(favored) is bool,"invalid ancestry scope result")
            lineage=dict(applied=lineage,advantage=favored)
        bonus=c.derived(db,participant)["effective"][t["attribute"]]+level+extra+heritage.skill_bonus(participant,t["skill"])+integer(t["modifier"],-100,100)
        terms.append((who,bonus,who=="defender" and (bool(braced) or name=="shove" and on_guard(db,a["target"],participant,"brace") or bool(lineage and lineage["advantage"])),lineage))
    return terms,braced


def contest(db,name,ident,a,plan,rolls):
    terms,braced=plan
    actor=c.load(db,ident);scores=[]
    # Every scope on both sides is validated above, before either opposed roll.
    lineage=None
    for who,bonus,advantage,scope in terms:
        score=rolls.dice("Opposed maneuver "+who,1,20,bonus)
        if advantage:   # Hold the Line or an ancestry scope: one advantage on the defender's resistance roll
            score=max(score,rolls.dice("Opposed maneuver defender advantage ("+("Hold the Line" if braced else "ancestry" if scope else "Brace")+")",1,20,bonus))
        if scope: lineage=scope
        scores.append(score)
    # Opposed ties favor the existing situation. Natural adjustments remain D01.
    won=scores[0]>scores[1]
    if won and name!="crush":
        if not db.execute("select 1 from condition_instance where target=? and source=? and kind=?",(a["target"],ident,a["outcome"])).fetchone():
            adj.condition(db,a["target"],ident,a["outcome"],name,a.get("duration_seconds"))
        save(db,a["target"],c.load(db,a["target"]))
    out={"applied":won,**({"hold_the_line":braced} if braced else {}),**({"ancestry_scope":lineage} if lineage else {})}
    if won and name=="shove" and a["outcome"]=="displaced" and c.perk_effects(db,actor).get("shove_extra_displacement_m"):
        out["extra_displacement_m"]=c.perk_effect(db,actor,"shove_extra_displacement_m")   # Forceful Blow, if space permits
    if won and "pull_m" in a: out["pulled_m"]=a["pull_m"]   # the frog's tongue: the declared feasible pull
    if "clinch" in a and scores[0]-scores[1]>=5:   # Master of the Clinch
        from .techniques import clinch
        out["clinch"]=clinch(db,ident,a["target"],actor,a["clinch"])
    return out


TOWERS=("shield.tower","shield.pavise")


def shields_held(db,actor):
    return [g for g in actor["gear"] if eq.where(g) in eq.HAND and eq.active(g) and k.lookup(db,g["entry"]["id"],g["entry"]["version"])["kind"]=="shield"]


def on_guard(db,ident,actor,name):
    """Brace or Take Cover, while the shield it was taken with is still held."""
    row=db.execute("select spell from effect where target=? and channel=?",(ident,"guard:"+name)).fetchone()
    return bool(row and actor.get("life","alive")=="alive" and any(g["entry"]["id"]==row[0] for g in shields_held(db,actor)))


def shield_wall(db,ident):
    """S8-00 (approved): +1 physical defense while this creature and the wall's bearer both still hold their shields."""
    row=db.execute("select caster from effect where target=? and channel='guard:shield_wall'",(ident,)).fetchone()
    return int(bool(row) and all(on_guard(db,who,c.load(db,who),"shield_wall") for who in {ident,row[0]}))


def maneuver(db,a,rolls):
    from .techniques import clinch_terms,limb_free,ref_of,warlord
    name=a["name"];ident=a["actor"]
    actor=c.load(db,ident);living(actor,True)
    row=db.execute("select * from combatant where actor=?",(ident,)).fetchone()
    require(row,"maneuver requires an active battle")
    cost={"sprint":2,"disarm":3,"grapple":2,"shove":1,"cleave":4,"offhand":2,"crush":2,"shield_bash":2,"brace":2,"take_cover":2,"shield_wall":3}[name]
    effects=c.perk_effects(db,actor)
    discount={"sprint":"sprint_sp_reduction","grapple":"grapple_sp_reduction","cleave":"cleave_sp_reduction",
              "offhand":"offhand_sp_reduction"}.get(name)
    if discount: cost=max(0,cost-sum(effects.get(discount,[])))   # M8.1 perks, before the armor surcharge
    if name=="sprint":   # Marathoner: the turn's first Sprint is free, a carrying surcharge is not
        from . import limited
        free=limited.available(db,ident,actor,"free_sprint")
        if free: cost=0;limited.spend(db,ident,free)
    if name=="shield_bash" and "ram" not in a: cost-=sum(effects.get("shield_bash_sp_reduction",[]))   # Shield Ram names its own 2 SP
    warcry=None
    if name in ("sprint","grapple","shove","cleave","crush","shield_bash"): cost+=eq.strenuous_cost(db,actor)
    cost,unflagged=unflagging(db,ident,actor,cost)
    require(actor["resources"]["sp"]>=cost,"insufficient maneuver stamina")
    if "warlord" in a:
        from .techniques import warlord_terms
        require(name=="shove","Warlord follows a shove");warcry=warlord_terms(db,ident,actor,a["warlord"],cost)
    braced=hold_the_line(db,a) if name in ("shove","grapple") and "hold_the_line" in a else None
    # A later cleave target's ineligible reaction must not roll an earlier attack.
    if name in ("cleave", "offhand") and isinstance(a.get("attacks"), list):
        for hit in a["attacks"]:
            if "reaction_item" in hit:
                defender = c.load(db, hit["target"])
                harm_for(db, defender, hit["harm"])
                prepare_physical_item(db, hit, defender)
    actor["resources"]["sp"]-=cost
    if unflagged:
        from . import limited
        limited.spend(db,ident,unflagged)
    if name in ("brace","take_cover"):   # master VIII.3: 2 SP; an action, until the start of the bearer's next turn
        fields(a,("op","name","actor","public"))
        shield=next((g for g in shields_held(db,actor) if name=="brace" or g["entry"]["id"] in TOWERS),None)
        require(shield and not beastly(actor),"bracing needs a held shield" if name=="brace" else "only a held tower shield gives that cover")
        limb_free(db,ident,shield)
    if name=="shield_wall":   # S8-00: 3 SP; an action, until the start of the bearer's next turn
        fields(a,("op","name","actor","allies","adjacent","public"))
        shield=next(iter(shields_held(db,actor)),None)
        require(shield and not beastly(actor),"a shield wall needs a held shield")
        limb_free(db,ident,shield)
        require(isinstance(a["allies"],list) and len(a["allies"])<=8 and a["adjacent"] is True,"name the adjacent allies in the wall")
        wall=[(ident,shield)]
        for who in a["allies"]:
            require(identifier(who) not in [w for w,_ in wall] and db.execute("select 1 from combatant where actor=?",(who,)).fetchone(),"each ally in the wall is a different combatant")
            other=c.load(db,who);living(other,True)
            held=next(iter(shields_held(db,other)),None)
            require(held,"each ally in the wall holds a shield")
            wall.append((who,held))
    if name!="offhand": consume_turn(db,ident)
    save(db,ident,actor)
    if name in ("brace","take_cover"):
        from .techniques import aid
        aid(db,ident,ident,shield["entry"],"guard:"+name,1)
        return {"until":"the start of your next turn"}
    if name=="shield_wall":
        from .techniques import aid
        for who,held in wall: aid(db,ident,who,held["entry"],"guard:shield_wall",1)
        return {"until":"the start of your next turn","physical_defense":1,"wall":[who for who,_ in wall]}
    if name=="sprint":
        fields(a,("op","name","actor","public"))
        from .creatures import movement as base_move
        allowance=2*base_move(db,actor)  # sprint doubles the base allowance (10 m for a character)
        db.execute("update combatant set movement_limit=? where actor=?",(allowance,ident))
        return {"movement_allowance_m":allowance}
    if name in ("disarm","grapple","shove"):
        fields(a,("op","name","actor","target","opposition","public","outcome"),("duration_seconds",)+(("distance_m","medium","pull_m","clinch") if name=="grapple" else ())+(("hold_the_line",) if name in ("shove","grapple") else ())+(("footing","warlord") if name=="shove" else ()))
        if "clinch" in a: clinch_terms(db,ident,actor,a["clinch"])
        out=contest(db,name,ident,a,contest_terms(db,name,ident,actor,a,braced),rolls)
        if out["applied"] and warcry: out["warlord"]=warlord(db,ident,a["warlord"],warcry,a["target"])
        return out
    if name=="crush":   # Crushing Hold: an opposed grapple check against a creature this actor already holds
        fields(a,("op","name","actor","target","opposition","harm","public"),("clinch",))
        ref_of(db,actor,"crush_dice")
        require(db.execute("select 1 from condition_instance where target=? and source=? and cause='grapple'",(a["target"],ident)).fetchone(),"maintain a grapple to crush")
        if "clinch" in a: clinch_terms(db,ident,actor,a["clinch"])
        terms=contest_terms(db,name,ident,actor,a);other=c.load(db,a["target"])
        harm_for(db,other,a["harm"])
        out=contest(db,name,ident,a,terms,rolls)
        if out["applied"]:
            armor,rating=eq.primary_armor(db,other);held=dict(a["harm"],dr=rating) if armor else a["harm"]
            raw=max(0,rolls.dice("Crushing Hold",c.perk_effect(db,actor,"crush_dice"),6,c.derived(db,actor)["effective"]["STR"]))
            out["damage"]=damage(db,a["target"],other,raw,"bludgeoning",held,rolls);save(db,a["target"],other)
        return out
    if name=="shield_bash":   # master VIII.3: 2 SP, 1d4 + STR, an action with a held shield
        fields(a,("op","name","actor","attack","public"),("ram",))
        shields=[g for g in actor["gear"] if eq.where(g) in eq.HAND and eq.active(g) and k.lookup(db,g["entry"]["id"],g["entry"]["version"])["kind"]=="shield"]
        require(shields and not beastly(actor),"a shield bash needs a held shield");limb_free(db,ident,shields[0])
        require(isinstance(a["attack"],dict) and not {"op","actor","weapon","weapon_lot","skill","attribute","maneuver","public","profile","thrown","driving_charge"}&set(a["attack"]),"the shield sets the attack")
        ram=None
        if "ram" in a:
            ref_of(db,actor,"shield_ram");ram=follow_shove(db,ident,actor,a["attack"]["target"],a["ram"])
        out=physical(db,dict(a["attack"],op="attack",actor=ident,weapon=None,skill="Unarmed",attribute="STR",public=a["public"]),rolls,consume=False,bash=True)
        if ram and out["hit"] and "protector" not in out: out["ram"]=shove_through(db,ident,ram,rolls)
        return out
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
        alternatives=[eq.identity(g) for g in actor["gear"] if g["entry"]==second and eq.where(g) in ("left","right") and eq.active(g) and eq.identity(g)!=row["standard_lot"]]
        require(alternatives and hits[0].get("weapon_lot",alternatives[0]) in alternatives,"distinct usable offhand required")
        hits=[{**hits[0],"weapon_lot":hits[0].get("weapon_lot",alternatives[0])}]
        db.execute("update combatant set offhand_used=1 where actor=?",(ident,))
    return {"attacks":[physical(db,{**hit,"op":"attack","actor":ident,"public":a["public"],
                      "maneuver":"offhand" if name=="offhand" else "standard"},rolls,consume=False) for hit in hits]}


def cast_quote(db,q):
    fields(q,("actor","spell","requirements","distance_m"),("reservoirs","overcast","overcast_control","proposal","modification"))
    actor=c.load(db,q["actor"]);living(actor,True)
    plan=spell_plan(db,q,actor,q["spell"],c.record(db,q["spell"],{"spell"}))
    draws,remainder=reservoir_draws(db,actor,q.get("reservoirs",[]),plan["cost"])
    draws={f"{name}:{kind}":mp for (name,kind),mp in draws.items()}
    personal=min(actor["resources"]["mp"],remainder)
    sacrifice=2*(remainder-personal)
    cap=c.derived(db,actor)["maxima"]["hp"]-actor.get("vitality",0)-sacrifice
    available={eq.identity(g):actor["charges"][eq.identity(g)] for g in actor["gear"] if eq.identity(g) in actor.get("charges",{}) and
               eq.where(g) in eq.HAND|{"carried","pouch","neck"} and g.get("condition",1)>0}
    return {"available_reservoirs":available,"available_mp":actor["resources"]["mp"],"effect":plan["effect"],**({"magnitude_halves":plan["scale"]} if "scale" in plan else {}),"control_dc":plan.get("control_dc"),"failure_payment":plan.get("failure_mp","quoted"),"price_mp":plan["cost"],"reservoirs":draws,"personal_mp":personal,"vitality_hp":sacrifice,
            "recoverable_hp_after":max(0,cap),"affordable":actor["resources"]["hp"]>=sacrifice,
            "incapacitating_payment":bool(sacrifice and sacrifice==actor["resources"]["hp"])}


def senses_view(db,ident):
    """Stream A S7: the viewer's own active senses (kind, range, expiry); nothing perceived is implied."""
    return [dict(id=r["id"],spell=r["spell"],kind=r["channel"][6:],range_m=r["power"],due=r["due"]) for r in db.execute(
        "select e.id,e.spell,e.channel,e.power,s.due from effect e join scheduled s on s.id=e.expiry where e.target=? and e.channel like 'sense:%' order by e.channel,e.id",(ident,))]


def concentration_view(db,ident):
    c.load(db,ident)
    return {"maintained":[dict(row) for row in db.execute(
        "select e.id,e.spell,e.version,s.due from effect e join scheduled s on s.id=e.expiry where e.caster=? and e.concentration=1 order by s.due,e.id",(ident,))]}
