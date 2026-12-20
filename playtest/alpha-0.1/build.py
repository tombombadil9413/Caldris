"""Controlled alpha A0.1: the Proving Grounds Merewick fixture on the M8 production runtime, built exclusively through
native authoring and action APIs. Synthetic and disposable; no campaign activation.

The catalogue rows come from the verified M7.2 staging checkpoint (the same rows the M8 ledger pins). Only rows the M8
ledger credits as executable as a whole are offered: tested perks, tier-1 spells with no blocked facet, and the named
creatures. Everything else stays out of the kit and is listed as a limitation in AVAILABILITY.md."""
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
import copy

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
LEDGER=json.loads((ROOT/"review/m8/ledger.json").read_text())
ROWAN_SPELLS=["radiance.mend","radiance.sun_dart"]
# Creation offers only spells the ledger credits as tested or reviewed, up to tier 3 (the creator's own limit; it also
# applies the INT gate), with no blocked facet.
SPELLS=sorted(e["id"] for e in LEDGER if e["kind"]=="spell" and e["status"] in ("tested","ready")
              and e["tier"]<=3 and not e.get("blocked"))
# Whole perks only: the engine itself refuses any perk whose status is not complete (characters.validate).
PERKS=sorted(e["id"] for e in LEDGER if e["kind"]=="perk" and e["status"]=="tested")
GEAR=["armor.clothing","weapon.quarterstaff","item.waterskin_full","item.linen_bandage_roll","item.hardtack_ration","item.bread"]
# Merchant stock: (merchant, account, entry, count). Prices are the engine's reference prices. No item with a blocked
# mechanical facet is sold (spear reach and shield actions are excluded); see AVAILABILITY.md.
STOCK=[("mara","pg.till","item.bread",8),("mara","pg.till","item.hardtack_ration",6),
       ("bram","pg.forge","weapon.dagger",2),("bram","pg.forge","weapon.shortsword",2),("bram","pg.forge","armor.leather",1),
       ("linet","pg.alms","item.linen_bandage_roll",6),("linet","pg.alms","consumable.herbal_poultice",3),
       ("linet","pg.alms","material.linen",6)]
OFFERED=sorted(set(GEAR)|{k for _,_,k,_ in STOCK})
RECIPES=["recipe.item.linen_bandage_roll"]
# Combat and avoidance at the exploration sites. Unamended revision-1 heads, each with no blocked facet in the ledger.
CREATURES=[("pg.c-skeleton","creature.skeleton","ruin","Sluice skeleton"),
           ("pg.c-rat","creature.giant_rat","ruin","Sluice rat"),
           ("pg.c-lynx","creature.lynx","forest","Alderbank lynx")]
WORKSHOP="pg.sewing_kit"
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


def refs(value):
    if isinstance(value,dict):
        if set(value)=={"id","version"} and isinstance(value["id"],str):
            yield value
        else:
            for v in value.values():
                yield from refs(v)
    elif isinstance(value,list):
        for v in value:
            yield from refs(v)


def catalogue(src,pack):
    docs={}
    def include(key):
        if key in docs:
            return
        r=kernel.lookup(src,key,1)
        docs[key]=None   # visiting; placed after its dependencies below
        # Follow declared dependencies and every pinned reference inside the data (perk prerequisites, overcasts).
        # Catalogue sources name materials and scroll spells by bare id inside their pinned source text.
        named=[]
        if "catalogue_source" in r["data"]:
            text=json.loads(r["data"]["catalogue_source"])
            lines=text.get("inputs") or (text.get("production") or {}).get("ingredients") or []
            named=[pin(m["material_id"]) for m in lines]+([pin(text["scroll_spell_id"])] if text.get("scroll_spell_id") else [])
        for ref in [*r["dependencies"],*refs(r["data"]),*named]:
            assert ref["version"]==1,ref
            include(ref["id"])
        docs.pop(key)
        docs[key]=r
    for key in OFFERED+SPELLS+PERKS+RECIPES+[c for _,c,_,_ in CREATURES]:
        include(key)
    ledger={e["id"]:e for e in LEDGER if e["version"]==1}
    for key,r in docs.items():   # every row in the kit is byte-identical to the row the M8 ledger pins
        assert portable.sha(kernel.encode(r).encode())==ledger[key]["row_sha256"],key
    # The ten authored ancestries stay staged. This legacy synthetic profile makes no trait claims.
    fixture=dict(tags=["synthetic"],dependencies=[])
    human=dict(**pin("pg.human"),**fixture,name="Legacy synthetic human (test profile, no ancestry traits)",kind="ancestry",
               data=dict(traits=[],requirements=[],costs=[],effects=[],conditions=[],test_cases=[],
                         activation="None",duration="None",scaling="None",rounding="None",stacking="None",limits="No mechanical ancestry traits in this isolated playtest"))
    origin=dict(**pin("pg.origin"),**fixture,name="Merewick test origin",kind="origin",
        data=dict(places=[pin(p["id"]) for p in pack["place"]],ancestries=[pin("pg.human")],
                  gear=list(map(pin,OFFERED+[WORKSHOP])),spells=list(map(pin,SPELLS)),innate_minors=[]))
    # Fixture-only workshop: the catalogue names facilities but authors no workshop record (AUTH-FACILITY).
    kit=copy.deepcopy(docs["item.linen_bandage_roll"])
    kit.update(**pin(WORKSHOP),name="Sewing kit (synthetic fixture workshop)",tags=["synthetic","fixture-only"])
    kit["data"].update(mass_g=1500,price_c=200,workshop=dict(facility="sewing_bench",grade="basic",batch_limit=2))
    kit["data"]["profile"]=dict(kit["data"]["profile"],id=WORKSHOP,name=kit["name"],weight_kg=1.5,base_price_copper=200,
                                description="Synthetic fixture: a portable sewing bench for the kit's one crafting plan")
    return [*docs.values(),kit,human,origin]


def offer_id(key):
    return "pg.loaf" if key=="item.bread" else "pg.sell-"+key.split(".",1)[1].replace("_","-")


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
    for merchant,_,key,count in STOCK:
        if who==merchant:
            items[key]=count
    if hero:
        items[WORKSHOP]=1
    stats=dict.fromkeys(ATTRIBUTES,0)
    if hero:
        stats.update(INT=1,SPI=1)
    return dict(profile=profile,origin=pin("pg.origin"),ancestry=pin("pg.human"),place=pin("pg."+place),
                relationships=[],level=1,stats=stats,aptitude="Kindled" if hero else "Unkindled",
                affinities=["Radiance"] if hero else [],perks=[],spells=list(map(pin,ROWAN_SPELLS)) if hero else [],
                gear=[dict(entry=pin(k),count=v) for k,v in items.items()],
                skill_ranks=dict(Medicine=2,Radiance=1,Lore=1,Investigation=1,Swimming=1,**{"Blunt Weapons":1}) if hero else {})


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
           dict(op="open_account",id="pg.forge",owner="pg.bram",kind="business",region="pg.vale",policy="Smithy receipts"),
           dict(op="open_account",id="pg.alms",owner="pg.linet",kind="business",region="pg.vale",policy="Chapel stores"),
           *(dict(op="open_offer",id=offer_id(key),merchant="pg."+who,entry=pin(key),side="ask",account=account,
                  quality="standard",channel="retail",availability=100,conditions=100,modifier=100,limit=dict(count=count),
                  reason="Ordinary retail at reference price") for who,account,key,count in STOCK),dm=True)
    commit(*(dict(op="spawn_creature",actor=ident,creature=pin(key),place=pin("pg."+place),name=name)
             for ident,key,place,name in CREATURES),dm=True)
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
