"""M2 character sheets and fixture-only state changes inside the central transaction."""
import json
from bisect import bisect_right
from . import kernel, liabilities
from .resolution import (
    ATTRIBUTES, CURRENTS, SKILL_THRESHOLDS, boolean, creation_budget, fields,
    integer, identifier, label, preview, require, resource_formulas,
)

SKILLS = (
    "Bladed Weapons", "Blunt Weapons", "Polearms", "Unarmed", "Athletics", "Archery",
    "Stealth", "Sleight of Hand", "Lockpicking", "Acrobatics", "Endurance", "Survival",
    "Swimming", "Medicine", "Investigation", "Lore", "Spellcraft", "Alchemy", "Enchanting",
    "Smithing", "Artifice", "Meditation", "Concentration", "Spiritual Attunement",
    "Persuasion", "Deception", "Intimidation", "Performance", "Commerce", "Leadership",
    "Armor Handling", "Woodworking", "Tailoring", "Cooking", "Jewelcraft", "Pottery",
)
PROFILE = ("name", "age", "gender", "appearance", "culture", "upbringing", "status",
           "background", "education", "occupation", "history", "ambitions", "circumstances")
DRAFT = ("profile", "ancestry", "origin", "place", "relationships", "level", "stats",
         "aptitude", "affinities", "skill_ranks", "spells", "perks", "gear")
# M8C: an authored ancestry also needs its choices (lineage, mixed-heritage package). Optional for legacy ancestries.
DRAFT_OPTIONAL = ("ancestry_choices",)
ACTIONS = {"edit_draft","confirm_draft","award_xp","award_skill","train","bonus_perk",
           "raise_attribute","buy_perk","respec","encounter","spend_resource","rest","fixture_modifier","suggest_start"}
GEAR = {"weapon","armor","shield","focus","equipment","consumable","material"}
AWARDS = {"routine":1,"challenging":3,"difficult":5,"exceptional":10}
TRAINING = {"practice":2,"study":3,"instruction":4}
BONUSES = {"insight":1,"instructor":1,"breakthrough":1,"professional":1,"milestone":2,
           "trial":2,"discovery":2,"legendary":3,"tome_insight":1,"tome_enlightenment":2,
           "tome_ascension":3}


def record(db, ref, kinds):
    fields(ref, ("id","version"))
    if kinds in ({"place"},{"npc"}) and db.execute("PRAGMA user_version").fetchone()[0]>=8:
        row=db.execute("""SELECT r.kind,r.source,coalesce(c.body,w.body) body FROM identity_ref r
            LEFT JOIN content c ON c.id=r.catalogue_id AND c.version=r.version
            LEFT JOIN canon w ON w.id=r.canon_id AND w.edition=r.edition AND w.world=r.world AND w.version=r.version
            WHERE r.id=? AND r.version=?""",(label(ref["id"]),integer(ref["version"],1))).fetchone()
        require(row and row["kind"] in kinds and row["body"],"invalid place or NPC reference")
        data=json.loads(row["body"])
        return data if row["source"]=="world" else data["data"]
    if kinds in ({"place"},{"npc"}) and db.execute("PRAGMA user_version").fetchone()[0] >= 7:
        row = db.execute("SELECT body FROM canon WHERE kind=? AND id=? AND version=?",
                         (next(iter(kinds)),label(ref["id"]),integer(ref["version"],1))).fetchone()
        if row:
            return json.loads(row[0])
    entry = kernel.lookup(db, label(ref["id"]), integer(ref["version"],1))
    require(entry["kind"] in kinds, "wrong authored record type")
    return entry["data"]


def distinct(refs):
    require(isinstance(refs,list), "list required")
    ids = [r["id"] for r in refs]
    require(len(ids)==len(set(ids)), "duplicate selection")


def known_skill(db, name, aptitude):
    label(name)
    if name in CURRENTS:
        require(aptitude=="Kindled", "current requires channeling aptitude")
    elif name not in SKILLS:
        require(kernel.lookup(db,name)["kind"]=="trade", "unregistered skill")


def perk_cost(db, refs, stats, aptitude):
    distinct(refs)
    total = 0
    available = []
    # Resolve prerequisites in dependency order, independent of UI ordering.
    pending = [(r,record(db,r,{"perk"})) for r in refs]
    while pending:
        eligible = [(r,p) for r,p in pending if all(dep in available for dep in p["prerequisites"])]
        require(eligible, "missing or circular perk prerequisite")
        for ref, perk in eligible:
            if "review_source" in perk:   # M8C: a pinned catalogue perk is bought only when every facet executes
                from .catalogue_map import perk_program, perk_acquirable   # A10: two named partial exceptions
                require(perk_acquirable(ref["id"],perk_program(ref,perk)),"perk not yet executable")
            require(all(stats[k]>=v for k,v in perk["natural_minima"].items()), "natural prerequisite unmet")
            require(perk.get("aptitude",aptitude)==aptitude, "perk aptitude unmet")
            require(not perk["requirements"], "unresolved authored perk requirements")
            total += integer(perk["point_cost"],1)
            available.append(ref)
            pending.remove((ref,perk))
    return total


def perk_bonuses(db, perks):
    """Summed maxima facets of owned perks: the pinned program for a catalogue perk, the authored bonuses of a
    native fixture perk. A changed catalogue row fails closed."""
    from .catalogue_map import perk_program
    bonus = {}
    for ref in perks:
        data = record(db,ref,{"perk"})
        prog = perk_program(ref,data)
        for key,value in (prog["maxima"] if prog else data.get("bonuses",{})).items():
            bonus[key] = bonus.get(key,0)+value
    return bonus


def perk_reachable(db, ref, _seen=()):
    """Stream A: a catalogue perk can be acquired only if it and, transitively, every prerequisite is complete.
    Native fixture perks (no catalogue program) are reachable."""
    from .catalogue_map import perk_program, perk_acquirable
    data = record(db, ref, {"perk"})
    prog = perk_program(ref, data)
    if prog is None: return True
    require(ref["id"] not in _seen, "perk prerequisite cycle")
    return perk_acquirable(ref["id"], prog) and all(perk_reachable(db, d, _seen + (ref["id"],)) for d in data["prerequisites"])


def perk_effects(db, actor):
    """M8.1 perk tranche: the native effect facets of the actor's pinned catalogue perks, {key: [values]}. Fixture
    perks carry none. A changed catalogue row fails closed in perk_program."""
    from .catalogue_map import perk_program
    out = {}
    for ref in actor.get("perks", []):
        prog = perk_program(ref, record(db, ref, {"perk"}))
        for key, value in (prog or {}).get("effects", {}).items():
            out.setdefault(key, []).append(value)
    return out


def perk_effect(db, actor, key):
    """The summed integer value of one effect facet (distinct perks own distinct keys today)."""
    return sum(perk_effects(db, actor).get(key, []))


def perk_values(db, perks, key):
    """One value per owned catalogue perk carrying this maxima facet, for facets rounded per source."""
    from .catalogue_map import perk_program
    out = []
    for ref in perks:
        prog = perk_program(ref,record(db,ref,{"perk"}))
        if prog and key in prog["maxima"]: out.append(prog["maxima"][key])
    return out


def trait_checks(db, actor, claims, skill, attribute, context, against=None, cause=None, *, enhancements=None):
    """Shared M8C resolver for claimed trait scopes (perks now; ancestry at integration). Each claim names an owned
    source and one of its authored purposes; the engine verifies ownership, skill, attribute, context and against.
    Stacking: flat bonuses of different sources add; a scope's `excludes` names sources it does not stack with on
    the same check (the highest applies, then the earlier claim); a named group's sum is capped where authored.
    Returns (bonus, advantage, applied) where applied lists the counted claims."""
    require(isinstance(claims,list) and len(claims)<=8,"invalid trait scope claims")
    from .catalogue_map import perk_program, PERK_GROUP_CAPS
    found=[]
    for claim in claims:
        fields(claim,("source","purpose"),("lot","subject","person"))
        ref=claim["source"];fields(ref,("id","version"))
        if "lot" in claim:
            from .bindings import item_scope
            scope=item_scope(db, actor, claim["lot"], ref, claim["purpose"])
            require(scope["cause"] == cause, "scope does not cover this native cause")
        elif "ancestry_selection" in actor and ref==actor.get("ancestry"):
            # M8C ancestry: only the one confirmed package's scopes, revalidated against the pinned sources.
            from . import ancestry as heritage
            scope=heritage.scopes(heritage.restored(db,actor)).get(claim["purpose"])
        else:
            require(ref in actor.get("perks",[]),"trait not held")
            prog=perk_program(ref,record(db,ref,{"perk"}))
            scope=(prog or {}).get("checks",{}).get(claim["purpose"])
        require(scope,"no such trait scope")
        from .techniques import claim_ready
        claim_ready(db,actor,claim,scope)
        require(scope["skills"]==("any",) or skill in scope["skills"],"scope does not cover this skill")
        require(scope["attributes"] is None or attribute in scope["attributes"],"scope does not cover this attribute")
        require(context in scope["contexts"] and (scope["against"] is None or against==scope["against"]),
                "scope does not cover this kind of check")
        found.append((claim,scope))
    keys=[(claim["source"]["id"],scope["purpose"],claim.get("lot")) for claim,scope in found]
    require(len(set(keys))==len(keys),"duplicate trait scope claim")
    applied,advantage,groups=[],False,{}
    item_powers = {} if enhancements is None else enhancements
    counted = set()
    for claim,scope in sorted(found,key=lambda x:(-x[1]["amount"], x[0].get("lot", ""))):
        source = claim["source"]["id"]
        # Preserve the held-trait exclusion and cap rules; item capabilities are a separate family.
        if "lot" in claim:
            capability = scope["capability"]
            if capability in counted:
                continue
            counted.add(capability)
            item_powers[capability] = max(item_powers.get(capability, 0), scope["amount"])
        else:
            traits = [(r["source"]["id"], s) for r,s in applied if "lot" not in r]
            if any(key in scope["excludes"] or source in other["excludes"] for key,other in traits):
                continue
        applied.append((claim,scope))
    bonus=0
    for claim,scope in applied:
        if "lot" in claim:
            continue
        if scope["grant"]=="advantage": advantage=True
        elif scope["group"]: groups[scope["group"]]=groups.get(scope["group"],0)+scope["amount"]
        else: bonus+=scope["amount"]
    bonus+=sum(min(v,PERK_GROUP_CAPS.get(g,v)) for g,v in groups.items())
    if enhancements is None:
        bonus += sum(item_powers.values())
    return bonus,advantage,[claim for claim,_ in applied]


def perk_tree(db, actor, tree=None):
    """Player projection of the perk catalogue for one character: learned, available, locked (with reasons) or
    not yet executable, with cost, prerequisites, natural minima, aptitude and the authored effect text."""
    from .catalogue_map import perk_program, perk_status, perk_acquirable
    rows = db.execute("SELECT c.id,c.version,c.body FROM head h JOIN content c USING(id,version) WHERE c.kind='perk' ORDER BY c.id").fetchall()
    held = {r["id"] for r in actor["perks"]}
    points = derived(db,actor)["perk_points"]
    names = {r[0]: json.loads(r[2]).get("name", r[0]) for r in rows}
    out = []
    for key,version,body in rows:
        entry = json.loads(body); data = entry["data"]; ref = {"id":key,"version":version}
        if tree is not None and data["tree"] != tree: continue
        prog = perk_program(ref,data)
        status = perk_status(prog) if prog else "complete"
        src = data.get("review_source", {})
        item = dict(entry=ref, name=entry.get("name",key), tree=data["tree"], tier=src.get("tier"), type=data.get("trigger"),
                    cost=data["point_cost"], natural_minima=data["natural_minima"],
                    aptitude=data.get("aptitude","Any"), effect=src.get("effect_text") or " ".join(data.get("effects",[])),
                    prerequisites=[dict(entry=d,name=names.get(d["id"],d["id"]),held=d["id"] in held) for d in data["prerequisites"]],
                    implementation=status)
        if prog and status != "complete":
            item["not_executable"] = sorted(list(prog["pending"]) + list(prog["blocked"]))
        reasons = []
        if prog and not perk_acquirable(key, prog): reasons.append("not yet executable")
        if any(actor["stats"][k] < v for k,v in data["natural_minima"].items()): reasons.append("natural attribute below minimum")
        if any(d["id"] not in held for d in data["prerequisites"]): reasons.append("prerequisite not learned")
        if not all(perk_reachable(db,d) for d in data["prerequisites"]): reasons.append("prerequisite not yet executable")
        if data.get("aptitude", actor["aptitude"]) != actor["aptitude"]: reasons.append("requires " + data["aptitude"] + " aptitude")
        if points < data["point_cost"]: reasons.append("insufficient perk points")
        if key in held: item["state"] = "learned"
        else:
            item["state"] = "available" if not reasons else "locked"
            if reasons: item["reasons"] = reasons
        out.append(item)
    return dict(perk_points=points, perks=out)


def derived(db, actor):
    stats = actor["stats"]
    base = preview(stats,actor["xp"],0)
    effective=dict(stats)
    for adjustment in actor["modifiers"].values():
        for key,value in adjustment.items():
            effective[key]+=value
    from .equipment import effects, load_band
    attributes,load=effects(db,actor)
    for key,value in attributes.items(): effective[key]+=value
    from .ancestry import held
    heritage = held(actor)
    if heritage: effective[heritage["attribute"]]+=1
    base.update(resource_formulas(effective,stats["SPI"]))
    bonus = perk_bonuses(db, actor["perks"])
    bonus["hp"] = bonus.get("hp",0)+heritage.get("hp_per_level",0)*base["level"]
    bonus["magic_resistance"] = bonus.get("magic_resistance",0)+heritage.get("magic_resistance",0)
    if "creature" in actor:  # M8E: the archetype's exact HP where it overrides the formula
        from .creatures import PACK_KG, derived_hp
        base["hp_max"]=derived_hp(db,actor,base["hp_max"])
        base["capacity_kg"]=PACK_KG.get(actor["creature"]["entry"]["id"][9:],base["capacity_kg"])
    maxima = {"hp":base["hp_max"]+bonus.get("hp",0),"sp":base["sp_max"]+bonus.get("sp",0),
              "mp":base["kindled_mp_max"]+bonus.get("mp",0) if actor["aptitude"]=="Kindled" else None}
    capacity=base["base_arcane_capacity"]+bonus.get("capacity",0)
    arcane=load_band(load,capacity,(100,125,150,200),("stable","strained","unstable","overloaded","critical"))
    carry=base["capacity_kg"]+bonus.get("carry_kg",0)
    encumbrance=load_band(actor["carried_g"],carry*1000,(75,100,125,150),("unencumbered","loaded","burdened","heavily burdened","immobile"))
    return {"arcane_load":load,"arcane_status":arcane,"encumbrance":encumbrance,"effective":effective,"level":base["level"],"xp_in_level":base["xp_in_level"],"maxima":maxima,
            "physical_defense":base["physical_defense"]+bonus.get("defense",0),
            "magical_resistance":base["magical_resistance"]+bonus.get("magic_resistance",0)-2*(arcane!="stable"),
            "carry_kg":base["capacity_kg"]+bonus.get("carry_kg",0),
            "arcane_capacity":base["base_arcane_capacity"]+bonus.get("capacity",0),
            "attribute_points":base["level"]+1-sum(stats.values()),
            "perk_points":base["level"]+2+heritage.get("perk_points",0)+actor["bonus_points"]-perk_cost(db,actor["perks"],stats,actor["aptitude"])}


def background_spells(db, origin, aptitude, affinities):
    """L-01 (approved): every origin offers all tier 1 spells of the character's own affinities, beside its own list."""
    pool = list(origin["spells"])
    if aptitude == "Kindled":
        for ident, version, body in db.execute("select c.id,c.version,c.body from head h join content c using(id,version) "
                                               "where c.kind='spell' and json_extract(c.body,'$.data.tier')=1 order by c.id"):
            data = json.loads(body)["data"]
            ref = {"id": ident, "version": version}
            if data["currents"] and set(data["currents"]) <= set(affinities) and not data["requirements"] and ref not in pool:
                pool.append(ref)
    return pool


def starting_actor(db, doc):
    fields(doc,DRAFT,DRAFT_OPTIONAL)
    fields(doc["profile"],PROFILE)
    for field,value in doc["profile"].items():
        if field=="age": integer(value)
        else: label(value,4000)
    origin = record(db,doc["origin"],{"origin"})
    launched = kernel.activation(db)
    require(launched is None or doc["origin"] in launched["launch"]["origins"],"origin not offered at this launch")
    from . import ancestry as heritage
    for key,kind,allowed in (("place","place","places"),("ancestry","ancestry","ancestries")):
        record(db,doc[key],{kind})
        require(doc[key] in origin[allowed], f"ineligible starting {key}")
    # M8C: an authored ancestry is confirmed only as a whole executable package (R-M8-11 for mixed heritage); a
    # legacy fixture ancestry takes no choices.
    if heritage.authored(record(db,doc["ancestry"],{"ancestry"})):
        selection=heritage.confirm(db,doc["ancestry"],doc.get("ancestry_choices"),origin_ancestries=origin["ancestries"])
    else:
        require("ancestry_choices" not in doc,"legacy ancestry takes no choices")
        selection=None
    require(isinstance(doc["relationships"],list), "relationships list required")
    for rel in doc["relationships"]:
        fields(rel,("npc","connection"))
        record(db,rel["npc"],{"npc"})
        label(rel["connection"])
    for skill in doc["skill_ranks"]:
        known_skill(db,skill,doc["aptitude"])
    from . import people, quantities as qty
    cost_microcopper = mass_micrograms = 0
    require(isinstance(doc["gear"],list),"gear list required")
    distinct([line["entry"] for line in doc["gear"]])
    for line in doc["gear"]:
        fields(line,("entry","count"),("micros",))
        data = record(db,line["entry"],GEAR)
        require("price_c" in data and (line["entry"] in origin["gear"] or people.offered(db,line["entry"])),"unpriced or inaccessible starting gear")
        units=qty.validate(line,kernel.lookup(db,**line["entry"]))
        latest = kernel.lookup(db, line["entry"]["id"])
        # Keep the chosen item revision, while applying the published retail correction to new acquisitions.
        if latest["version"] > line["entry"]["version"] and "profile" in data:
            data = dict(data, price_c=latest["data"]["price_c"])
        cost_microcopper+=data["price_c"]*units
        mass_micrograms+=data["mass_g"]*units
    spent=(cost_microcopper+qty.SCALE//2)//qty.SCALE
    mass=(mass_micrograms+qty.SCALE-1)//qty.SCALE
    require(spent<=5000,f"starting gear costs {spent} copper, over the budget of 5000")
    budget = creation_budget(doc["level"],doc["stats"],doc["aptitude"],doc["affinities"],doc["skill_ranks"],spent)
    distinct(doc["spells"])
    spell_refs=list(doc["spells"])
    for ref in origin["innate_minors"]:
        data=record(db,ref,{"spell"})
        require(data["tier"]==0 and ref in origin["spells"],"invalid origin innate technique")
        if doc["aptitude"]=="Kindled" and set(data["currents"])<=set(doc["affinities"]) and ref not in spell_refs:
            spell_refs.append(ref)
    points = 0
    offered=background_spells(db,origin,doc["aptitude"],doc["affinities"])
    for ref in spell_refs:
        data = record(db,ref,{"spell"})
        require(doc["aptitude"]=="Kindled" and doc["stats"]["INT"]>=data["int_gate"], "ineligible starting spell")
        require(ref in offered and data["tier"]<=3 and not data["requirements"],"inaccessible spell or unresolved requirement")
        innate = data["tier"]==0 and ref in origin["innate_minors"] and all(c in doc["affinities"] for c in data["currents"])
        points += 0 if innate else max(1,data["tier"])
    require(points<=budget["spell_points_available"],"starting spell budget exceeded")
    actor = {k:doc[k] for k in ("profile","origin","ancestry","place","relationships","stats","aptitude","affinities","perks","gear","spells")}
    if any(line["entry"] not in origin["gear"] for line in doc["gear"]): actor["gear"]=people.ready(db,doc["gear"])
    if selection is not None: actor["ancestry_selection"]=selection
    actor.update(spells=spell_refs,xp=budget["lifetime_xp"], bonus_points=0, copper=budget["remaining_copper"],
                 skills={k:{"allocated":r,"earned_units":0} for k,r in doc["skill_ranks"].items() if r},
                 carried_g=mass, modifiers={}, rest_seconds=0, rest_until=None)
    view = derived(db,actor)
    require(view["perk_points"]>=0,"starting perk budget exceeded")
    actor["resources"]=dict(view["maxima"])
    return actor, {**budget,"spell_points_remaining":budget["spell_points_available"]-points,
                   "derived":view,"resources":dict(actor["resources"]),"learned_spells":spell_refs,"carried_g":mass,"currency_c":actor["copper"]}


def draft_view(db, ident):
    row=db.execute("select document,draft_revision from creator_draft where id=?",(label(ident),)).fetchone()
    require(row,"unknown draft")
    doc=json.loads(row[0])
    result={"document":doc,"draft_revision":row[1],"missing":[k for k in DRAFT if k not in doc]}
    if not result["missing"]:
        try: result["review"]=starting_actor(db,doc)[1]
        except (ValueError,KeyError,TypeError) as exc: result["invalid"]=str(exc)
    result["confirmable"]="review" in result
    return result


# Section 2 (ancestries): each trait below has its consumer in ancestry.py (surroundings, incidental_harm, hold_breath).
ANCESTRY_NATIVE_TRAITS = frozenset({
    ("ancestry.draconic","scaled-extremities"),("ancestry.elf","twilight-sight"),("ancestry.halfling","small-passage"),
    ("ancestry.human","acclimation"),("ancestry.riverborn","breath-control")})


def heritage_options(db, allowed):
    from .ancestry import options
    return options(db, allowed)


def creator_choices(db, ident):
    doc=draft_view(db,ident)["document"]
    origin=record(db,doc["origin"],{"origin"}) if "origin" in doc else {}
    pool=[]
    if doc.get("aptitude")=="Kindled" and "INT" in doc.get("stats",{}):
        for ref in background_spells(db,{"spells":origin.get("spells",[])},doc["aptitude"],doc.get("affinities",[])):
            data=record(db,ref,{"spell"})
            if data["tier"]<=3 and data["int_gate"]<=doc["stats"]["INT"] and not data["requirements"]:
                pool.append(ref)
    from .people import packages
    return {"gear_packages":packages(db),"level":[1,2,3,4],"attributes":ATTRIBUTES,"aptitudes":["Kindled","Unkindled"],
            "currents":CURRENTS if doc.get("aptitude")=="Kindled" else [],
            "ancestry":origin.get("ancestries",[]),"place":origin.get("places",[]),
            "ancestry_options":heritage_options(db,origin.get("ancestries",[])),
            "starting_gear":origin.get("gear",[]),"background_spell_pool":pool}


def load(db, ident):
    row=db.execute("select document from actor where id=?",(label(ident),)).fetchone()
    require(row,"unknown character")
    return json.loads(row[0])


def skill_rank(progress):
    floor=SKILL_THRESHOLDS[progress["allocated"]]*3600
    return bisect_right(SKILL_THRESHOLDS,(floor+progress["earned_units"])//3600)-1


def rank_range(progress):
    rank=skill_rank(progress)
    return rank,rank


def sheet(db, ident):
    actor=load(db,ident)
    conditions=[dict(row) for row in db.execute("select id,kind,cause,source,expiry from condition_instance where target=?",(ident,))]
    if db.execute("PRAGMA user_version").fetchone()[0]>=8:
        from . import atlas
        if atlas.presence(db,ident)["kind"]=="travel":
            actor["place"]=None
    return {**actor, "cash_position":liabilities.summary(db, ident, actor["copper"]), "conditions":conditions,**derived(db,actor),"recoverable_hp":max(0,derived(db,actor)["maxima"]["hp"]-actor.get("vitality",0)),"id":ident,"skills":{
        name:{**progress,"total_sxp_units":SKILL_THRESHOLDS[progress["allocated"]]*3600+progress["earned_units"],"rank_range":rank_range(progress)} for name,progress in actor["skills"].items()},
        "spellbook":spellbook(db,actor)}


def mastery_stage(actor,ref):
    units=actor.get("mastery",{}).get(ref["id"],0)
    return "Mastered" if units>=60*3600 else "Refined" if units>=20*3600 else "Learned"


# Integration (B4/B11): free-MP ceiling, regeneration, clamp, payment, transfer, ritual reservation and capture use
# mana_ceiling/spendable_mp. Advertised after the native combined tests (test_integration).
CAPTURE_ESCROW_V1=True


def mana_ceiling(db,actor):
    """Integration (A-I6 + B11): the recoverable upper bound of free current MP: the actual maximum less open
    production capture escrow (already withheld). A ritual reservation is not debited and so never lowers it."""
    from .professions import free_mana_ceiling
    return free_mana_ceiling(db,actor)


def spendable_mp(actor):
    """Free current MP: current MP less a ritual's reservation (reserved, not yet debited). None without mana."""
    mp=actor["resources"]["mp"]
    return None if mp is None else max(0,mp-actor.get("ritual",{}).get("cost",0))


def clamp(db,actor,ident):
    previous_hp=actor["resources"]["hp"]
    if "consumable.endurance_elixir" in actor["modifiers"]:   # an in-flight copy may predate an expiry (B6)
        from .professions import sync_endurance
        sync_endurance(db,ident,actor)
    maxima=derived(db,actor)["maxima"]
    maxima["mp"]=mana_ceiling(db,actor)   # the actual maximum less any withheld capture escrow, counted once
    maxima["hp"]=max(0,maxima["hp"]-actor.get("vitality",0))
    for pool,cap in maxima.items():
        actor["resources"][pool]=None if cap is None else min(actor["resources"][pool],cap)
    if previous_hp>0 and actor["resources"]["hp"]==0:
        from .encounter import set_life
        set_life(db,ident,actor,"stable")


def spellbook(db,actor):
    natural=actor["stats"]["INT"]
    effective=derived(db,actor)["effective"]["INT"]
    result=[]
    for ref in actor["spells"]:
        gate=record(db,ref,{"spell"})["int_gate"]
        result.append({"entry":ref,"mastery":mastery_stage(actor,ref),"mastery_units":actor.get("mastery",{}).get(ref["id"],0),"int_gate":gate,
                       "natural_int_eligible":natural>=gate,"effective_int_eligible":effective>=gate})
    return result


def check_terms(db, action, dm=False, *, cause=None):
    required=("op","actor","attribute","skill","modifier","dc","stakes","public")
    fields(action,required,("advantage","disadvantage","strenuous","context","circumstances","effects","against","sight","concealing","creature_scope","trait_scopes","opening","senses","linked","subject","surroundings","aids"))
    if "strenuous" in action: boolean(action["strenuous"])
    actor=load(db,action["actor"])
    from .encounter import living
    context = action.get("context", "active")
    if context != "active":
        require(dm and context in ("passive_defense","resistance","limited_awareness"), "adjudication required")
        label(action.get("circumstances"))
    living(actor, context == "active")
    known_skill(db,action["skill"],actor["aptitude"])
    progress=actor["skills"].get(action["skill"],{"allocated":0,"earned_units":0})
    from .equipment import impaired_check
    armor_bonus,dis=impaired_check(db,actor,action)
    if action["skill"] == "Concentration" and derived(db, actor)["arcane_status"] != "stable":
        armor_bonus -= 2
    if action["skill"] == "Concentration":
        from .equipment import focus_bonus
        armor_bonus += focus_bonus(db, actor, "concentration")   # no spell named: only an any-current focus applies
    concealing = False
    if "concealing" in action:
        # VIII.2 concealable: advantage on a check to conceal that weapon on the person.
        from .equipment import lot
        line = lot(actor, action["concealing"])
        require(action["skill"] in ("Sleight of Hand", "Stealth") and "concealable" in record(db, line["entry"], {"weapon"}).get("properties", []),
                "not a concealment check with a concealable weapon")
        concealing = True
    enhancements = {}
    trait_bonus, trait_advantage = 0, False
    if "trait_scopes" in action:
        require(dm, "DM adjudication required")
        trait_bonus, trait_advantage, applied = trait_checks(
            db, actor, action["trait_scopes"], action["skill"], action["attribute"], context,
            action.get("against"), cause, enhancements=enhancements)
        from .techniques import spend_claims
        spend_claims(db, action["actor"], actor, applied)
    spell_bonus, advantage = spell_modifiers(db, action, context, cause=cause, enhancements=enhancements)
    spell_bonus += trait_bonus + sum(enhancements.values())
    if "linked" in action or "subject" in action:
        spell_bonus += linked_modifiers(db, action, actor, context)
    advantage = advantage or trait_advantage
    from .equipment import physically_demanding
    from .encounter import protection
    if physically_demanding(action):
        # M8.3 Comfort: the strongest active relief reduces the pain-condition check penalty, never below 0.
        pain = protection(db, action["actor"], "condition:pain")
        spell_bonus -= max(0, pain - protection(db, action["actor"], "relief:pain")) if pain else 0
    from .encounter import sense_penalties
    penalties = sense_penalties(db, action["actor"])
    if "senses" in action or penalties:
        # Round two A5: under an active hostile sense penalty the check's sense reliance is declared; only the
        # adjudicator may declare that a check relies on none of the penalized senses.
        require("senses" in action, "declare the check's sense reliance")
        senses = action["senses"]
        from .spells import SENSES
        require(isinstance(senses, list) and len(set(senses)) == len(senses) and set(senses) <= set(SENSES), "unknown sense reliance")
        require(dm or set(penalties) <= set(senses), "DM adjudication required")
        spell_bonus -= sum(power for sense, power in penalties.items() if sense in senses)
    dreaded = False
    if "sight" in action:
        # O1 holds: unable to see makes a sight-reliant check impossible (the DM calls a nonvisual one instead);
        # misdirection imposes disadvantage on navigation and on locating creatures.
        require(action["sight"] in ("navigation", "locate", "other"), "unknown sight reliance")
        holds = {r[0] for r in db.execute("select kind from condition_instance where target=? and cause='spell'", (action["actor"],))}
        require(not holds & {"unseeing", "nightmare"}, "the creature cannot see")
        dreaded = "misdirected" in holds and action["sight"] in ("navigation", "locate")
        from .encounter import expend_hindered
        dreaded = expend_hindered(db, action["actor"], "dazzled") or dreaded   # venom veil: the next visual check
    from .ancestry import lucky, skill_bonus
    spell_bonus += skill_bonus(actor, action["skill"])
    if "surroundings" in action:
        require(dm, "DM adjudication required")
        from .ancestry import surroundings
        from .techniques import scene_penalties
        change, rest = scene_penalties(db, actor, action)
        spell_bonus += change
        if rest or not action["surroundings"]:
            spell_bonus += surroundings(db, action["actor"], actor, rest, "sight" in action)
    if "aids" in action:
        from .techniques import check_aids
        spell_bonus += check_aids(db, action)
    if "against" in action:
        require(action["against"] in ("intimidation", "fear"), "unknown resisted influence")
        if context == "resistance" and action["against"] == "intimidation":
            from .encounter import expend_dread
            dreaded = expend_dread(db, action["actor"], 2) or dreaded
    from .encounter import expend_hindered
    dreaded = expend_hindered(db, action["actor"]) or dreaded
    if physically_demanding(action):
        dreaded = expend_hindered(db, action["actor"], "numbed") or dreaded   # C3 numbing venom
    floor = 0
    if "creature_scope" in action:   # C3c: an authored creature scope the DM claims covers this check
        from .creatures import scoped
        floor, extra, keen = scoped(db, actor, action["creature_scope"], action["skill"], context, action.get("against"))
        spell_bonus += extra
        advantage = advantage or keen
    dc = action["dc"]
    if "opening" in action:
        # M8.3 Arcane Seal: the DM declares that this check opens a present closed container feature by force or
        # lockpicking; the strongest active seal on it raises the DC.
        require(dm, "DM adjudication required")
        from .features import opening_dc
        dc = opening_dc(db, action["actor"], action["opening"], integer(dc, 1))
    return {**{k:v for k,v in action.items() if k not in ("actor","op","strenuous","context","circumstances","effects","against","sight","concealing","creature_scope","trait_scopes","opening","senses","linked","subject","surroundings","aids")},**({"lucky":True} if lucky(actor) else {}),"dc":dc,"modifier":action["modifier"]+armor_bonus+spell_bonus,"advantage":action.get("advantage",False) or advantage or concealing,"disadvantage":action.get("disadvantage",False) or dis or dreaded,"op":"check","kind":"skill",
            "attribute_modifier":derived(db,actor)["effective"][action["attribute"]],"proficiency":max(skill_rank(progress),floor)}


def spell_modifiers(db, action, context, *, cause=None, enhancements=None):
    """Active check-modifier effects the declaring party claims apply. The engine verifies the effect is on this
    actor, covers this skill and context, and does not stack; the authored circumstance is the adjudicator's."""
    ids = action.get("effects", [])
    require(isinstance(ids, list) and len(ids) <= 8 and len(set(ids)) == len(ids), "invalid effect claims")
    from .catalogue_map import spell_program
    from .encounter import stop_effect
    bonus, advantage, spells, groups = 0, False, set(), set()
    for ident in ids:
        row = db.execute("select * from effect where id=? and channel like 'check:%'", (label(ident),)).fetchone()
        source = db.execute("select place from feature where effect=?", (ident,)).fetchone() if row else None
        if source:   # a fixed source (sanctuary incense) serves whoever is there, and nobody who has left
            from .features import where
            require(where(db, action["actor"]) == source["place"], "the source is not here")
        else:
            require(row and row["target"] == action["actor"], "effect does not apply to this actor")
        require(row, "effect does not apply to this actor")
        ref = {"id": row["spell"], "version": row["version"]}
        if row["spell"].startswith("consumable."):
            from .catalogue_map import consumable_program
            scope = consumable_program(ref, record(db, ref, {"consumable"}))["scopes"][row["channel"][6:]]
        elif row["spell"].startswith("enchant."):
            from .enchanting import scope_of
            scope = scope_of(row["channel"])
        else:
            scope = spell_program(ref, record(db, ref, {"spell"}))["scopes"][row["channel"][6:]]
        # Quiet Mind's pinned magical-fear bonus has the same condition and capability as Steady Heart.
        # Broader fear or resistance programs keep their authored scope and independent lifetime.
        shared_fear = (enhancements is not None and cause == "supernatural_fear"
                       and row["spell"] == "consumable.quiet_mind" and row["channel"] == "check:magical_fear")
        if not shared_fear:
            require(row["spell"] not in spells and scope.get("exclusive", row["spell"]) not in groups,
                    "these effects do not stack")
            spells.add(row["spell"]); groups.add(scope.get("exclusive", row["spell"]))
        require(scope["skills"] == ["any"] or action["skill"] in scope["skills"], "effect does not cover this skill")
        require(context in scope["contexts"], "effect does not cover this kind of check")
        if shared_fear:
            from .bindings import FEAR_CAPABILITY
            enhancements[FEAR_CAPABILITY] = max(enhancements.get(FEAR_CAPABILITY, 0), row["power"])
        elif scope["grant"] == "advantage": advantage = True
        else: bonus += row["power"]
        if scope["use"] == "once": stop_effect(db, ident)
    return bonus, advantage


def linked_modifiers(db, action, actor, context):
    """Round two A7: a linked-check benefit attaches to its named subject (a patient here; a workpiece through the
    production call site) and to the native qualifying check; any actor present working on that subject may claim
    it. The engine verifies the subject, skill and context; the qualifying purpose is the adjudicator's. Identical
    benefits never stack (the strongest applies); a one-use benefit is consumed by this legal roll."""
    ids, subject = action.get("linked"), action.get("subject")
    require(isinstance(ids, list) and 0 < len(ids) <= 8 and len(set(ids)) == len(ids) and subject is not None, "declare the linked benefits and their subject")
    load(db, label(subject))   # refuses an unknown subject
    from .atlas import colocated
    require(subject == action["actor"] or colocated(db, [action["actor"], subject]), "the subject is not present")
    from .catalogue_map import spell_program
    from .encounter import stop_effect
    best = {}
    for ident in ids:
        row = db.execute("select * from effect where id=? and channel like 'linked:%'", (label(ident),)).fetchone()
        require(row and row["target"] == subject, "the linked benefit is not on this subject")
        ref = {"id": row["spell"], "version": row["version"]}
        if row["spell"].startswith("enchant."):
            from .enchanting import scope_of
            scope = scope_of(row["channel"])
        else: scope = spell_program(ref, record(db, ref, {"spell"}))["scopes"][row["channel"][7:]]
        require(scope["skills"] == ["any"] or action["skill"] in scope["skills"], "effect does not cover this skill")
        require(context in scope["contexts"], "effect does not cover this kind of check")
        group = scope.get("exclusive", row["spell"])
        if group in best: require(False, "these effects do not stack")
        best[group] = (row["power"], ident, scope["use"])
    for _, ident, use in best.values():
        if use == "once": stop_effect(db, ident)
    return sum(power for power, _, _ in best.values())


def unique_award(db, ident, source, track):
    """QA-002: a reused source is an ordinary refusal before any change; the table constraints remain as the
    backstop (per actor and track; bonus-perk sources are unique across actors)."""
    label(source)
    taken = db.execute("select 1 from character_award where source=? and track=? and (actor_id=? or track='bonus_perk')",
                       (source, track, ident)).fetchone()
    require(not taken, "award source already used")
    db.execute("insert into character_award values(?,?,?)",(ident,source,track))


def respec_plan(db, actor, q, ident=None):
    mode=q["mode"]
    require(mode in ("individual","perks","attributes","complete"),"unknown respec type")
    required=["mode"]
    if mode=="individual": required.append("remove")
    if mode in ("attributes","complete"): required.append("stats")
    fields(q,required)
    level=derived(db,actor)["level"]
    perks=list(actor["perks"])
    if mode=="individual":
        remove=q["remove"]
        distinct(remove)
        require(remove and all(r in perks for r in remove),"choose owned perks")
        perks=[r for r in perks if r not in remove]
        cost=5000*len(remove)
    else:
        cost={"perks":25,"attributes":50,"complete":75}[mode]*level**2
        if mode in ("perks","complete"): perks=[]
    stats=q.get("stats",actor["stats"])
    selected=list(q.get("remove",[]))
    while True:
        valid=[]
        for ref in perks:
            p=record(db,ref,{"perk"})
            if all(stats[k]>=v for k,v in p["natural_minima"].items()) and all(dep in perks for dep in p["prerequisites"]):
                valid.append(ref)
        if valid==perks: break
        perks=valid
    removed=[r for r in actor["perks"] if r not in perks]
    refund=sum(record(db,r,{"perk"})["point_cost"] for r in removed)
    test={**actor,"stats":stats,"perks":perks}
    updated=derived(db,test)
    require(updated["attribute_points"]>=0,"attribute budget exceeded")
    return {"removed":removed,"selected":selected,"refunded_points":refund,
            "cheaper_full_perk_reset_c":25*level**2 if mode=="individual" and 25*level**2<cost else None,
            "price_c":cost,"affordable":liabilities.available(db, ident, actor["copper"])>=cost,"stats":stats,"perks":perks,
            "attribute_points":updated["attribute_points"],"perk_points":updated["perk_points"]}


def dispatch(db,a,rev,rng,aid,slot):
    op=a["op"]
    ident=identifier(a["actor"])
    if op=="suggest_start":
        fields(a,("op","actor","field"))
        choices=creator_choices(db,ident)
        key=a["field"]
        require(key in ("ancestry","place","level"),"unsupported random selection")
        options=choices[key]
        require(options,"no eligible choices")
        face=rng.randint(1,len(options))
        result={"field":key,"suggestion":options[face-1],"faces":[face],"sides":len(options)}
        db.execute("insert into dice values(?,?,?,?)",(aid,slot,kernel.encode({"field":key,"options":options}),kernel.encode(result)))
        return result
    if op=="edit_draft":
        fields(a,("op","actor","changes"))
        fields(a["changes"],(),DRAFT+DRAFT_OPTIONAL)
        require(not db.execute("select 1 from actor where id=?",(ident,)).fetchone(),"already confirmed")
        row=db.execute("select document from creator_draft where id=?",(ident,)).fetchone()
        doc=json.loads(row[0]) if row else {}
        doc.update(a["changes"])
        validate_draft_fields(doc)
        db.execute("insert into creator_draft values(?,?,?) on conflict(id) do update set document=excluded.document,draft_revision=excluded.draft_revision",
                   (ident,kernel.encode(doc),rev))
        return {"draft_revision":rev}
    if op=="confirm_draft":
        fields(a,("op","actor","draft_revision","confirm"))
        require(a["confirm"] is True,"explicit confirmation required")
        result=draft_view(db,ident)
        require(result["confirmable"] and result["draft_revision"]<rev and result["draft_revision"]==integer(a["draft_revision"]),
                "draft changed, incomplete or invalid")
        actor,_=starting_actor(db,result["document"])
        db.execute("insert into actor values(?,?)",(ident,kernel.encode(actor)))
        if db.execute("SELECT 1 FROM canon WHERE id=?",(actor["place"]["id"],)).fetchone():
            from . import atlas
            require(atlas.accessible(db,actor["place"]["id"]),"closed starting place")
            atlas.discover(db,ident,actor["place"]["id"],"discovered",basis="starting location")
        db.execute("delete from creator_draft where id=?",(ident,))
        return {"created":ident}
    if op=="encounter":
        fields(a,("op","actor","active"))
        actor=load(db,ident)
        require(not db.execute("select 1 from battle").fetchone(),"managed battle in progress")
        actor["rest_until"]=None
        db.execute("update actor set document=? where id=?",(kernel.encode(actor),ident))
        from . import limited
        was=limited.guard_active(db)
        if not boolean(a["active"]):
            from .creatures import end_encounter
            end_encounter(db)   # R-M8-09(b): the scene's end ends its unspent riders
            if was: limited.end_encounter(db)   # M8.2: its limited uses and defeat history end with it
        elif not was: limited.begin_encounter(db)   # a new encounter identity only when the guard rises
        db.execute("update encounter_guard set active=?",(boolean(a["active"]),))
        return {"encounter_active":a["active"]}
    actor=load(db,ident)
    require(actor.get("life","alive")!="dead","true death is irreversible")
    if op!="rest": require(actor["resources"]["hp"]>0,"actor incapacitated")
    require("creature" not in actor and "npc" not in actor or op in ("spend_resource","rest"),"creatures do not progress as characters")
    before=derived(db,actor)
    result={}
    if op=="award_xp":
        fields(a,("op","actor","amount","source","reason"))
        label(a["reason"])
        unique_award(db,ident,a["source"],"xp")
        actor["xp"]=integer(actor["xp"]+integer(a["amount"],1))
        result["level"]=derived(db,actor)["level"]
    elif op=="bonus_perk":
        fields(a,("op","actor","source","category","points"))
        maximum=BONUSES[a["category"]]
        n=integer(a["points"],maximum if a["category"].startswith("tome_") else 1,maximum)
        unique_award(db,ident,a["source"],"bonus_perk")
        actor["bonus_points"]+=n
        result["awarded"]=n
    elif op in ("award_skill","train"):
        timed=op=="train"
        fields(a,("op","actor","skill","source","reason","method","seconds") if timed else
                 ("op","actor","skill","source","reason","difficulty"))
        name=a["skill"]
        known_skill(db,name,actor["aptitude"])
        label(a["reason"])
        unique_award(db,ident,a["source"],"skill:"+name)
        if timed:
            seconds=integer(a["seconds"],1)
            start=kernel.state(db)["seconds"]
            if a["method"]=="study" and not db.execute("select active from encounter_guard").fetchone()[0]:
                from .encounter import timed_activity
                result,_=timed_activity(db,ident,actor,seconds,True)
            else:
                from .encounter import hold
                result=hold(db,[(ident,actor)],seconds)
            from .techniques import study_units
            units=study_units(db,actor,a["method"],name,(result["seconds"]-start)*TRAINING[a["method"]])
            actor["rest_until"]=None
        else: units=3600*AWARDS[a["difficulty"]]
        progress=actor["skills"].setdefault(name,{"allocated":0,"earned_units":0})
        old=skill_rank(progress)
        progress["earned_units"]+=units
        if skill_rank(progress)>old: result["rank"]=skill_rank(progress)
    elif op=="raise_attribute":
        fields(a,("op","actor","attribute","points"))
        points=integer(a["points"],1,before["attribute_points"])
        name=a["attribute"]
        actor["stats"][name]=integer(actor["stats"][name]+points,-3,7)
        result["natural"]=actor["stats"][name]
    elif op=="fixture_modifier":
        fields(a,("op","actor","source","adjustment"))
        source=label(a["source"])
        fields(a["adjustment"],(),ATTRIBUTES)
        if a["adjustment"]:
            actor["modifiers"][source]={k:integer(v,-99,99) for k,v in a["adjustment"].items()}
        else:
            require(source in actor["modifiers"],"unknown fixture modifier")
            del actor["modifiers"][source]
        updated=derived(db,actor)
        result["effective"]=updated["effective"]
    elif op=="buy_perk":
        fields(a,("op","actor","entry"))
        actor["perks"].append(a["entry"])
        remaining=derived(db,actor)["perk_points"]
        require(remaining>=0,"insufficient perk points")
        result["perk_points"]=remaining
    elif op=="respec":
        fields(a,("op","actor","plan","accept_price_c"),("confirmed_quote",))
        require(not db.execute("select active from encounter_guard").fetchone()[0],"encounter unresolved")
        plan=respec_plan(db,actor,a["plan"],ident)
        require(plan["affordable"] and integer(a["accept_price_c"])==plan["price_c"],"insufficient funds or unaccepted quote")
        if a["plan"]["mode"] in ("individual","attributes") and any(r not in plan["selected"] for r in plan["removed"]):
            require(a.get("confirmed_quote")==plan,"review and confirm the complete cascade quote")
        actor.update(stats=plan["stats"],perks=plan["perks"],copper=actor["copper"]-plan["price_c"])
        result={"charged_c":plan["price_c"],"remaining_c":actor["copper"]}
    elif op=="spend_resource":
        fields(a,("op","actor","pool","amount","reason"))
        label(a["reason"])
        pool=a["pool"]
        current=actor["resources"][pool]
        require(current is not None,"pool unavailable")
        amount=integer(a["amount"],1,current)
        require(pool!="hp" or current>amount,"zero HP requires injury handler M3")
        # QA-P2-05: a voluntary spend cannot draw on MP an open ritual has reserved.
        require(pool!="mp" or amount<=spendable_mp(actor),"insufficient unreserved mana")
        actor["resources"][pool]-=amount
        actor["rest_until"]=None
        result={"pool":pool,"remaining":current-amount}
    elif op=="rest":
        fields(a,("op","actor","seconds","safe"),("release_concentration","injury_recovery_limit",))
        require(a["safe"] is True and not db.execute("select active from encounter_guard").fetchone()[0],"safe rest required")
        from .encounter import maintained, stop_concentration
        require(actor.get("life","alive") not in ("dying","dead"),"medical resolution required before rest")
        if maintained(db,ident):
            require(a.get("release_concentration") is True,"choose whether to end concentration before resting")
            stop_concentration(db,ident)
        start=kernel.state(db)["seconds"]
        previous=actor["rest_seconds"] if start==actor["rest_until"] else 0
        # Round two A8: the rest advances block by block. A pending rest benefit (recovery effect) present when an
        # uninterrupted eight-hour block starts is reserved for that block, so it cannot expire mid-block; its dice
        # resolve once when the block completes. An interrupted rest drops the reservation (the effect itself is
        # not extended).
        from .encounter import Rolls, stop_effect
        rolls=Rolls(rng)
        origin=start-previous
        reserved=actor.pop("rest_reserved",None)
        if not previous: reserved=None   # an interrupted rest cancels the reservation
        end=start+integer(a["seconds"],1)
        t=start;notices=[];bonus=0
        while True:
            block=origin+(t-origin)//28800*28800
            if t==block and (reserved is None or reserved["block"]!=block):
                reserved={"block":block,"benefits":[dict(id=r[0],spell=r[1],channel=r[2],power=r[3]) for r in db.execute(
                    "select id,spell,channel,power from effect where target=? and substr(channel,1,9)='recovery:' order by id",(ident,))]}
                from .workings import rest_benefit
                reserved["benefits"]+=rest_benefit(db,ident)
            if reserved is not None and reserved["block"]!=block: reserved=None
            stop=min(end,block+28800)
            from .encounter import hold
            result=hold(db,[(ident,actor)],stop-t)
            notices+=result["notices"];t=result["seconds"]
            if t==block+28800 and reserved is not None:
                for b in reserved["benefits"]:
                    count,sides=map(int,b["channel"][9:].split("d"))
                    bonus+=max(0,rolls.dice("Rest recovery: "+b["spell"],count,sides,b["power"]))
                    if db.execute("select 1 from effect where id=? and substr(channel,1,9)='recovery:'",(b["id"],)).fetchone():   # a place serves again
                        # stop_effect writes the stored document: compose it with this rest's in-flight state
                        from .encounter import save
                        save(db,ident,actor); stop_effect(db,b["id"]); actor.clear(); actor.update(load(db,ident))
                reserved=None
            if t<stop or result["decision_required"] or t>=end or db.execute("SELECT 1 FROM pending LIMIT 1").fetchone(): break
        result["notices"]=notices
        if reserved and reserved["benefits"]: actor["rest_reserved"]=reserved
        if rolls.records:
            db.execute("insert into dice values(?,?,?,?)",(aid,slot,kernel.encode(a),kernel.encode(rolls.records)))
            result["recovery_rolls"]=[r["total"] for r in rolls.records]
        duration=previous+result["seconds"]-start
        pools=actor["resources"]
        maxima=before["maxima"]
        # Efficient Exertion: full SP after 5 minutes of safe rest instead of 10.
        if duration>=min([600]+perk_effects(db,actor).get("sp_rest_seconds",[])): pools["sp"]=maxima["sp"]
        blocks=duration//28800-previous//28800
        if blocks: actor["vitality"]=0
        from .limited import complete_rest
        complete_rest(db,ident,blocks)   # M8.2: a completed safe eight-hour rest block starts a new rest cycle
        # Rapid Recovery / Seasoned Body: each perk's share of normal maximum HP is rounded down on its own.
        extra=sum(maxima["hp"]*pct//100 for pct in perk_values(db,actor["perks"],"rest_hp_pct"))
        recovery=blocks*((maxima["hp"]+1)//2+extra)+bonus   # A8: inside the injury limit and the D02 ceiling below
        if blocks and actor.get("wounds"):
            require("injury_recovery_limit" in a,"D02: declare injury-limited recovery")
            recovery=min(recovery,integer(a["injury_recovery_limit"]))
        if "creature" in actor:
            from .creatures import terms as creature_terms
            if not creature_terms(db,actor)["living"]: recovery=0   # R-M8-08 (c): no natural healing without a living body
        pools["hp"]=min(max(0,maxima["hp"]-actor.get("vitality",0)),pools["hp"]+recovery)
        if pools["mp"] is not None:
            from .encounter import recover_mana
            recover_mana(db,actor,result["seconds"]-start,before)
            if blocks: pools["mp"]=mana_ceiling(db,actor)
        if pools["hp"]>0: actor["life"]="alive"
        actor.update(rest_seconds=duration,rest_until=result["seconds"])
        result["resources"]=dict(pools)
    clamp(db,actor,ident)
    if op=="rest" and "resources" in result:
        result["resources"]=dict(actor["resources"])   # QA-P2-14: the committed, post-clamp values
    validate_actor(db,ident,actor)
    from .overload import sync
    sync(db, ident, actor)
    db.execute("update actor set document=? where id=?",(kernel.encode(actor),ident))
    return result


def migrate(source, destination, expected=1):
    """Upgrade a verified legacy snapshot in a fresh destination."""
    import os
    import sqlite3
    import tempfile
    from pathlib import Path
    from .portable import validate
    src=Path(source).resolve()
    dst=Path(destination).resolve()
    require(not dst.exists(),"migration requires a fresh destination")
    old=sqlite3.connect(src.as_uri()+"?mode=ro",uri=True)
    try:
        with tempfile.TemporaryDirectory(dir=dst.parent) as scratch:
            copy=Path(scratch)/"state.sqlite"
            new=sqlite3.connect(copy)
            try:
                old.backup(new)
                new.execute("pragma foreign_keys=on")
                new.row_factory=sqlite3.Row
                require(new.execute("pragma application_id").fetchone()[0]==0x434C4631 and
                        new.execute("pragma user_version").fetchone()[0]==expected,"incorrect migration source schema")
                original=validate(new,migrating=True)
                if expected==1: new.executescript((kernel.ROOT/"engine/character-schema.sql").read_text())
                if expected<=2: new.executescript((kernel.ROOT/"engine/combat-schema.sql").read_text())
                from .adjudication import upgrade
                if expected<4: upgrade(new)
                if expected < 5:
                    new.executescript((kernel.ROOT/"engine/settlement-schema.sql").read_text())
                if expected < 6:
                    new.executescript((kernel.ROOT/"engine/m5-schema.sql").read_text())
                    liabilities.migrate(new)
                    from .overload import sync
                    for who, document in new.execute("SELECT id,document FROM actor"):
                        sync(new, who, json.loads(document))
                    new.commit()
                    from .equipment import apply_prices
                    apply_prices(new)
                from . import accounts, social
                if expected < 7:
                    new.executescript((kernel.ROOT/"engine/m6-schema.sql").read_text())
                    for row in new.execute("SELECT * FROM posting"):
                        for side in ("debit", "credit"):
                            if row[side] is not None:
                                accounts.accumulate(new, row[side], side, row["category"], int(row["amount"]))
                    social.audit(new, migrate=True)
                    new.commit()
                if expected < 8:
                    new.executescript((kernel.ROOT/"engine/m61-schema.sql").read_text())
                    from . import atlas
                    atlas.upgrade(new)
                from . import limited
                limited.upgrade(new)   # M8.2 schema 9: no limited-use history exists in a legacy save
                from . import features
                features.upgrade(new)   # M8.3 schema 10: a legacy save holds no destructible restraint
                from . import antimagic
                antimagic.upgrade(new)   # round two schema 11: a legacy save holds no pinned opposition basis
                from . import timeline
                reviews=timeline.queue_legacy_review(new)
                new.commit()
                require(original==validate(new),"migration altered resume state")
            finally: new.close()
            os.link(copy,dst)
    finally: old.close()
    return {"schema":11,"resume":original,"migration_review":reviews}


def validate_saved_characters(db):
    """Full checks at transfer boundaries. Ordinary turns load only the actor involved."""
    for row in db.execute("select id,document from actor"):
        actor=json.loads(row["document"])
        validate_actor(db,row["id"],actor)
    for row in db.execute("select id,document,draft_revision from creator_draft"):
        identifier(row[0]); validate_draft_fields(json.loads(row[1]))
        integer(row[2],1,kernel.state(db)["revision"])
        require(not db.execute("select 1 from actor where id=?",(row[0],)).fetchone(),"actor also has open draft")


def validate_draft_fields(doc):
    fields(doc,(),DRAFT+DRAFT_OPTIONAL)
    if "ancestry_choices" in doc: require(isinstance(doc["ancestry_choices"],dict),"invalid ancestry choices")
    if "affinities" in doc:
        aff=doc["affinities"]
        require(isinstance(aff,list) and len(aff)<=2 and all(x in CURRENTS for x in aff) and len(aff)==len(set(aff)),"invalid draft affinities")
    for key in ("spells","perks"):
        if key in doc:
            distinct(doc[key])
            for ref in doc[key]:
                fields(ref,("id","version")); identifier(ref["id"]);integer(ref["version"],1)
    if "stats" in doc:
        fields(doc["stats"],(),ATTRIBUTES)
        for n in doc["stats"].values(): integer(n,-3,3)



def npc_name(db,ref):
    """The authored name of a world or catalogue NPC."""
    data=record(db,ref,{"npc"})
    return label(data["name"] if "name" in data else kernel.lookup(db,ref["id"],ref["version"])["name"],200)


def validate_npc(db,ident,actor):
    """A simple NPC sheet (commerce.npc_sheet) holds goods, coin and duties. It never claims an authored ability."""
    fields(actor["npc"],("id","version"))
    require(ident==actor["npc"]["id"] and "creature" not in actor and actor["profile"]=={"name":npc_name(db,actor["npc"])},"NPC identity mismatch")
    require(not any(actor["stats"].values()) and not actor["skills"] and not actor["perks"] and not actor["spells"]
            and actor["aptitude"]=="Unkindled" and actor["xp"]==0 and actor["bonus_points"]==0,"a simple NPC sheet claims no ability")


def validate_actor(db,ident,actor):
    identifier(ident)
    if "creature" in actor:  # M8E: a pinned archetype sheet, not a created character
        from .creatures import validate
        validate(db,ident,actor)
    fields(actor["stats"],ATTRIBUTES)
    for n in actor["stats"].values(): integer(n,-3,7)
    for source,adj in actor["modifiers"].items():
        label(source)
        fields(adj,(),ATTRIBUTES)
        for n in adj.values(): integer(n,-99,99)
    aff=actor["affinities"]
    require(isinstance(aff,list) and all(a in CURRENTS for a in aff) and len(set(aff))==len(aff),"invalid affinities")
    require((actor["aptitude"]=="Kindled" and (aff or "creature" in actor)) or (actor["aptitude"]=="Unkindled" and not aff and not actor["spells"]),"aptitude conflict")
    distinct(actor["spells"])
    from . import equipment,professions
    equipment.validate(db,actor)
    professions.validate_projects(db,actor)
    if "assigned_work" in actor:
        require(actor.get("life","alive") == "alive" and actor["resources"]["hp"] > 0, "incapable worker assigned")
        work=actor["assigned_work"]
        scheduled=db.execute("select due,decision,visible,resolved from scheduled where id=?",(professions.queue_id(ident,work["project"]),)).fetchone()
        require(scheduled and tuple(scheduled)==(work["due"],0,0,0),"missing scheduled production interval")
    integer(actor["rest_seconds"])
    if actor["rest_until"] is not None:
        integer(actor["rest_until"],actor["rest_seconds"],kernel.state(db)["seconds"])
    fields(actor["resources"],("hp","mp","sp"))
    integer(actor.get("vitality",0))
    for name,amount in actor.get("charges",{}).items():
        matches=[g for g in actor["gear"] if equipment.identity(g)==name]
        require(len(matches)==1 and matches[0]["count"]==1,"reservoir requires individual ownership")
        integer(amount,0,record(db,matches[0]["entry"],{"focus"})["reservoir_mp"])
    for name,val in actor.get("mastery",{}).items():
        require(any(r["id"]==name for r in actor["spells"]),"unknown mastered spell")
        integer(val)
    require(actor.get("life","alive") in ("alive","stable","dying","dead"),"invalid life state")
    if "delayed" in actor:
        from .creatures import validate_delayed
        validate_delayed(db,actor["delayed"],actor)
    from .adjudication import validate_life
    validate_life(db,ident,actor)
    for pending in actor.get("pending_learning_awards",[]):
        require(pending["spell"] in actor["spells"] and pending["degree"] in ("exceptional success","extraordinary success"),"invalid learning award")
    for name,item in actor.get("study",{}).items():
        record(db,{"id":name,"version":item["version"]},{"spell"});integer(item["credit"]);integer(item["required"],1)
    if "ritual" in actor:   # round two A1
        r=actor["ritual"]
        fields(r,("spell","cast","attested","cost","started","at","due"))
        require(isinstance(r["cast"],dict) and r["cast"].get("spell")==r["spell"],"invalid ritual cast")
        record(db,r["spell"],{"spell"});integer(r["cost"])
        integer(r["at"],integer(r["started"]),kernel.state(db)["seconds"]);integer(r["due"],r["at"])
        for name in r["attested"]: label(name)
    if "rest_reserved" in actor:   # round two A8
        fields(actor["rest_reserved"],("block","benefits"))
        integer(actor["rest_reserved"]["block"])
        for b in actor["rest_reserved"]["benefits"]:
            fields(b,("id","spell","channel","power"));label(b["id"]);label(b["spell"]);integer(b["power"],-99,99)
            require(b["channel"].startswith("recovery:"),"invalid reserved rest benefit")
    for project,item in actor.get("research",{}).items():
        identifier(project);integer(item["next"],0,5);integer(item["elapsed"]);integer(item.get("extra",0))
        require(("mundane" in item)!=("spell" in item),"invalid research subject")
        if "spell" in item: record(db,item["spell"],{"spell"})
        else: fields(item["mundane"],("topic","skill","hours"));integer(item["mundane"]["hours"],1,1000)
    from .techniques import validate as validate_techniques
    validate_techniques(db,actor)
    if "ghost_edge" in actor: label(actor["ghost_edge"])   # the encounter whose first melee attack is spent
    if "npc" in actor: validate_npc(db,ident,actor)
    elif "creature" not in actor:
        fields(actor["profile"],PROFILE)
        for key,value in actor["profile"].items():
            if key=="age": integer(value)
            else: label(value,4000)
    for wound in actor.get("wounds",[]): require(wound in ("acute","hemorrhage","structural","catastrophic"),"invalid wound")
    if db.execute("pragma user_version").fetchone()[0]>=4:
        injuries=actor.get("injuries",[])
        require(len({x["id"] for x in injuries})==len(injuries),"duplicate injury id")
        for injury in injuries:
            fields(injury,("id","type","location","severity","threat","structural"))
            for value in injury.values(): label(value)
        require(actor.get("wounds",[])==[i["type"] for i in injuries],"injury record mismatch")
    integer(actor.get("mana_seconds",0),0,3599)
    view=derived(db,actor)
    creature="creature" in actor or "npc" in actor
    if "acclimated" in actor:
        from .ancestry import validate_acclimated
        validate_acclimated(db,actor)
    if "ancestry_used" in actor:
        from .ancestry import validate_used
        validate_used(db,ident,actor)
    require(creature or view["attribute_points"]>=0 and view["perk_points"]>=0,"invalid saved budgets")
    require(actor["aptitude"] in ("Kindled","Unkindled"),"invalid saved aptitude")
    require(type(actor["copper"]) is int and actor["copper"] >= 0, "invalid copper")
    integer(actor["bonus_points"])
    for key,maximum in view["maxima"].items():
        current=actor["resources"][key]
        if maximum is None: require(current is None,"unavailable resource")
        else: integer(current,0,maximum)
    for name,progress in actor["skills"].items():
        fields(progress,("allocated","earned_units"),("sevenths",))
        integer(progress.get("sevenths",0),0,6)
        known_skill(db,name,actor["aptitude"])
        integer(progress["allocated"],0,3)
        integer(progress["earned_units"])
    if not creature:
        record(db,actor["origin"],{"origin"})
        from . import ancestry as heritage
        if heritage.authored(record(db,actor["ancestry"],{"ancestry"})): heritage.restored(db,actor)
        else: require("ancestry_selection" not in actor,"unexpected ancestry selection")
    record(db,actor["place"],{"place"})
    for rel in actor["relationships"]:
        fields(rel,("npc","connection")); label(rel["connection"]); record(db,rel["npc"],{"npc"})
    for spell in actor["spells"]:
        record(db,spell,{"spell"})
        for ref in kernel.lookup(db,spell["id"],spell["version"])["dependencies"]:
            if kernel.lookup(db,ref["id"],ref["version"])["kind"]=="spell":
                require(ref in actor["spells"],"missing learned prerequisite")
    require(actor["resources"]["hp"]<=max(0,view["maxima"]["hp"]-actor.get("vitality",0)),"violated vitality ceiling")
