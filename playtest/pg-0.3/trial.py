"""PG-0.3.1 controlled trials through fresh processes of the packaged M7.2 kit. Never plays the original seed.

Same controls as PG-0.2's trial.py, rewritten for the one-call M7 console so call counts are comparable:
a turn returns its receipt, changed scene and next boundary, so no separate read follows it.
"""
import json
import platform
import sqlite3
import sys
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
import build
from engine import kernel, portable

PC=build.ID
WEEK=7*86400
calls=[]


class Session:
    def __init__(self,kit,root,label):
        self.root,self.kit,self.slot=root,kit,label
        self.stamp=None
        self.guard=None

    def call(self,*args,reject=False,native=False):
        path=self.root/self.slot
        prefix=[self.kit/"pg.py","--slot",path]
        if native:
            prefix=[path/"caldris.py","--db",path/"state.sqlite"]
        before=perf_counter()
        p=subprocess.run([sys.executable,"-B",*prefix,*map(str,args)],cwd=self.root,capture_output=True,text=True)
        ms=round((perf_counter()-before)*1000,3)
        calls.append(dict(slot=self.slot,reader="native" if native else "pg",cmd=args[0],
                          action=args[3] if args[0]=="turn" and not native else None,ms=ms,
                          bytes=len(p.stdout.encode()),status=p.returncode))
        if reject:
            assert p.returncode,(args,p.stdout[-400:])
            out=json.loads(p.stdout) if p.stdout.strip() else json.loads(p.stderr)
            if "stamp" in out:
                self.stamp=out["stamp"]
            return out
        assert not p.returncode,(args,p.stdout[-400:],p.stderr[-500:])
        out=json.loads(p.stdout)
        if "stamp" in out:
            self.stamp=out["stamp"]
        if native and isinstance(out,dict) and (out.get("context") or {}).get("guard"):
            self.guard=out["context"]["guard"]
        return out

    def turn(self,*args,**kw):
        return self.call("turn",str(len(calls)),self.stamp,*args,**kw)

    def batch(self,*actions,**kw):
        return self.turn("batch",kernel.encode(actions),**kw)

    def sql(self,query):
        db=sqlite3.connect((self.root/self.slot/"state.sqlite").as_uri()+"?mode=ro",uri=True)
        try:
            return db.execute(query).fetchall()
        finally:
            db.close()

    def advance_to(self,at):
        current=self.sql("SELECT seconds FROM state")[0][0]
        return self.turn("wait",at-current)

    def settle(self,event,feature,value,reason):
        return self.turn("settle",event,feature,value,reason)


def interaction(kit,root):
    s=Session(kit,root,"turns")
    opening=s.call("start")
    assert {r["id"] for r in opening["context"]["people"]}=={"pg.bram","pg.mara","pg.nell","pg.rowan"}
    assert "receipt" in kernel.encode(s.call("person","mara")["beliefs"])
    assert "receipt" not in kernel.encode(opening["player"])
    result=s.turn("ask","mara","acceptable","Ask for the price of bread")
    assert result["committed"] and result["receipt"]["outcomes"][0]["accepted"]
    quote=s.call("price",1)
    assert quote["quote"]["settled_copper"]==3
    refused=s.turn("buy",1,2,reject=True)
    assert refused["rejected"]=="invalid" and refused["player"]["copper"]==4758
    s.call("price",9,reject=True)
    args=("turn","bread",s.stamp,"buy",1,3)
    result=s.call(*args)
    assert result["player"]["copper"]==4755
    again=s.call(*args)
    assert again["retry"] and again["receipt"]==result["receipt"]
    assert s.call(*args[:-1],4,reject=True)["rejected"]=="invalid"
    assert s.sql("SELECT balance FROM account WHERE id='pg.till'")==[("53",)]
    assert s.sql("SELECT remaining FROM offer")==[("7000000",)]
    old=s.stamp
    s.turn("check","INT","Investigation",0,10,"Controlled check on a disposable copy")
    moved=s.turn("walk","square-inn")
    assert moved["player"]["location"]=="Merewick square"
    assert moved["receipt"]["outcomes"][0]["seconds"]==29117
    assert "pg.mara" not in {p["id"] for p in moved["context"]["people"]}
    s.call("price",1,reject=True)
    s.turn("ask","mara","acceptable","Cannot speak in person from here",reject=True)
    stale=s.call("turn","bad",old,"wait",5,reject=True)
    assert stale["rejected"]=="stale" and stale["readjudicate"] and stale["context"]["presence"]["place"]=="pg.square"
    s.turn("walk","square-inn")
    s.advance_to(35990)
    stop=s.turn("walk","square-inn")
    assert stop["dm_only"]["at"]==36000 and stop["next"]["required"]=="settle_pending"
    assert "warning" not in kernel.encode([stop["player"],stop["receipt"]])
    assert [r["id"] for r in stop["context"]["pending"]]==["world/event/pg.warning"]  # DM-only context
    blocked=s.turn("wait",1,reject=True)
    assert blocked["rejected"]=="invalid" and blocked["next"]["required"]=="settle_pending"
    assert s.call("where","rowan")["elapsed"]==10
    receipt=s.call("save","pending.zip")
    s.slot="recovery"
    restored=s.call("restore",root/"pending.zip",receipt["sha256"])
    assert restored["stamp"]!=stop["stamp"] and restored["player"]==stop["player"]
    assert s.call(*args)["receipt"]==result["receipt"]
    stale=s.call("turn","stale",stop["stamp"],"settle","warning","notice","posted","old guard",reject=True)
    assert "unknown stamp" in stale["error"]
    settle=("turn","post",s.stamp,"settle","warning","notice","posted","Edda available at board")
    result=s.call(*settle)
    assert s.call(*settle)["retry"]
    assert not result["player"]["journal"] and result["next"]["required"] is None
    s.turn("resume",1,"continue","Proceed on the public lane")
    arrived=s.turn("wait",307)
    assert arrived["player"]["time"]=="10:05:07"
    assert s.call("event","square")["features"][0]["value"]=="posted"
    seen=s.batch(dict(op="journal_entry",viewer=PC,id="pg.square",observed="A warning is on the board.",basis="Read the posted notice"))
    assert len(seen["player"]["journal"])==1
    status=s.call("verify",native=True)
    assert status["save_uid"]==receipt["resume"]["save_uid"]
    return dict(start=opening["player"],stopped=stop["player"],after=seen["player"],restore_preserves_identity=True,
                purchase_replayed_once=True,stale_returns_fresh_context=True,posted_after_restore=True)


def conversation(kit,root):
    """Separate opt-in control through the bundled native M7 CLI (look and turn)."""
    s=Session(kit,root,"talk")
    s.call("start")
    here=s.call("look",kernel.encode(dict(viewer=PC)),native=True)
    assert "pg.bram" in {n["id"] for n in here["context"]["people"]}
    story="pg.q-punch"
    assert s.call("dm-world",kernel.encode(dict(key=story)),native=True)["progress"]["status"]=="dormant"
    def commit(key,*actions,dm=True):
        out=s.call("turn",kernel.encode(dict(id=key,guard=s.guard,actions=list(actions),viewer=PC,adjudicate=dm)),native=True)
        assert out["committed"]
        return out
    ask=dict(op="social_request",actor=PC,target="pg.bram",feasibility="acceptable",
             reason="Rowan asks what work the smith needs done, without accusing anyone.",public=True)
    assert commit("question",ask)["receipt"]["outcomes"][0]["accepted"]
    observed="The smith asked for help getting a borrowed tool back."
    mem=dict(participants=["pg.bram",PC],fact=observed,certainty="firsthand",source="Direct conversation",
             significance="An open request",consequences="No agreement yet",confidential=False)
    answer=commit("answer",dict(op="remember",observer="pg.bram",event="asked",memory=mem),
                  dict(op="story",id=story,transition="discover",basis=observed),
                  dict(op="journal_entry",viewer=PC,id=story,observed=observed,basis="Heard the request"))
    assert answer["context"]["journal"][0]["observed"]==observed
    commit("choose",dict(op="story",id=story,transition="accept",participates=True,
                         basis="Simulated player explicitly volunteers"))
    commit("elapsed",dict(op="advance",seconds=60),dm=False)
    saved=s.call("save","talk.zip")
    s.slot="talk-restored"
    resumed=s.call("restore",root/"talk.zip",saved["sha256"])
    assert resumed["player"]["time"]=="08:01:00"
    assert s.call("dm-social",kernel.encode(dict(observer="pg.bram",event="asked")),native=True)["memory"]==mem
    assert s.call("event","q-punch")["progress"]["status"]=="active"
    return dict(states=["dormant","discovered","active"],explicit_consent=True,memory_restored=True)


def practice(kit,root):
    s=Session(kit,root,"practice")
    s.call("start")
    partner="pg.practice"
    doc=build.draft("practice","inn",dict(name="Practice partner",age=30,occupation="Training",background="Consenting adult in a separate test"))
    edited=s.batch(dict(op="edit_draft",actor=partner,changes=doc))
    s.batch(dict(op="confirm_draft",actor=partner,draft_revision=edited["receipt"]["revision"],confirm=True))
    terms=dict(dr=0,penetration=0,susceptibility="ordinary",wound="acute",lethal=False,injury_dc=15,binary="threshold")
    hurt=s.batch(dict(op="trauma",actor=partner,target=PC,reason="Synthetic acute injury control",category="traumatic",
                      count=0,sides=4,flat=4,harm=terms,public=True))
    assert hurt["player"]["resources"]["hp"]==20
    assert s.call("quote","mend",0)["quote"]["price_mp"]==1
    mended=s.turn("mend","rowan","touch-confirmed")
    mend=mended["receipt"]["outcomes"][0]
    assert mend["healed"]>0 and mend["payment"]["mp"]==1 and not s.call("sheet").get("wounds")
    battle=s.batch(dict(op="start_battle",actors=[PC,partner],public=True))["receipt"]["outcomes"][0]
    if battle["order"][0]!=PC:
        s.batch(dict(op="end_turn",actor=partner,public=True))
    assert s.call("quote","dart",3)["quote"]["price_mp"]==1
    dart=dict(op="cast",actor=PC,target=partner,distance_m=3,spell=build.pin("radiance.sun_dart"),public=True,
              requirements=["somatic","mental","authored target and limitations satisfied"],vitality=False,harm=terms)
    cast=s.batch(dart)
    result=cast["receipt"]["outcomes"][0]
    assert result["payment"]["mp"]==1 and cast["player"]["resources"]["mp"]==14
    s.batch(dict(op="end_battle",actor=PC,public=True,resolution="truce",reason="Mutual practice stop"))
    s.call("verify")
    return dict(initiative=battle,mend=mend,dart=result)


def week(kit,root):
    s=Session(kit,root,"events")
    s.call("start")
    end=28800+WEEK
    s.batch(dict(op="trigger_milestone",id="pg.salvage-attempt",basis="premature"),reject=True)
    def due(key,at):
        stop=s.advance_to(end)
        assert stop["dm_only"]["body"]["id"]=="pg."+key and stop["dm_only"]["at"]==at
        assert stop["next"]["required"]=="settle_pending"
        assert key not in kernel.encode([stop["receipt"],stop["player"]])
    due("warning",36000)
    s.settle("warning","notice","posted","Available and not superseded")
    due("inspect",39600)
    s.settle("inspect","inspection","assigned","Available for inspection")
    s.batch(dict(op="travel",actor="pg.jory",route="pg.r-square-forest",mode="walk",background=True))
    due("records",43200)
    assert s.call("where","jory")["place"]=="pg.forest"
    for who in ("bram","mara"):
        assert s.call("where",who)["place"]=="pg.inn"
    s.settle("records","comparison","deferred","No evidence of mutual consent in this control")
    due("salvage-approach",64800)
    s.settle("salvage-approach","approach","intended","Silas is available")
    for route in ("square-forest","forest-ruin"):
        s.batch(dict(op="travel",actor="pg.silas",route="pg.r-"+route,mode="walk"))
    assert s.call("where","silas")["place"]=="pg.ruin"
    stop=s.batch(dict(op="trigger_milestone",id="pg.salvage-attempt",basis="Arrival confirmed"))
    assert stop["dm_only"]["at"]>64800
    s.settle("salvage-attempt","salvage","deferred","Custody unresolved. No removal.")
    due("review",118800)
    assert s.sql("SELECT at,amount,periods FROM posting WHERE source='pg.wage'")==[(115200,"50",1)]
    assert s.sql("SELECT id,balance FROM account ORDER BY id")==[("pg.pay","50"),("pg.till","0")]
    s.settle("review","review","deferred","No established grounds for access change")
    due("order",129600)
    s.settle("order","order","deferred","No verified access to the tool")
    due("donations",151200)
    s.settle("donations","donations","unverified","No verified stock")
    final=s.advance_to(end)
    assert final["session"]["seconds"]==end and final["next"]["required"] is None
    rows=s.sql("SELECT id,at,settled,status FROM occurrence ORDER BY at")
    assert len(rows)==8 and all(at==settled and status=="settled" for _,at,settled,status in rows)
    assert s.sql("SELECT count(*) FROM arc WHERE status='dormant'")==[(3,)]
    return dict(occurrences=rows,paid_once_at=115200,wage_copper=50,elapsed=WEEK,voluntary_quests_accepted=0)


def quiet(root):
    dbfile=root/"quiet.sqlite"
    build.setup(dbfile,quiet=True)
    g=build.run(dbfile,"look",{})["context"]["guard"]
    start=perf_counter()
    out=build.run(dbfile,"turn",dict(id="quiet",guard=g,actions=[dict(op="advance",seconds=WEEK)]))
    elapsed=(perf_counter()-start)*1000
    assert out["committed"] and out["receipt"]["outcomes"][0]["seconds"]==28800+WEEK
    build.run(dbfile,"verify")
    return dict(elapsed=WEEK,cold_commit_ms=round(elapsed,3),calls=1,events=0)


def trial(kit):
    calls.clear()
    report=dict(python=platform.python_version(),sqlite=sqlite3.sqlite_version,host=platform.platform(),
                seed_sha256=portable.sha((kit/"seed.zip").read_bytes()))
    with TemporaryDirectory() as tmp:
        root=Path(tmp)
        for fn in (interaction,conversation,practice,week):
            begin=len(calls)
            report[fn.__name__]=fn(kit,root)
            subset=calls[begin:]
            report[fn.__name__].update(calls=len(subset),cold_ms=round(sum(c["ms"] for c in subset),3),
                                       turns=sum(1 for c in subset if c["cmd"]=="turn"))
        report["quiet"]=quiet(root)
    report["processes"]=calls
    return report


if __name__=="__main__":
    print(json.dumps(trial(Path(sys.argv[1]).resolve()),indent=2))
