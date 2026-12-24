"""Closed spell operation vocabulary and lossless import of the DM authoring draft."""
import copy
import hashlib
import json
import re
from collections import Counter
from zipfile import ZipFile
from .resolution import CURRENTS, fields, integer, require, label, boolean

KINDS={"damage","heal","mend","defense","resistance","ward","condition","cosmetic","release","absorb","check","stride","transfer","displace","resist","seal","relief","sense","recovery","dispel","counter","linked"}
CONTEXTS=("active","resistance","passive_defense","limited_awareness")
# Closed condition channels: dread/pain act on the affected creature's own attacks and checks; blur/double make
# declared sight-dependent attacks against it suffer disadvantage; afterimage is the one-attack reaction form.
CONDITIONS=("dread","pain","blur","double","afterimage","restraint")
ESCAPES={("STR","Athletics"),("AGI","Acrobatics"),("SPI","Spiritual Attunement")}
# Linked spell holds (cause 'spell', id = the maintaining effect). restrained/hampered bind the body; unseeing,
# nightmare and misdirected act on the creature's own sight-dependent attacks and checks (O1).
HOLDS=("restrained","hampered","unseeing","nightmare","misdirected")
# displace: exact authored distance, or up to it (the caster declares); max(1, flat+SPI) either way.
DISPLACEMENTS=("exact","up_to")


def validate_restraint(r,staged=False):
    """R-M8-05 spell restraint: the condition it imposes, its authored HP (if destructible) and the escape
    contests the source allows. AGI/Acrobatics needs a declared feasibility to slip out. A mastery stage's
    restraint may name `when`: an authored scene condition that the DM declares among the requirements; without it
    the earlier restraint applies."""
    fields(r,("condition","escapes"),("hp",)+(("when",) if staged else ()))
    if "when" in r: label(r["when"])
    require(r["condition"] in HOLDS,"unknown restraint condition")
    require(isinstance(r["escapes"],list),"declare the authored escapes (none is an empty list)")
    for x in r["escapes"]:
        fields(x,("attribute","skill","feasibility"))
        require((x["attribute"],x["skill"]) in ESCAPES and isinstance(x["feasibility"],bool),"unreviewed escape contest")
    if "hp" in r:
        fields(r["hp"],("base","min","spi"));integer(r["hp"]["base"],1,500);integer(r["hp"]["min"],1,500);boolean(r["hp"]["spi"])
# R-M8-04: triggers follow the incoming attack's actual nature, not whether a spell or a weapon produced it.
TRIGGERS=("physical_attack","material_projectile","supernatural_damage","damage","sight_attack","fall")
# M8.3: willing_living (a living body, R-M8-08(c)); feature (a closed container feature, never a creature).
# Round two A6: willing_animal (a reviewed animal creature sheet, its willingness declared).
TARGETS=("self","self_or_willing","willing_living","feature","willing_animal")
RIDERS=("slow","push","pull")
SHAPES=("radius","line","cone","chain")


def validate_area(area):
    """R-M8-01: an area is a declared exposure, never inferred geometry. The program pins the allowed shapes, the
    authored size (recorded, the DM declares exposure against it) and any authored target cap or chain spacing."""
    fields(area,("shapes","size_m"),("max","separation_m"))
    require(isinstance(area["shapes"],list) and area["shapes"] and set(area["shapes"])<=set(SHAPES),"invalid area shape")
    integer(area["size_m"],1,100)
    if "max" in area: integer(area["max"],1,64)
    if "separation_m" in area: integer(area["separation_m"],1,100)


def validate_sense(sense,effect):
    """A typed active sense: authored kind, range max(min_m, base_m + spi_mult*SPI) + plus_m (SPI counted only when
    positive if positive_only) and the authored detail the adjudicator may report. What is perceived stays the
    adjudicator's; the engine records that the sense is active, its range and its expiry."""
    fields(sense,("kind","base_m","min_m","spi_mult","positive_only","plus_m"),("detail",))
    label(sense["kind"]);require(effect["op"]=="sense" and effect["channel"]==sense["kind"],"sense kind mismatch")
    integer(sense["base_m"],1,1000);integer(sense["min_m"],0,1000);integer(sense["spi_mult"],0,2);integer(sense["plus_m"],0,1000)
    boolean(sense["positive_only"])
    if "detail" in sense: label(sense["detail"])


def sense_range(sense,spi):
    spi=max(0,spi) if sense["positive_only"] else spi
    return max(sense["min_m"],sense["base_m"]+sense["spi_mult"]*spi)+sense["plus_m"]


def validate_burden(b):
    """The subject's movement is reduced by an exact authored distance while the benefit lasts (never below 0)."""
    fields(b,("meters",))
    integer(b["meters"],1,10)


def validate_ritual(r):
    """Round two A1: the exact authored ritual duration and the unquantified site/material prerequisites the DM
    attests at commencement (DM-attested, never inferred)."""
    fields(r,("seconds","attested"))
    integer(r["seconds"],60,7*86400)
    require(isinstance(r["attested"],list) and len(set(r["attested"]))==len(r["attested"]),"invalid ritual attestation")
    for name in r["attested"]: label(name)


def validate_recovery(r):
    """Round two A8: extra HP recovery resolved once at the completion of the next qualifying rest block."""
    fields(r,("count","sides","spi","seconds"))
    integer(r["count"],1,20);integer(r["sides"],2,20);integer(r["seconds"],1)
    require(r["spi"] in (True,False),"invalid SPI scaling")


def validate_antimagic(m):
    """Round two A3: dispel (one observed effect up to a tier) or counter (a live cast), with an explicit
    opposition modifier (a mastery stage's +1/+2)."""
    fields(m,("mode","modifier"),("max_tier",))
    require(m["mode"] in ("dispel","counter") and ("max_tier" in m)==(m["mode"]=="dispel"),"invalid anti-magic mode")
    integer(m["modifier"],0,5)
    if "max_tier" in m: integer(m["max_tier"],0,5)


SENSES=("hearing","sight")


def validate_zone(z):
    """Round two A2: a persistent area zone. Each target's first hit takes the program's dice, later round hits
    the authored later dice (default the same); SPI on each target's first hit ("target") or once on the cast's
    first hit ("cast"). seconds: the authored duration."""
    fields(z,("spi","seconds"),("later","first_only","push_m","split","automatic_later"))
    if "split" in z: require(isinstance(z["split"],list) and len(set(z["split"]))==len(z["split"])==2,"invalid damage split")
    if "push_m" in z: integer(z["push_m"],1,30)
    require(z["spi"] in ("target","cast"),"unknown zone SPI rule");integer(z["seconds"],6,3600)
    if "later" in z:
        fields(z["later"],("count","sides"));integer(z["later"]["count"],1,20);integer(z["later"]["sides"],2,12)


def validate_penalty(r):
    """Round two A5: a typed hostile check penalty on each hit target, for one battle round (until the caster's next
    turn); outside a battle the round duration stays gated."""
    fields(r,("sense","power","duration"))
    require(r["sense"] in SENSES and r["duration"]=="round","unknown sense penalty");integer(r["power"],1,5)


def validate_retaliation(r):
    """Round two A5: automatic contact damage to the first qualifying adjacent melee attacker each battle round."""
    fields(r,("count","sides","channel"))
    integer(r["count"],1,4);integer(r["sides"],2,12);label(r["channel"])


def validate_rider(r):
    """A typed on-hit rider. slow lowers movement until the caster's next turn; push/pull report a DM-feasible
    displacement (there is no scene geometry, so the distance is recorded, never inferred)."""
    fields(r,("kind","meters"))
    require(r["kind"] in RIDERS,"unknown rider")
    integer(r["meters"],1,30)
STAGES=("refined","mastered")
CHANNELS=("automatic","physical","magical")


def validate_scope(name,scope):
    """A typed check modifier: which skills and check contexts it covers, the authored circumstance it needs,
    whether it lasts or is expended by one check, and the non-stacking group it belongs to."""
    from .characters import SKILLS
    label(name)
    fields(scope,("skills","contexts","condition","use","grant"),("exclusive",))
    require(isinstance(scope["skills"],list) and scope["skills"] and len(set(scope["skills"]))==len(scope["skills"]),"invalid skill scope")
    require(scope["skills"]==["any"] or all(x in SKILLS for x in scope["skills"]),"unknown skill in scope")
    require(isinstance(scope["contexts"],list) and scope["contexts"] and set(scope["contexts"])<=set(CONTEXTS),"invalid check context")
    label(scope["condition"])
    require(scope["use"] in ("duration","once") and scope["grant"] in ("bonus","advantage"),"invalid check modifier")
    if "exclusive" in scope: label(scope["exclusive"])


def validate_effect(e,reaction=False):
    fields(e,("op","count","sides","flat","spi","seconds","channel"),("rounds",))
    if "rounds" in e:
        # "N rounds": ends at the start of the caster's Nth next turn in battle; 6 s per round otherwise.
        integer(e["rounds"],1,10);require(e["op"]=="condition" and e["seconds"]==6*e["rounds"],"round duration mismatch")
    require(e["op"] in KINDS,"unknown spell operation")
    integer(e["count"],0,100)
    integer(e["sides"],2,100)
    integer(e["flat"],0,10000)
    integer(e["seconds"],0)
    require(e["spi"] is True or e["spi"] is False or e["spi"]=="half","invalid SPI scaling")
    label(e["channel"])
    if e["op"]=="condition": require(e["channel"] in CONDITIONS and (e["channel"]=="afterimage")==reaction,"unknown condition channel")
    if e["op"]=="release": require(e["channel"] in ("restrained","disarmed","prone","displaced") and not e["count"] and not e["flat"] and not e["spi"],"invalid termination definition")
    if e["op"]=="displace":
        require(e["channel"] in DISPLACEMENTS and not e["count"] and e["spi"] in (True,False) and e["flat"]>0,"invalid displacement")
    if e["op"]=="sense": require(not e["count"] and not e["flat"] and e["spi"] is False,"a sense's range is its authored sense")
    if e["op"]=="relief":   # M8.3: reduces the bearer's pain-condition check penalty by a fixed amount (never below 0)
        require(e["channel"]=="pain" and not e["count"] and e["spi"] is False and 1<=e["flat"]<=5,"invalid relief")
    if e["op"]=="recovery":   # round two A8: dice resolve at the rest block's completion, never at casting
        require(e["channel"]=="rest" and e["count"]>=1 and not e["flat"] and e["seconds"]>0,"invalid rest recovery")
    if e["op"]=="seal":   # M8.3: an Arcane Seal's fixed DC increase on one closed container feature (R-M8-03)
        require(e["channel"]=="container" and not e["count"] and e["spi"] is False and 1<=e["flat"]<=10,"invalid seal")
    if e["op"] in ("dispel","counter"): require(not e["count"] and not e["flat"] and e["spi"] is False and e["channel"]=="antimagic","anti-magic has no magnitude")
    if e["op"] in ("damage","heal","mend","cosmetic","release","transfer","displace","dispel","counter"):
        require(e["seconds"]==0,"instantaneous operation has duration")
    elif reaction:
        require((e["op"] in ("defense","absorb") or (e["op"],e["channel"])==("condition","afterimage")) and e["seconds"]==0,"reaction protects only its triggering event")
    else:
        require(e["seconds"]>0,"persistent operation requires duration")


def validate_program(p,tier,concentration=False):
    fields(p,("resolve","range_m","requirements","effect"),("stages","overcast","modifications","discounts","penetration","reaction","targets","rider","scopes","group","area","restraint","burden","sense","ritual","recovery","antimagic","retaliation","penalty","zone","topple","second"))
    if "second" in p: require(p["second"] is True and p["effect"]["op"] in ("check","condition") and not p["effect"].get("rounds"),"a second creature joins a lasting effect")
    if "topple" in p: require(p["topple"] is True and "area" in p and p["effect"]["op"]=="damage","falling prone rides an area damage spell's hits")
    require(("sense" in p)==(p["effect"]["op"]=="sense"),"a sense effect needs its authored sense")
    if "sense" in p: validate_sense(p["sense"],p["effect"])
    if "ritual" in p:
        validate_ritual(p["ritual"])
        require(not any(k in p for k in ("reaction","group","area","overcast","modifications")),"ritual scaling needs authored review")
    if "zone" in p:
        validate_zone(p["zone"]);require("area" in p and p["effect"]["op"]=="damage" and p["resolve"]=="physical","a zone is a persistent area damage spell")
    if "penalty" in p:
        validate_penalty(p["penalty"]);require("area" in p and p["effect"]["op"]=="damage","a sense penalty rides an area damage spell's hits")
    if "retaliation" in p:
        validate_retaliation(p["retaliation"])
        require(p["effect"]["op"]=="ward" and p["effect"]["seconds"]>0 and p.get("targets")=="self","a retaliation accompanies a persistent self ward")
    if "antimagic" in p:
        validate_antimagic(p["antimagic"])
        require(p["effect"]["op"]==p["antimagic"]["mode"] and p["resolve"]=="automatic" and not any(k in p for k in ("reaction","group","area","overcast","modifications","targets")),
                "anti-magic is its own opposed contest")
    if "recovery" in p:   # a deferred rest benefit borne beside an immediate heal (Accelerated Regeneration)
        validate_recovery(p["recovery"])
        require(p["effect"]["op"]=="heal" and p["resolve"]=="automatic","a recovery companion accompanies an immediate heal")
    if "burden" in p:   # Stream A: an authored movement penalty borne with a persistent benefit, sharing its expiry
        validate_burden(p["burden"])
        require(p["effect"]["seconds"]>0 and p["effect"]["op"] in ("ward","resist","check") and p["resolve"]=="automatic","a burden accompanies a persistent benefit")
    if "restraint" in p:
        validate_restraint(p["restraint"])
        require(p["effect"]["op"]=="condition" and p["effect"]["channel"]=="restraint" and (concentration or "rounds" in p["effect"]),
                "a hold is a concentration or round-limited condition")
    if "area" in p:
        validate_area(p["area"])
        require(p["effect"]["op"]=="damage" and p["effect"]["seconds"]==0,"reviewed areas are instantaneous damage")
    if "group" in p:
        fields(p["group"],("max",))
        integer(p["group"]["max"],2,12)
        require(p["resolve"]=="automatic" and p["effect"]["op"] in ("heal","mend"),"group casting is reviewed for restoration only")
    for name,scope in p.get("scopes",{}).items(): validate_scope(name,scope)
    if "rider" in p: validate_rider(p["rider"])
    integer(p.get("penetration",0),0,20)
    require(p.get("targets","self_or_willing") in TARGETS,"invalid target scope")
    reaction=p.get("reaction")
    if reaction is not None:
        fields(reaction,("trigger",))
        require(reaction["trigger"] in TRIGGERS and p["resolve"]=="automatic","invalid reaction trigger")
        require(not any(k in p for k in ("overcast","modifications")),"reaction scaling needs authored review")
    require(p["resolve"] in CHANNELS,"unsupported spell defense")
    integer(p["range_m"])
    require(isinstance(p["requirements"],list) and len(set(p["requirements"]))==len(p["requirements"]),"invalid requirements")
    for name in p["requirements"]: label(name)
    for discount in p.get("discounts",[]):
        fields(discount,("kind","amount","group","source"))
        require(discount["kind"] in ("mastery","perk","focus"),"unknown discount source")
        integer(discount["amount"],1);label(discount["group"])
        if discount["kind"]=="mastery": require(discount["source"] in ("Refined","Mastered"),"invalid mastery eligibility")
        else: fields(discount["source"],("id","version"))
    effects=[p["effect"]]
    for stage,delta in p.get("stages",{}).items():
        require(stage in STAGES,"invalid mastery stage")
        fields(delta,(),("range_m","accuracy","effect","requirements","penetration","targets","rider","alternatives","group","area","restraint","burden","sense","ritual","recovery","antimagic","retaliation","penalty","zone","second"))
        if "sense" in delta:
            require("sense" in p,"a stage adjusts only an authored sense");validate_sense(delta["sense"],delta.get("effect",p["effect"]))
        if "burden" in delta:
            require("burden" in p,"a stage adjusts only an authored burden");validate_burden(delta["burden"])
        if "restraint" in delta: validate_restraint(delta["restraint"],True)
        if "ritual" in delta:
            require("ritual" in p,"a stage adjusts only an authored ritual");validate_ritual(delta["ritual"])
        if "zone" in delta:
            require("zone" in p,"a stage adjusts only an authored zone");validate_zone(delta["zone"])
        if "penalty" in delta:
            require("penalty" in p,"a stage adjusts only an authored penalty");validate_penalty(delta["penalty"])
        if "retaliation" in delta:
            require("retaliation" in p,"a stage adjusts only an authored retaliation");validate_retaliation(delta["retaliation"])
        if "antimagic" in delta:
            require("antimagic" in p and delta["antimagic"]["mode"]==p["antimagic"]["mode"],"a stage adjusts only an authored anti-magic mode");validate_antimagic(delta["antimagic"])
        if "recovery" in delta:
            require("recovery" in p,"a stage adjusts only an authored recovery");validate_recovery(delta["recovery"])
        if "area" in delta: validate_area(delta["area"])
        if "group" in delta: fields(delta["group"],("max",));integer(delta["group"]["max"],2,12)
        if "rider" in delta: validate_rider(delta["rider"])
        for name,alt in delta.get("alternatives",{}).items():
            label(name);fields(alt,("effect",),("rider","restraint","requirements"))
            if "rider" in alt: validate_rider(alt["rider"])
            if "restraint" in alt: validate_restraint(alt["restraint"])
            if "requirements" in alt:
                require(isinstance(alt["requirements"],list) and len(set(alt["requirements"]))==len(alt["requirements"]),"invalid requirements")
                for name in alt["requirements"]: label(name)
            effects.append(alt["effect"])
        require(delta.get("targets","self_or_willing") in TARGETS,"invalid target scope")
        for k in ("range_m","accuracy","penetration"):
            if k in delta: integer(delta[k])
        if "requirements" in delta:
            require(isinstance(delta["requirements"],list) and len(set(delta["requirements"]))==len(delta["requirements"]),"invalid requirements")
            for name in delta["requirements"]: label(name)
        if "effect" in delta: effects.append(delta["effect"])
    for intensity,entry in p.get("overcast",{}).items():
        require(intensity in ("enhanced","greater","extreme"),"unknown Overcast intensity")
        fields(entry,("perk","effect"),("dc","failure_mp"))
        require(tier>0,"minor techniques cannot be Overcast")
        fields(entry["perk"],("id","version"))
        if "dc" in entry:
            integer(entry["dc"],1);require(entry.get("failure_mp") in ("none","quoted"),"declare extreme failure settlement")
        effects.append(entry["effect"])
    for name,entry in p.get("modifications",{}).items():
        label(name)
        fields(entry,("degree","effect"),("dc","surcharge","failure_mp"))
        require(entry["degree"] in ("cosmetic","minor","moderate","major","fundamental"),"invalid modification degree")
        require(entry.get("failure_mp","quoted") in ("none","quoted"),"explicit failure settlement required")
        if entry["degree"]=="fundamental":
            integer(entry["dc"],26);integer(entry["surcharge"])
        if entry["degree"]=="cosmetic":
            require(entry["effect"]==p["effect"],"cosmetic modification changes mechanics")
        effects.append(entry["effect"])
    for e in effects:
        validate_effect(e,reaction is not None)
        if e["op"] in ("check","linked"):   # linked (round two A7): a bonus to checks made on the named subject
            scope=p.get("scopes",{}).get(e["channel"])
            require(scope and not e["count"] and not e["spi"],"check modifier needs a typed scope and fixed value")
            require((e["flat"]>0)==(scope["grant"]=="bonus"),"bonus value and grant disagree")
        if e["op"]=="stride": require(not e["count"] and not e["spi"] and e["flat"]>0,"movement bonus is a fixed distance")
        if e["op"]=="resist": require(not e["count"] and not e["spi"] and e["flat"]==1,"resistance is a typed trait, not a value")
        if tier==0: require(e["op"]=="cosmetic" and not e["count"] and not e["flat"] and not e["spi"],"minor exceeds scope")
        if concentration: require(e["seconds"]>0 or "zone" in p,"concentration requires persistent operation")


def spi_term(e,spi):
    """Authored SPI scaling: full (may be negative), half of positive SPI rounded down, or none."""
    return spi if e["spi"] is True else max(0,spi)//2 if e["spi"]=="half" else 0


def program_effect(op,count=0,sides=6,flat=0,spi=False,seconds=0,channel="ordinary"):
    return dict(op=op,count=count,sides=sides,flat=flat,spi=spi,seconds=seconds,channel=channel)


def translate(r):
    """Reviewed single living-target implementations. Preserve other applications for later adapters."""
    standard={"arcane.force_dart":"force","flame.firebolt":"fire","frost.ice_shard":"cold",
              "storm.spark":"lightning","radiance.sun_dart":"radiant","stone.stone_dart":"bludgeoning",
              "verdance.thorn_dart":"piercing"}
    if r["id"] not in standard and r["id"]!="radiance.mend": return None
    mend=r["id"]=="radiance.mend"
    size=6 if r["id"]=="radiance.sun_dart" else 8
    base=program_effect("mend" if mend else "damage",1,size,spi=True,channel=standard.get(r["id"],"acute"))
    larger={**base,"sides":size+2}
    stages={"refined":{"effect":larger},"mastered":{"range_m":5}} if mend else {"refined":{"accuracy":1},"mastered":{"effect":larger}}
    return {"resolve":"automatic" if mend else "physical","range_m":r["range_m"],
            "requirements":[s.strip() for s in r["requirements"].split(",")]+["authored target and limitations satisfied"],
            "effect":base,"stages":stages}


def import_dm(db,path):
    from .author import author_import
    from .kernel import encode
    core={c.upper()+"_core.json" for c in CURRENTS}
    libraries=core|{"MINOR.json","HYBRID.json"}
    names=libraries|{"MANIFEST.json","VALIDATION_REPORT.json","README_DM.md"}
    records=[]
    with ZipFile(path) as z:
        require(set(z.namelist())==names and len(z.namelist())==len(names),"unexpected catalogue layout")
        manifest=json.loads(z.read("MANIFEST.json"))
        require(set(manifest)==names-{"MANIFEST.json"},"invalid catalogue manifest")
        for name,digest in manifest.items():
            require(hashlib.sha256(z.read(name)).hexdigest()==digest,"catalogue digest mismatch")
        for name in sorted(libraries):
            rows=json.loads(z.read(name))["spells"]
            require(len(rows)==(30 if name in core else 40),"wrong catalogue group count")
            for r in rows:
                tier=integer(r["tier"],0,5)
                currents=r["currents"]
                require(r["visibility"]=="dm_only" and r["mastery_thresholds"]==[0,20,60],"invalid authored visibility/mastery")
                require(re.fullmatch(r"[a-z][a-z0-9_.]+",r["id"]),"invalid spell ID")
                require(isinstance(currents,list) and currents and all(c in CURRENTS for c in currents) and len(currents)==len(set(currents)),"unknown or repeated current")
                if name in core: require(len(currents)==1 and name==currents[0].upper()+"_core.json","invalid core membership")
                if name=="HYBRID.json": require(len(currents)>=2,"hybrid current mismatch")
                require((name=="MINOR.json")==(tier==0),"minor tier mismatch")
                integer(r["base_mp"],0 if tier==0 else 1)
                if not tier: require(r["base_mp"]==0,"paid minor")
                integer(r["range_m"]); integer(r["learning_hours"],1); integer(r["learning_dc"],1);integer(r["channeling_mp"])
                refs=[{"id":ident,"version":1} for ident in r["prerequisites"]]
                data=dict(currents=currents,tier=tier,int_gate=r["min_int"],mp=r["base_mp"],target=r["target"],
                    range=str(r["range_m"]),area=r["target"],potency=r["spi_scaling"],casting_time=r["casting_time"],
                    manifestation=r["manifestation"],concentration=r["concentration"],learning=str(r["learning_hours"]),
                    refined=r["refined"],mastered=r["mastered"],defense=r["resolution"],limits=r["limitations"],
                    requirements=[],costs=[],effects=[r["effect"]],conditions=[],activation=r["casting_time"],
                    duration=r["duration"],scaling=r["spi_scaling"],rounding="entry-specific",stacking="strongest identical",
                    test_cases=[],authored=copy.deepcopy(r))
                p=translate(r)
                if p: data["program"]=p
                records.append(dict(id=r["id"],version=r["revision"],kind="spell",name=r["name"],tags=r["tags"],dependencies=refs,data=data))
    require(len({r["id"] for r in records})==320 and len({r["name"].casefold() for r in records})==320,"duplicate catalogue identity")
    # The v0.2 adapter only attaches reviewed programs to the exact reviewed source rows.
    from .catalogue_pins import REVIEWED
    for r in records:
        if "program" in r["data"]:
            require(hashlib.sha256(encode(r["data"]["authored"]).encode()).hexdigest()==REVIEWED[r["id"]],"source revision needs adapter review")
    result=author_import(db,records)
    ready=sum("program" in r["data"] for r in records)
    return {**result,"living_target_programs":ready,"staged_without_program":len(records)-ready,
            "groups":{"core":240,"hybrid":40,"minor":40},"visibility":"dm_only"}
