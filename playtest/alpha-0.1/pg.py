"""Controlled alpha A0.1 Merewick DM console on the M8 production runtime and the M7 host adapter. Disposable, synthetic, schema 8.

Every read is one call (look) and every turn is one call (turn), which returns the receipt, the changed
scoped context and the next boundary. All rules, dice, costs, time and persistence stay in the engine.
"""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE/"reader" if (HERE/"reader").is_dir() else HERE.parents[1]))
from engine import atlas,characters,commerce,encounter,host,kernel,portable,scope,social,stories,views,world
from engine.resolution import require

ROWAN="pg.rowan"
PC=ROWAN   # the slot's player character: Rowan, or the character created natively in this slot (see create)
PINS={"mend":"radiance.mend","dart":"radiance.sun_dart"}
HEX=set("0123456789abcdef")


def check_save(db):
    require(kernel.state(db)["mode"]=="synthetic" and db.execute(
        "SELECT 1 FROM edition WHERE world='proving-grounds' AND revision=1").fetchone(),"Merewick test saves only")
    if (HERE/"creation.json").exists():
        require(scope.manifest(db,1)["manifest"]==json.loads((HERE/"creation.json").read_text())["launch"]["manifest"],
                "unexpected baseline")


def trusted(value):
    """A 64-hex digest the player recorded, or @receipt.json (weaker: same channel as the archive)."""
    if value.startswith("@"):
        return json.loads(Path(value[1:]).read_text())
    require(len(value)==64 and set(value)<=HEX,"restore needs the save's SHA-256 or @receipt.json")
    return value


def restore(source,target,digest):
    out=portable.verified_restore(source,target,digest)
    require(out["schema"]==8 and not out["legacy"],"alpha A0.1 saves use the fingerprinted M8 runtime")
    db=kernel.connect(target/"state.sqlite")
    try:
        check_save(db)
    finally:
        db.close()
    return out


def player(db):
    sheet=characters.load(db,PC)
    p=atlas.presence(db,PC)
    if p["kind"]=="place":
        where=world.item(db,p["place"],"place")["name"]
    else:
        where="Travelling" if p["status"]=="moving" else "Journey interrupted"
    clock=atlas.calendar(db,"pg.clock")
    h,rem=divmod(clock["seconds"],3600)
    return dict(name=sheet["profile"]["name"],location=where,day=clock["day"],
                time=f"{h:02}:{rem//60:02}:{rem%60:02}",resources=sheet["resources"],
                copper=sheet["copper"],journal=stories.journal(db,PC,limit=5))


def issue(slot,guard):
    """Keep each issued guard so a short stamp can stand for it. The engine still checks the guard itself."""
    stamp=scope.digest(guard)
    store=slot/"guards"
    store.mkdir(exist_ok=True)
    (store/stamp).write_text(kernel.encode(guard))
    return stamp


def recall(slot,stamp):
    require(len(stamp)==64 and set(stamp)<=HEX,"stamp required")
    path=slot/"guards"/stamp
    require(path.exists(),"unknown stamp in this slot, call look")
    return json.loads(path.read_text())


def cache_token(slot):
    path=slot/"scene-cache"
    return path.read_text() if path.exists() else None


def remember_cache(slot,result):
    ctx=result.get("context") or {}
    if ctx.get("cache"):
        (slot/"scene-cache").write_text(ctx["cache"])


def private(db):
    row=db.execute("SELECT * FROM pending ORDER BY at,id LIMIT 1").fetchone()
    if row:
        out=dict(row)
        out["body"]=json.loads(row["body"])
        return out


def framed(db,slot,result):
    """Add the player projection, a stamp for the returned guard and the first private barrier's detail."""
    remember_cache(slot,result)
    guard=(result.get("context") or {}).get("guard") or result.get("guard")
    if guard is None:
        guard=scope.guard(db)
    result["stamp"]=issue(slot,guard)
    try:
        result["player"]=player(db)
    except Exception as exc:  # Never hide a commit behind a projection failure.
        result["player"]=None
        result["player_error"]=str(exc) or type(exc).__name__
    barrier=private(db)
    if barrier:
        result["dm_only"]=barrier
    return result


def goods(db,item,n,lot):
    """item is an offer name: loaf, or the part after pg.sell- (dagger, herbal-poultice, linen ...)."""
    offer="pg.loaf" if item=="loaf" else "pg.sell-"+item
    row=db.execute("SELECT merchant,item FROM offer WHERE id=?",(offer,)).fetchone()
    require(row,"unknown offer, see COMMANDS.md")
    return dict(actor=PC,buyer=PC,seller=row["merchant"],lines=[dict(offer=offer,lot=row["item"],
                count=int(n),new_lot=lot)])


def spell(db,name,metres):
    key=PINS[name]
    data=kernel.lookup(db,key,1)["data"]
    return dict(actor=PC,spell=dict(id=key,version=1),distance_m=int(metres),
                requirements=data["program"]["requirements"])


def action(db,verb,args,key,g):
    if verb=="walk":
        route,=args
        return [dict(op="travel",actor=PC,route="pg.r-"+route,mode="walk")]
    if verb=="wait":
        seconds,=args
        return [dict(op="advance",seconds=int(seconds))]
    if verb=="buy":
        if len(args)==2:   # PG-0.3 form: bread
            args=("loaf",*args)
        item,count,price=args
        return [dict(op="trade",**goods(db,item,count,item+"."+key),accepted_copper=int(price),public=True)]
    if verb=="rest":
        seconds,=args
        return [dict(op="rest",actor=PC,seconds=int(seconds),safe=True)]
    if verb=="persuade":
        target,skill,dc,modifier,stakes,reason=args
        return [dict(op="social_request",actor=PC,target="pg."+target,feasibility="negotiable",reason=reason,
                     check=dict(skill=skill,dc=int(dc),modifier=int(modifier),stakes=stakes),public=True)]
    if verb=="mend":
        target,confirmation=args
        require(confirmation=="touch-confirmed","confirm touch, target eligibility and casting requirements")
        return [dict(op="cast",**spell(db,"mend",0),target="pg."+target,vitality=False,public=True)]
    if verb=="check":
        stat,skill,modifier,dc,stakes=args
        return [dict(op="character_check",actor=PC,attribute=stat,skill=skill,modifier=int(modifier),
                     dc=int(dc),stakes=stakes,public=True)]
    if verb=="ask":
        target,feasibility,reason=args
        return [dict(op="social_request",actor=PC,target="pg."+target,feasibility=feasibility,
                     reason=reason,public=True)]
    if verb=="settle":
        event,feature,value,basis=args
        return [dict(op="settle_pending",id="world/event/pg."+event,guard=g,basis=basis,
                     effect=dict(feature=feature,value=value))]
    if verb=="resume":
        generation,direction,basis=args
        require(direction in ("continue","return"),"choose continue or return")
        return [dict(op="resume_travel",actor=PC,generation=int(generation),returning=direction=="return",basis=basis)]
    if verb=="batch":
        payload,=args
        actions=json.loads(payload)
        require(isinstance(actions,list) and all(isinstance(a,dict) for a in actions),"action list required")
        require(all(a["op"] not in ("settle_pending","locate_fixture","fixture_modifier") for a in actions),
                "use the guarded settlement command or a supported native action")
        return actions
    raise ValueError("unknown command, see COMMANDS.md")


def create(db,slot,ident,path):
    """Native creation in this slot: edit_draft then confirm_draft, through the same guarded host turn."""
    global PC
    require(ident.startswith("pg.") and ident!=ROWAN and not (slot/"pc").exists(),"one new pg.* character per slot")
    changes=json.loads(Path(path).read_text())
    g=scope.guard(db)
    attempt=db.execute("SELECT count(*) FROM transaction_log WHERE id LIKE ?",("create."+ident+"%",)).fetchone()[0]
    edited=host.turn(db,dict(id=f"create.{ident}.{attempt}",guard=g,actions=[dict(op="edit_draft",actor=ident,changes=changes)]))
    if not edited.get("committed"):
        return edited
    preview=characters.draft_view(db,ident)
    if not preview["confirmable"]:
        return dict(committed=False,draft=preview,choices=characters.creator_choices(db,ident))
    done=host.turn(db,dict(id="confirm."+ident,guard=scope.guard(db),actions=[dict(op="confirm_draft",actor=ident,
                   draft_revision=edited["receipt"]["revision"],confirm=True)]))
    if done.get("committed"):
        (slot/"pc").write_text(ident)
        PC=ident
    return framed(db,slot,done)


def turn(db,slot,key,stamp,verb,*args):
    aid="play."+key
    prior=db.execute("SELECT request FROM transaction_log WHERE id=?",(aid,)).fetchone()
    # An exact retry, even after a restore, re-sends the original request and guard.
    g=json.loads(prior[0])["guard"] if prior else recall(slot,stamp)
    require(stamp==scope.digest(g),"retry must repeat the original stamp")
    actions=action(db,verb,args,key,g)
    if not prior:
        for a in actions:
            if a["op"]=="trigger_milestone" and a["id"]=="pg.salvage-attempt":
                require(len(actions)==1 and atlas.presence(db,"pg.silas").get("place")=="pg.ruin" and
                        db.execute("""SELECT 1 FROM occurrence WHERE id='pg.salvage-approach'
                                      AND status='settled'""").fetchone(),"arrival and approach required")
    dm=any(a["op"] in kernel.dm_actions() or a["op"]=="character_check" and "context" in a for a in actions)
    q=dict(id=aid,guard=g,actions=actions,viewer=PC,adjudicate=dm)
    if cache_token(slot):
        q["cached"]=cache_token(slot)  # An unchanged scene comes back as {"unchanged": true}; reuse the last one.
    result=host.turn(db,q)
    return framed(db,slot,result)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--slot",type=Path,default=Path("run"))
    p.add_argument("--text",action="store_true",help="print a player view's plain-text fallback")
    p.add_argument("command",choices=["start","restore","look","turn","save","show","views","sheet",
                                      "price","quote","person","where","event","verify","choices","create"])
    p.add_argument("args",nargs="*")
    opts=p.parse_args()
    cmd,args,slot=opts.command,opts.args,opts.slot
    if cmd=="views":
        return views.catalogue()
    opened=None
    if cmd in ("start","restore"):
        if cmd=="start":
            require(not args,"start takes no arguments")
            receipt=json.loads((HERE/"seed.receipt.json").read_text())
            opened=restore(HERE/"seed.zip",slot,receipt["sha256"])
        else:
            name,digest=args
            opened=restore(Path(name),slot,trusted(digest))
        cmd="look"
    global PC
    if (slot/"pc").exists():
        PC=(slot/"pc").read_text().strip()
    db=kernel.connect(slot/"state.sqlite")
    try:
        check_save(db)
        if cmd=="create":
            return create(db,slot,*args)
        if cmd=="turn":
            require(len(args)>=3,"turn KEY STAMP VERB ...")
            return turn(db,slot,*args)
        if cmd=="save":
            name,=args
            return portable.export(db,Path(name))
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        if cmd=="look":
            out=framed(db,slot,host.look(db,dict(viewer=PC)))
            if opened:
                out["verified"]=opened
            return out
        if cmd=="show":
            name,*extra=args
            if extra:
                given=json.loads(extra[0])
            elif name=="map":  # Every Merewick feature is offered; the view discloses only what Rowan knows.
                given=dict(layer="pg.map",items=[r[0] for r in db.execute(
                    "SELECT id FROM canon WHERE kind IN ('place','region','route') AND id LIKE 'pg.%' ORDER BY id")])
            elif name=="calendar":
                given=dict(calendar="pg.clock")
            else:
                given={}
            out=views.view(db,dict(view=name,viewer=PC,args=given))
            return out["text"] if opts.text else out
        if cmd=="sheet":
            return characters.sheet(db,PC)
        if cmd=="verify":
            return portable.validate(db)
        if cmd=="where":
            return atlas.presence(db,"pg."+args[0])
        if cmd=="person":
            return social.dm_context(db,dict(observer="pg."+args[0]))
        if cmd=="event":
            return stories.context(db,"pg."+args[0])
        if cmd=="choices":
            ident,=args
            return characters.creator_choices(db,ident)
        if cmd=="price":
            if len(args)==1:
                args=("loaf",*args)
            quote=commerce.market_quote(db,goods(db,args[0],args[1],"preview"))
        else:
            quote=encounter.cast_quote(db,spell(db,*args))
        return dict(stamp=issue(slot,scope.guard(db)),quote=quote)
    finally:
        db.close()


if __name__=="__main__":
    try:
        out=main()
        print(out if isinstance(out,str) else kernel.encode(out))
        sys.exit(0 if not (isinstance(out,dict) and out.get("committed") is False) else 1)
    except (KeyError,IndexError,TypeError,ValueError,OSError,sqlite3.Error) as exc:
        print(kernel.encode(dict(error=str(exc))),file=sys.stderr)
        sys.exit(1)
