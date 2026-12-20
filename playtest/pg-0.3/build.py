"""PG-0.3.1: build the PG-0.2 Merewick fixture on the M7.2 runtime, exclusively through native authoring and action APIs."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT))
from engine import kernel, portable, characters, atlas
from engine.resolution import ATTRIBUTES

SOURCE=ROOT/"checkpoint/Caldris-6.0-master-M7.2-staging.zip"
PLACES=dict(mara="inn",nell="inn",bram="inn",linet="chapel",edda="square",jory="square",
            silas="square",tovin="ruin")
# A private task means adjudicate the intention now. It never executes narrative prose.
EVENTS=[
    ("warning",36000,"edda","square","Consider posting the warning"),
    ("inspect",39600,"jory","square","Assess availability for inspection"),
    ("records",43200,"mara","inn","Check willingness and actual presence before comparing accounts"),
    ("salvage-approach",64800,"silas","square","Check freedom and opportunity to depart"),
    ("salvage-attempt",64800,"silas","ruin","After arrival only, adjudicate access and intentions"),
    ("review",118800,"edda","ruin","Review available evidence and lawful access"),
    ("order",129600,"bram","smithy","Check actual tools and materials"),
    ("donations",151200,"linet","chapel","Check actual donations")]
SPELLS=["radiance.mend","radiance.sun_dart"]
GEAR=["armor.clothing","weapon.quarterstaff","item.waterskin_full","item.linen_bandage_roll","item.hardtack_ration","item.bread"]
ID="pg.rowan"


def pin(key):
    return dict(id=key,version=1)


def run(db,cmd,*args,reader=ROOT):
    args=[kernel.encode(v) if isinstance(v,(dict,list)) else str(v) for v in args]
    result=subprocess.run([sys.executable,"-B",str(reader/"caldris.py"),"--db",str(db),cmd,*args],
                          capture_output=True,text=True)
    if result.returncode:
        raise RuntimeError(f"{cmd} failed: {result.stdout[-500:]} {result.stderr[-600:]}")
    return json.loads(result.stdout)


def edition(quiet):
    x=json.loads((HERE/"world.draft.json").read_text())
    x.update(stage="reviewed",review=dict(
        authorship=dict(by="ChatGPT",notes="Merewick draft 29e7df9 and event handoff bb08bb5"),
        critical=dict(by="ChatGPT",notes="Synthetic conversion approved in 586357f. Test setting only.")))
    x["calendar"][0].update(anchor=dict(year=1,month=1,day=1,second=0,weekday=1),
                            weekdays=["Trial "+str(i) for i in range(1,8)])
    for story in x["quest"]:
        story["review"]=dict(authorship=dict(by="ChatGPT",notes="Synthetic source 29e7df9, "+story["id"]),
                             critical=dict(by="Codex",notes="Checked independent activation, alternative outcomes and mechanical limits. Test fixture only."))
    if not quiet:
        for key,at,who,place,task in EVENTS:
            conditional=key=="salvage-attempt"
            x["milestone"].append(dict(**pin("pg."+key),name=task,subject="pg."+who,scope="pg."+place,at=at,
                trigger="conditional" if conditional else "absolute",condition=task,development=task,
                consequences="Private adjudication required under DM-HANDOFF.md",effect=dict(kind="private"),
                after=["pg.salvage-approach"] if conditional else []))
    return x


def catalogue(src,pack):
    docs={}
    def include(key):
        if key in docs:
            return
        r=kernel.lookup(src,key,1)
        for ref in r["dependencies"]:
            assert ref["version"]==1
            include(ref["id"])
        docs[key]=r
    for key in GEAR+SPELLS:
        include(key)
    # Keep the actual ancestry staged. This fixture makes no trait claims.
    fixture=dict(tags=["synthetic"],dependencies=[])
    human=dict(**pin("pg.human"),**fixture,name="Human (test profile)",kind="ancestry",
               data=dict(traits=[],requirements=[],costs=[],effects=[],conditions=[],test_cases=[],
                         activation="None",duration="None",scaling="None",rounding="None",stacking="None",limits="No mechanical ancestry traits in this isolated playtest"))
    origin=dict(**pin("pg.origin"),**fixture,name="Merewick test origin",kind="origin",
        data=dict(places=[pin(p["id"]) for p in pack["place"]],ancestries=[pin("pg.human")],
                  gear=list(map(pin,GEAR)),spells=list(map(pin,SPELLS)),innate_minors=[]))
    return [*docs.values(),human,origin]


def draft(who,place,source=None):
    hero=who=="rowan"
    profile=dict.fromkeys(characters.PROFILE,"Unspecified")
    if hero:
        profile.update(name="Rowan Vale",age=25,background="Former river-caravan attendant",
                       occupation="Visiting worker",ambitions="Find paid work",circumstances="Visitor in the common room")
    else:
        profile.update({k:source[k] for k in ("age","name","occupation","background")})
    items={"armor.clothing":1}
    if hero:
        items.update({"weapon.quarterstaff":1,"item.waterskin_full":1,"item.linen_bandage_roll":2,"item.hardtack_ration":2})
    if who=="mara":
        items["item.bread"]=8
    stats=dict.fromkeys(ATTRIBUTES,0)
    if hero:
        stats.update(INT=1,SPI=1)
    return dict(profile=profile,origin=pin("pg.origin"),ancestry=pin("pg.human"),place=pin("pg."+place),
                relationships=[],level=1,stats=stats,aptitude="Kindled" if hero else "Unkindled",
                affinities=["Radiance"] if hero else [],perks=[],spells=list(map(pin,SPELLS)) if hero else [],
                gear=[dict(entry=pin(k),count=v) for k,v in items.items()],
                skill_ranks=dict(Medicine=2,Radiance=1,Lore=1,Investigation=1,Swimming=1,Polearms=1) if hero else {})


def setup(path,quiet=False):
    pack=edition(quiet)
    run(path,"init-fixture")
    run(path,"world-check","@"+str(HERE/"world.draft.json"))
    with TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        # The catalogue source is the verified M7.2 staging checkpoint, restored against its published receipt.
        portable.verified_restore(SOURCE,tmp/"source",json.loads(SOURCE.with_suffix(".receipt.json").read_text()))
        src=kernel.connect(tmp/"source/state.sqlite")
        try:
            docs=catalogue(src,pack)
        finally:
            src.close()
        envelope=dict(pack=pack,catalogue=docs,expected=run(path,"dm-guard",{}))
        (tmp/"import.json").write_text(kernel.encode(envelope))
        run(path,"world-import","@"+str(tmp/"import.json"))
    launch=run(path,"dm-manifest",dict(edition=1))
    launch.pop("rules")
    readiness=run(path,"world-ready",dict(**launch,origins=[pin("pg.origin")],review=pack["review"]))
    assert readiness["ready"] and not readiness["campaign_active"]

    def commit(*actions,dm=False):
        g=run(path,"dm-guard",{})
        return run(path,"adjudicate" if dm else "transact",dict(id="seed-"+str(g["revision"]),
                   expected_revision=g["revision"],guard=g,actions=list(actions)))

    people={n["id"]:n for n in pack["npc"]}
    positions={"rowan":"inn",**PLACES}
    edits=[dict(op="edit_draft",actor="pg."+who,changes=draft(who,place,people.get("pg."+who)))
           for who,place in positions.items()]
    revision=commit(*edits)["revision"]
    preview=run(path,"draft-view",ID)
    assert preview["confirmable"],preview.get("invalid")
    commit(*(dict(op="confirm_draft",actor=a["actor"],draft_revision=revision,confirm=True) for a in edits))
    commit(*(dict(op="move_item",actor=a["actor"],lot="armor.clothing",count=1,location="torso",public=False)
             for a in edits))
    commit(*(dict(op="introduce",id=k,sheet=k) for k in people),
           dict(op="persona",id=ID,sheet=ID,profile=dict(name="Rowan Vale")),
           dict(op="open_account",id="pg.till",owner="pg.mara",kind="business",region="pg.vale",policy="Inn receipts and wages"),
           dict(op="open_account",id="pg.pay",owner="pg.nell",kind="personal",region="pg.vale",policy="Wages"),
           dict(op="open_offer",id="pg.loaf",merchant="pg.mara",entry=pin("item.bread"),side="ask",account="pg.till",
                quality="standard",channel="retail",availability=100,conditions=100,modifier=100,limit=dict(count=8),
                reason="Ordinary retail at reference price"),dm=True)
    commit(dict(op="deposit",actor="pg.mara",account="pg.till",amount=50))
    if not quiet:
        commit(dict(op="contract",id="pg.wage",debit="pg.till",credit="pg.pay",amount=50,category="wages",
                    due=115200,interval=0,periods=1,consequence="Record outstanding wage if unpaid"),dm=True)
    commit(dict(op="advance",seconds=28800))
    run(path,"verify")
    db=kernel.connect(path)
    try:
        state=kernel.state(db)
        assert state["mode"]=="synthetic" and state["seconds"]==28800
        assert all(atlas.presence(db,"pg."+who)["place"]=="pg."+place for who,place in positions.items())
        assert not db.execute("SELECT 1 FROM pending").fetchone()
        assert db.execute("SELECT count(*) FROM arc WHERE status='dormant'").fetchone()[0]==3
        assert db.execute("SELECT count(*) FROM scheduled WHERE resolved=0").fetchone()[0]==(0 if quiet else 8)
        return dict(state=state,launch=launch,profile=preview["review"],catalogue=[r["id"] for r in docs])
    finally:
        db.close()


def build(out):
    out.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory() as tmp:
        db=Path(tmp)/"seed.sqlite"
        proof=setup(db)
        sheet=run(db,"sheet",ID)
        (out/"rowan.json").write_text(json.dumps(sheet,indent=2)+"\n")
        receipt=run(db,"export",out/"seed.zip")
        run(db,"restore",out/"seed.zip",Path(tmp)/"fresh")
        reader=Path(tmp)/"fresh"
        assert run(reader/"state.sqlite","verify",reader=reader)==proof["state"]
        assert run(reader/"state.sqlite","sheet",ID,reader=reader)==sheet
        proof["sha256"]=receipt["sha256"]
        (out/"creation.json").write_text(json.dumps(proof,indent=2)+"\n")


if __name__=="__main__":
    build(Path(sys.argv[1]).resolve())
