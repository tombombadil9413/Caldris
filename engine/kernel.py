"""One synchronous dispatcher. One immediate transaction per batch."""
import json
import os
from pathlib import Path
import secrets
import sqlite3
import uuid
from .resolution import boolean, check, fields, integer, label, require

ROOT=Path(__file__).resolve().parents[1]


def encode(v):
    return json.dumps(v,sort_keys=True,ensure_ascii=False,separators=(",",":"),allow_nan=False)


# Integration (B12): charge_bound_reservoir is terminal in action batches and a mid-charge decision issues a stable
# partial receipt (professions.charge_bound_reservoir). Advertised only after the native tests in test_integration.
BOUND_CHARGE_V1=True

def connect(path,version_required=11):
    db=sqlite3.connect(Path(path).resolve().as_uri()+"?mode=rw",uri=True,timeout=8,isolation_level=None)
    db.row_factory=sqlite3.Row
    db.execute("pragma foreign_keys=on")
    version=db.execute("pragma user_version").fetchone()[0]
    require(version==version_required and db.execute("pragma application_id").fetchone()[0]==0x434C4631,"incompatible foundation database")
    return db


def init(path, synthetic=False):
    path=Path(path)
    fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    os.close(fd)
    db=sqlite3.connect(path)
    try:
        db.executescript((ROOT/"engine/schema.sql").read_text())
        db.executescript((ROOT/"engine/character-schema.sql").read_text())
        db.executescript((ROOT/"engine/combat-schema.sql").read_text())
        db.executescript((ROOT/"engine/m4-schema.sql").read_text())
        db.executescript((ROOT/"engine/settlement-schema.sql").read_text())
        db.executescript((ROOT/"engine/m5-schema.sql").read_text())
        db.executescript((ROOT/"engine/m6-schema.sql").read_text())
        db.executescript((ROOT/"engine/m61-schema.sql").read_text())
        db.executescript((ROOT/"engine/m82-schema.sql").read_text())
        db.executescript((ROOT/"engine/m83-schema.sql").read_text())
        db.executescript((ROOT/"engine/m84-schema.sql").read_text())
        db.execute("pragma application_id=1129072177")
        db.execute("insert into state values(1,?,0,0,null,null,?)",("synthetic" if synthetic else "staging",uuid.uuid4().hex))
        db.commit()
    finally:
        db.close()


def state(db):
    return dict(db.execute("select mode,revision,seconds,scene,waiting,save_uid from state where singleton=1").fetchone())


# Beta 0.1 launch: a reviewed real world is installed in staging mode, which refuses play. The one authorized
# transition is a single immutable transaction under this reserved receipt ID (scope.activate). Staging mode is kept;
# play is legal in staging only while that receipt is present. Nothing is relabelled synthetic.
ACTIVATION="campaign-activation"


def activation(db):
    """The activation receipt of a staging save, or None while it is inactive."""
    row=db.execute("select revision,request,result from transaction_log where id=?",(ACTIVATION,)).fetchone()
    if not row:
        return None
    action=json.loads(row["request"])["actions"][0]
    return dict(revision=row["revision"],edition=action["edition"],launch=action["launch"],save_uid=action["save_uid"],
                result=json.loads(row["result"])["outcomes"][0])


def active(db):
    return state(db)["mode"]=="staging" and activation(db) is not None


def touch(db,scope,rev):
    db.execute("insert into scope_version values(?,?) on conflict(scope) do update set rev=excluded.rev",(scope,rev))


def advance(db,duration,*,round_transition=False,until=None):
    """Advance world time, running due events in order, and report why it stopped early, if it did.

    QA-P2-12/13: `stop` is the single interruption signal every timed consumer gates completion on: "decision" (a
    player decision is waiting), "pending" (a private consequence must settle first), "continuation" (the per-call
    event budget), or "condition" (the caller's `until` predicate reported that its activity can no longer continue,
    e.g. a workshop closed). The clock stops at the due second of the event that caused it; earned time is kept."""
    require(round_transition or not db.execute("select active from encounter_guard").fetchone()[0],"encounter controls time")
    s=state(db)
    require(s["waiting"] is None,"resolve pending decision first")
    end=integer(s["seconds"]+integer(duration))
    fired=[]
    waiting=None
    stop=None
    remaining=256
    while waiting is None:
        # Re-read the head after every callback. A payment can schedule an earlier default.
        event = db.execute("SELECT * FROM scheduled WHERE resolved=0 AND due<=? "
                           "ORDER BY due,decision,id LIMIT 1", (end,)).fetchone()
        if event is None:
            break
        if remaining==0:
            from . import timeline
            end=state(db)["seconds"]
            timeline.barrier(db,"continue/"+secrets.token_hex(16),"continuation",None,dict(at=end))
            stop="continuation"
            break
        remaining-=1
        db.execute("UPDATE state SET seconds=?", (event["due"],))
        if event["visible"]:
            fired.append({"id":event["id"], "at":event["due"], "notice":event["prompt"]})
        if event["decision"]:
            waiting = event["id"]
            end = event["due"]
            stop = "decision"
            break
        from . import accounts, encounter, professions, overload
        from . import timeline
        key = timeline.next_event(db,event["id"])
        if key.startswith("world/"):
            from . import stories
            stories.due(db,key)
        elif key.startswith(overload.PREFIX):
            if overload.on_due(db, key):
                end = event["due"]
        elif key.startswith(accounts.PREFIX):
            timeline.cash_group(db,event["due"],end)
        elif key.startswith(professions.QUEUE_PREFIX):
            professions.settle_due(db, key)
        else:
            encounter.on_due(db, key)
        if not key.startswith(accounts.PREFIX):
            db.execute("UPDATE scheduled SET resolved=1 WHERE id=?", (key,))
        if db.execute("SELECT 1 FROM pending LIMIT 1").fetchone():
            end=event["due"]
            stop="pending"
            break
        if until is not None and until():
            end=event["due"]
            stop="condition"
            break
    db.execute("update state set seconds=?,waiting=?",(end,waiting))
    # The key is present only on an early stop, so an uninterrupted receipt is unchanged from earlier builds.
    return {"seconds":end,"notices":fired,"decision_required":waiting is not None,**({"stop":stop} if stop else {})}


def act(db,a,aid,slot,rev,rng,dm=False):
    op=a["op"]
    from . import characters, encounter, timeline, atlas
    if op=="activate_campaign":
        require(dm,"DM adjudication required")
        from . import scope
        return scope.activate(db,a)
    if op in timeline.ACTIONS:
        require(dm,"private adjudication required")
        outcome=timeline.dispatch(db,a)
        # A waiting decision (reachable only beside a migration review) still precedes any further delivery.
        if not db.execute("SELECT 1 FROM pending LIMIT 1").fetchone() and state(db)["waiting"] is None:
            delivery=advance(db,0,round_transition=True)
            if delivery["notices"]:
                outcome=delivery
        return outcome
    atlas.check_action(db,a)
    from . import professions,adjudication
    if op == "damage_item":
        require(dm, "DM adjudication required")
        fields(a, ("op", "owner", "lot", "points", "event"), ("cause",))   # B4: the item owner validates a typed cause
        from . import equipment
        actor = characters.load(db, a["owner"])
        item = equipment.lot(actor, a["lot"])
        equipment.condition(db, item, dict(a, op="wear_item"))
        if "assigned_work" in actor and not item["condition"]:
            project = actor["projects"][actor["assigned_work"]["project"]]
            if a["lot"] in (project["station"], project["vessel"]):
                encounter.interrupt_work(db, a["owner"], actor)
        characters.clamp(db, actor, a["owner"])
        encounter.save(db, a["owner"], actor)
        return {"concealed": True}
    if op=="dm_condition":
        require(dm,"DM adjudication required")
        fields(a,("op","condition_id","reason"))
        label(a["reason"])
        row=db.execute("select * from condition_instance where id=?",(label(a["condition_id"]),)).fetchone()
        require(row,"unknown condition")
        adjudication.remove_condition(db,row)
        return {"concealed":True}
    if op not in ("end_turn","answer"):
        require(not db.execute("select 1 from battle where singleton=1 and boundary_pending=1").fetchone(),"finish interrupted round first")
    if op in adjudication.DOWNTIME:
        require(not db.execute("select active from encounter_guard").fetchone()[0],"downtime unavailable during encounter")
    if a.get("actor") and op!="pause_project":
        row=db.execute("select json_type(document,'$.assigned_work') from actor where id=?",(a["actor"],)).fetchone()
        require(not row or row[0] is None,"pause assigned production before another action")
    if isinstance(a.get("actor"),str) and op!="ritual" and (op in encounter.ACTIONS or op in adjudication.DOWNTIME or op in professions.ACTIONS or op in ("use_item","command_allies","vanish","rally","use_binding","use_working","character_check","train","study_spell")):
        # Round two A1: no overlapping activity while a ritual is in progress (a battle start interrupts it).
        row=db.execute("select json_type(document,'$.ritual') from actor where id=?",(a["actor"],)).fetchone()
        require(not row or row[0] is None,"continue or cancel the ritual in progress first")
        require(not encounter.in_stasis(db,a["actor"]),"a creature in stasis cannot act")
    from . import accounts, commerce, social, overload
    from . import stories
    if op in stories.ACTIONS:
        require(dm,"world adjudication required")
        return stories.dispatch(db,a,aid,slot)
    if op in social.DM_ACTIONS:
        require(dm, "DM adjudication required")
        return social.dispatch(db, a, aid, slot, rev, rng)
    if op in commerce.DM_NPC_ACTIONS:
        require(dm, "DM adjudication required")
        require(not db.execute("select active from encounter_guard").fetchone()[0], "commerce unavailable during encounter")
        return commerce.npc_sheet(db, a, aid, slot) if op == "npc_sheet" else commerce.npc_stock(db, a)
    if op in accounts.DM_ACTIONS or op in ("purchase_materials", "trade", "open_offer", "close_offer", "deposit", "withdraw"):
        require(not db.execute("select active from encounter_guard").fetchone()[0], "commerce unavailable during encounter")
        if op in ("purchase_materials", "trade"):
            return commerce.purchase(db, a)
        if op in ("open_offer", "close_offer"):
            require(dm, "DM adjudication required")
            return commerce.offer(db, a)
        require(dm or op in ("deposit", "withdraw"), "DM adjudication required")
        return accounts.dispatch(db, a)
    from . import creatures
    if op in creatures.DM_ACTIONS:
        require(dm,"DM adjudication required")
        return creatures.dispatch(db,a,encounter.Rolls(rng),aid,slot)
    from . import features
    if op in features.DM_ACTIONS:
        require(dm,"DM adjudication required")
        return features.dispatch(db,a,encounter.Rolls(rng))
    if op in professions.FACILITY_DM_ACTIONS:   # integration B1/B10: authenticated DM only, before receipt replay
        require(dm,"DM adjudication required")
        return professions.facility_admin(db,a)
    from . import ancestry
    if op in ancestry.DM_ACTIONS:
        require(dm,"DM adjudication required")
        return ancestry.dispatch(db,a,encounter.Rolls(rng))
    from . import zones
    if op in zones.DM_ACTIONS:
        require(dm,"DM adjudication required")
        return (zones.shift if op=="zone_shift" else zones.exposure)(db,a,encounter.Rolls(rng))
    if op in professions.ACTIONS:
        if {"area","scene","patient","injury_id"}&a.keys():   # B1: a thrown area dose; authority checked in transact before replay, forwarded here
            import inspect
            require(dm and "dm" in inspect.signature(professions.dispatch).parameters,"area item use awaits integration")
            return professions.dispatch(db,a,aid,slot,rng,dm=dm)
        return professions.dispatch(db,a,aid,slot,rng)
    from . import limited
    if op in limited.ACTIONS:
        return limited.dispatch(db,a)
    from . import techniques
    if op in techniques.ACTIONS | techniques.DM_ACTIONS:
        require(dm or op in techniques.ACTIONS,"DM adjudication required")
        return techniques.dispatch(db,a,aid,slot,encounter.Rolls(rng))
    from . import enchanting
    if op in enchanting.DM_ACTIONS:
        require(dm,"DM adjudication required")
        return enchanting.dispatch(db,a,aid,slot,encounter.Rolls(rng))
    from . import workings
    if op in workings.DM_ACTIONS:
        require(dm,"DM adjudication required")
        return workings.dispatch(db,a,aid,slot,encounter.Rolls(rng))
    if op in encounter.ACTIONS:
        return encounter.dispatch(db,a,aid,slot,rng)
    if op in characters.ACTIONS:
        return characters.dispatch(db,a,rev,rng,aid,slot)
    visibility=None
    if op in ("character_check","check","dice") and "roll_visibility" in a:
        a=dict(a);visibility=a.pop("roll_visibility")
    followups=None
    if op=="character_check":
        from .techniques import take_followups
        a=dict(a);roller=a.get("actor");followups=take_followups(db,a,dm)
        a=characters.check_terms(db,a,dm)
        op="check"
    elif op=="check": require("lucky" not in a,"unexpected check terms")
    if op in ("check","dice"):
        if op=="check":
            result=record=check(a,rng)
            if followups:
                from .techniques import after_check
                result,record=after_check(db,roller,a,result,followups,rng)
        else:
            fields(a,("op","count","sides","flat","reason","public"))
            count=integer(a["count"],1,100)
            sides=integer(a["sides"],2,1000)
            flat=integer(a["flat"],-1000,1000)
            label(a["reason"]);boolean(a["public"])
            faces=[rng.randint(1,sides) for _ in range(count)]
            result={"faces":faces,"sides":sides,"flat":flat,"total":sum(faces)+flat}
            record=result
        db.execute("insert into dice values(?,?,?,?)",(aid,slot,encode(a),encode(record)))
        if not a["public"]: return {"concealed":True}
        if visibility is not None:
            return {"rolls":adjudication.projection([{"result":result,"flat":a.get("flat",0)}],visibility)}
        return result
    if op=="observe":
        fields(a,("op","id","scope","body","source","certainty","public"))
        require(a["certainty"] in ("firsthand","reported","rumored","inferred","unknown"),"invalid knowledge source")
        scope=label(a["scope"])
        db.execute("insert into observation values(?,?,?,?,?,?,?)",(label(a["id"]),scope,label(a["body"],800),label(a["source"]),a["certainty"],boolean(a["public"]),rev))
        touch(db,scope,rev)
        return {"recorded":True}
    if op=="schedule":
        fields(a,("op","id","due","notice","decision","public"))
        require(not a["id"].startswith((professions.QUEUE_PREFIX, accounts.PREFIX, overload.PREFIX, stories.PREFIX)),"reserved scheduler identifier")
        require(not a["decision"] or a["public"],"a player decision needs a player-facing prompt")
        db.execute("insert into scheduled(id,due,prompt,decision,visible) values(?,?,?,?,?)",
                   (label(a["id"]),integer(a["due"],state(db)["seconds"]),label(a["notice"]),boolean(a["decision"]),boolean(a["public"])))
        return {"scheduled":True}
    if op=="answer":
        fields(a,("op","id","choice"))
        require(state(db)["waiting"]==label(a["id"]),"no matching decision")
        label(a["choice"])
        from . import creatures
        venom=None
        if a["id"].startswith(creatures.VENOM_PREFIX):   # R-M8-09(f): the delayed dose settles with real RNG
            require(a["choice"]=="settle","delayed venom is settled, not declined")
            venom=creatures.settle_venom(db,a["id"],encounter.Rolls(rng))
        db.execute("update scheduled set resolved=1 where id=?",(a["id"],))
        db.execute("update state set waiting=null")
        return {"answered":True,**({"venom":venom} if venom else {})}
    if op=="advance":
        fields(a,("op","seconds"))
        return advance(db,a["seconds"])
    if op=="enter":
        fields(a,("op","place"))
        require(db.execute("SELECT 1 FROM identity_ref WHERE id=? AND kind='place'",(label(a["place"]),)).fetchone(),"missing authored place")
        db.execute("update state set scene=?",(a["place"],))
        return {"scene":a["place"]}
    raise ValueError("unknown operation")


def dm_actions():
    from . import accounts, ancestry, commerce, creatures, features, professions, social, stories, techniques, timeline, zones, enchanting, workings
    return (timeline.ACTIONS | stories.ACTIONS | accounts.DM_ACTIONS | social.DM_ACTIONS | creatures.DM_ACTIONS | features.DM_ACTIONS | zones.DM_ACTIONS | professions.FACILITY_DM_ACTIONS
            | commerce.DM_NPC_ACTIONS | techniques.DM_ACTIONS | enchanting.DM_ACTIONS | workings.DM_ACTIONS | ancestry.DM_ACTIONS | {"open_offer", "close_offer", "dm_condition", "damage_item", "activate_campaign"})


def item_scope_adjudication(action):
    if action.get("op") != "creature_ability":
        return False
    resistance = action.get("resistance")
    if not isinstance(resistance, dict):
        return False
    claims = resistance.get("trait_scopes")
    return isinstance(claims, list) and any(isinstance(claim, dict) and "lot" in claim for claim in claims)


def relentless_claim(action):
    """M8.2: whether a hostile creature posing a meaningful threat (not helpless, not staged) is a DM ruling."""
    hits=[action]+[h for h in (action.get("attacks") if isinstance(action.get("attacks"),list) else []) if isinstance(h,dict)]
    return any("relentless" in h for h in hits)


def transact(db,q,rng=None,*,dm=False):
    from . import scope
    fields(q,("id","expected_revision","actions"),("guard",))
    aid=label(q["id"])
    expected=integer(q["expected_revision"])
    actions=q["actions"]
    require(isinstance(actions,list) and 0<len(actions)<=64,"invalid batch")
    require(dm or all(a.get("op") not in dm_actions() and not item_scope_adjudication(a)
                      and not (a.get("op")=="character_check" and ("context" in a or "trait_scopes" in a or "opening" in a or "surroundings" in a or "performance" in a or "sanctified" in a))
                      and not (a.get("op")=="research" and "mundane" in a)   # section 5: the DM sizes nonmagical research
                      and not relentless_claim(a)
                      and not (a.get("op")=="use_item" and ({"area","scene","patient","injury_id"}&a.keys()))   # B1: thrown area exposure; an item's scene
                      and not (a.get("op")=="maneuver" and "footing" in a)       # B2: typed footing circumstance
                      and not (a.get("op") in ("cast","ritual","use_item") and "scene" in (a.get("cast") if isinstance(a.get("cast"),dict) else a))   # section 7: the scene of a working
                      and not (a.get("op")=="ritual" and a.get("attested"))      # A1: site and material prerequisites
                      and not (a.get("op")=="cast" and (a.get("observed")=="attested" or "circumstance" in a
                               or (isinstance(a.get("counter"),dict) and a["counter"].get("observed")=="attested")))   # A3: observation, changed circumstances
                      and not (a.get("op") in ("cast","ritual") and "reconstructible" in (a.get("cast") if isinstance(a.get("cast"),dict) else a))   # A9: typed feasibility
                      for a in actions),"DM adjudication required")
    payload=encode(q)
    db.execute("begin immediate")
    try:
        old=db.execute("select request,result from transaction_log where id=?",(aid,)).fetchone()
        if old:
            require(old["request"]==payload,"conflicting retry")
            result=json.loads(old["result"])
        else:
            s=state(db)
            activating=len(actions)==1 and isinstance(actions[0],dict) and actions[0].get("op")=="activate_campaign"
            require(activating==(aid==ACTIVATION),"the activation receipt is reserved for one activate_campaign action")
            if activating:
                require(dm and s["mode"]=="staging" and s["revision"]==0 and "guard" in q,
                        "activation needs a guarded DM request on a fresh inactive staging save")
            else:
                require(s["mode"]=="synthetic" or active(db),"staging is paused; the campaign is not activated")
            require(expected==s["revision"],"stale revision")
            if "guard" in q:
                require(q["guard"]==scope.guard(db),"stale context")
            review=False
            if db.execute("SELECT 1 FROM pending LIMIT 1").fetchone():
                require(len(actions)==1 and actions[0]["op"]=="settle_pending","pending private settlement")
                # M7: a migration review precedes any legacy player decision that may depend on it.
                review=bool(db.execute("SELECT 1 FROM pending WHERE id=? AND kind='migration'",(str(actions[0].get("id")),)).fetchone())
            require(not s["waiting"] or actions[0]["op"]=="answer" or review,"answer the pending decision first")
            require(all(a["op"] not in ("travel","advance","rest","train","activity","study_spell","end_turn","practice_spell","research","charge_reservoir","charge_bound_reservoir","ritual","work_project","harvest","meditate","hold_breath","undertake","prepare_perk","use_binding") for a in actions[:-1]),"advance is terminal; resume after any interruption")
            rev=expected+1
            rng=rng or secrets.SystemRandom()
            from . import overload
            result={"revision":rev,"outcomes":[]}
            for i,a in enumerate(actions):
                now=state(db)   # one read serves the boundary check and the next action's clock
                if i:
                    require(not db.execute("SELECT 1 FROM pending LIMIT 1").fetchone(),"pending private settlement")
                    # QA-P2-03: a scheduled player decision is a barrier between actions, and any action that let
                    # world time pass is terminal (timed item application included), whatever its op. Both refuse
                    # the whole batch, which rolls back.
                    require(now["waiting"] is None,"answer the pending decision first")
                    require(now["seconds"]==clock,"advance is terminal; resume after any interruption")
                clock=now["seconds"]
                result["outcomes"].append(overload.run(db,a,aid,i,rev,rng,dm))
            scope.rotate(db)
            db.execute("insert into transaction_log values(?,?,?,?)",(aid,rev,payload,encode(result)))
            db.execute("update state set revision=?",(rev,))
        db.commit()
        return result
    except BaseException:
        db.rollback()
        raise


def context(db,q):
    fields(q,("scope",),("cached","after","audience","viewer"))
    scope=label(q["scope"])
    audience=q.get("audience","player")
    require(audience in ("player","dm"),"invalid projection")
    row=db.execute("select rev from scope_version where scope=?",(scope,)).fetchone()
    version=row[0] if row else 0
    from . import scope as projection, atlas
    viewer=q.get("viewer")
    focused=audience=="dm" or (atlas.presence(db,viewer).get("place")==scope if viewer else state(db)["scene"]==scope)
    location=None
    if focused:
        place=db.execute("SELECT c.body FROM head h JOIN content c USING(id,version) WHERE id=? AND kind='place'",(scope,)).fetchone()
        if place:
            location=json.loads(place[0])["data"]["public_description"]
        elif audience=="dm" or (viewer and atlas.fact(db,viewer,scope,"description")):
            record=db.execute("SELECT body FROM canon WHERE id=? AND kind='place'",(scope,)).fetchone()
            if record:
                location=json.loads(record[0]).get("public_description")
    page=integer(q.get("after",0))
    clause=" and visible=1" if audience=="player" else ""
    data=[dict(r) for r in db.execute("select id,body,source,certainty from observation where scope=?"+clause+" order by rev desc,id limit 5 offset ?",(scope,page))]
    result={"location":location,"observations":data[:4],"next":page+4 if len(data)>4 else None}
    if focused:
        from .features import player_view
        present=player_view(db,scope)   # M8.3: labels and kinds only; durability, protection and seals are DM state
        if present: result["features"]=present
    stamp=projection.token(db,audience,q.get("viewer"),[scope,page,version],result)
    return dict(cache=stamp,**({"unchanged":True} if q.get("cached")==stamp else result))


def lookup(db,id,version=None):
    if version is None:
        row=db.execute("select body from head join content using(id,version) where id=?",(id,)).fetchone()
    else:
        row=db.execute("select body from content where id=? and version=?",(id,version)).fetchone()
    require(row,"unknown entry")
    return json.loads(row[0])
