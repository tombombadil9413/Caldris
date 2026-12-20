"""Disposable Merewick DM console. Uses schema 8, never writes character documents."""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE/"reader" if (HERE/"reader").is_dir() else HERE.parents[1]))
from engine import atlas,characters,commerce,encounter,kernel,portable,scope,social,stories,world
from engine.resolution import require

PC="pg.rowan"
PINS={"mend":"radiance.mend","dart":"radiance.sun_dart"}


def check_save(db):
    require(kernel.state(db)["mode"]=="synthetic" and db.execute(
        "SELECT 1 FROM edition WHERE world='proving-grounds' AND revision=1").fetchone(),"Merewick test saves only")
    if (HERE/"creation.json").exists():
        require(scope.manifest(db,1)["manifest"]==json.loads((HERE/"creation.json").read_text())["launch"]["manifest"],
                "unexpected baseline")


def restore(source,target):
    receipt=json.loads(source.with_suffix(".receipt.json").read_text())
    require(portable.sha(source.read_bytes())==receipt["sha256"],"archive checksum mismatch")
    manifest=portable.restore(source,target)
    require(manifest["schema"]==8,"schema 8 required")
    db=kernel.connect(target/"state.sqlite")
    try:
        check_save(db)
        require(kernel.state(db)==receipt["resume"],"wrong resume identity")
    finally:
        db.close()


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


def summary(db):
    result=dict(player=player(db),stamp=scope.digest(scope.guard(db)),revision=kernel.state(db)["revision"])
    row=db.execute("SELECT * FROM pending ORDER BY at,id LIMIT 1").fetchone()
    if row:
        result["dm_only"]=dict(row)
        result["dm_only"]["body"]=json.loads(row["body"])
    return result


def bread(n,lot):
    return dict(actor=PC,buyer=PC,seller="pg.mara",lines=[dict(offer="pg.loaf",lot="item.bread",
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
        count,price=args
        return [dict(op="trade",**bread(count,"loaf."+key),accepted_copper=int(price),public=True)]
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


def turn(db,key,stamp,verb,*args):
    # An exact retry must still use the original request guard after a restore.
    aid="play."+key
    prior=db.execute("SELECT request FROM transaction_log WHERE id=?",(aid,)).fetchone()
    g=json.loads(prior[0])["guard"] if prior else scope.guard(db)
    require(stamp==scope.digest(g),"stale preview, read again")
    actions=action(db,verb,args,key,g)
    if not prior:
        for a in actions:
            if a["op"]=="trigger_milestone" and a["id"]=="pg.salvage-attempt":
                require(len(actions)==1 and atlas.presence(db,"pg.silas").get("place")=="pg.ruin" and
                        db.execute("""SELECT 1 FROM occurrence WHERE id='pg.salvage-approach'
                                      AND status='settled'""").fetchone(),"arrival and approach required")
    q=dict(id=aid,expected_revision=g["revision"],guard=g,actions=actions)
    dm=any(a["op"] in kernel.dm_actions() or a["op"]=="character_check" and "context" in a for a in actions)
    result=kernel.transact(db,q,dm=dm)
    return dict(receipt=result,replayed=bool(prior),**summary(db))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--slot",type=Path,default=Path("run"))
    p.add_argument("command",choices=["start","restore","save","view","dm","sheet","quote","price","turn","person","where","event","verify"])
    p.add_argument("args",nargs="*")
    opts=p.parse_args()
    cmd,args=opts.command,opts.args
    if cmd in ("start","restore"):
        if cmd=="start":
            require(not args,"start takes no arguments")
            source=HERE/"seed.zip"
        else:
            name,=args
            source=Path(name)
        restore(source,opts.slot)
        cmd="view"
    db=kernel.connect(opts.slot/"state.sqlite")
    try:
        check_save(db)
        if cmd=="turn":
            return turn(db,*args)
        if cmd=="save":
            name,=args
            return portable.export(db,Path(name))
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        if cmd=="view":
            return summary(db)
        if cmd=="dm":
            return dict(stamp=scope.digest(scope.guard(db)),context=scope.context(db,PC))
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
        if cmd=="price":
            quote=commerce.market_quote(db,bread(args[0],"preview"))
        else:
            quote=encounter.cast_quote(db,spell(db,*args))
        return dict(stamp=scope.digest(scope.guard(db)),quote=quote)
    finally:
        db.close()


if __name__=="__main__":
    try:
        print(kernel.encode(main()))
    except (KeyError,IndexError,TypeError,ValueError,OSError,sqlite3.Error) as exc:
        print(kernel.encode(dict(error=str(exc))),file=sys.stderr)
        sys.exit(1)
