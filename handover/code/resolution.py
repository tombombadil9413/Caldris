"""System II and the standard attack exception in VI."""
from bisect import bisect_right

ATTRIBUTES = ("STR", "AGI", "VIT", "INT", "SPI", "CHA")
CURRENTS = ("Umbra", "Radiance", "Flame", "Frost", "Stone", "Storm", "Verdance", "Arcane")
DEGREES = ("severe failure", "failure", "near success", "success", "exceptional success", "extraordinary success")
SKILL_THRESHOLDS = (0, 25, 75, 175, 375, 775, 1575)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def integer(n, lo=0, hi=2**53-1):
    require(type(n) is int and lo <= n <= hi, "integer outside allowed range")
    return n


def label(s, limit=240):
    require(isinstance(s, str) and 0 < len(s.strip()) <= limit, "invalid or oversized text")
    return s


def identifier(value):
    label(value)
    require(value==value.strip() and all(char.isprintable() for char in value),"invalid identifier")
    return value


def fields(obj, required, optional=()):
    require(isinstance(obj,dict), "missing or unexpected fields: an object is required")
    missing, extra = set(required)-obj.keys(), obj.keys()-set(required)-set(optional)
    if missing or extra:   # names only, never values, so that a refused request can be corrected
        parts = [f"{word} {', '.join(sorted(map(str,names))[:12])}"[:200] for word, names in (("missing", missing), ("unexpected", extra)) if names]
        inside = "" if "op" in obj else " (inside the object holding %s)" % (", ".join(sorted(map(str, obj)))[:200] or "nothing")
        raise ValueError("missing or unexpected fields: " + "; ".join(parts) + inside)


def boolean(value):
    require(type(value) is bool, "boolean required")
    return value


def outcome(face, total, dc, kind):
    margin = total - dc
    if kind == "attack":
        return {"hit":margin >= 0, "double_base_dice":face == 20 and margin >= 0}
    degree = bisect_right((-10,-5,-1,4,9), margin-1)
    adjusted = min(5,max(0,degree + (face == 20) - (face == 1)))
    return {"margin":margin,"met_dc":margin>=0,"degree":DEGREES[adjusted]}


def check(action, rng):
    fields(action, ("op","kind","attribute","attribute_modifier","proficiency","modifier","dc","stakes","public"), ("advantage","disadvantage","skill","lucky"))
    require(action["kind"] in ("skill","attack"), "unsupported resolution type")
    require(action["attribute"] in ATTRIBUTES, "unknown attribute")
    label(action["stakes"])
    if "skill" in action: label(action["skill"])
    boolean(action["public"])
    bonus = integer(action["attribute_modifier"],-100,100) + integer(action["proficiency"],0,6) + integer(action["modifier"],-1000,1000)
    dc = integer(action["dc"],-1000,1000)
    adv = boolean(action.get("advantage", False))
    dis = boolean(action.get("disadvantage", False))
    faces = [rng.randint(1,20) for _ in range(2 if adv != dis else 1)]
    rerolled = boolean(action.get("lucky", False)) and 1 in faces   # Halfling: each natural 1 is rerolled once
    if rerolled: faces = [rng.randint(1,20) if n==1 else n for n in faces]
    face = max(faces) if adv else min(faces)
    return {**({"lucky_reroll":True} if rerolled else {}),"faces":faces,"selected":face,"bonus":bonus,"dc":dc,"total":face+bonus, **outcome(face,face+bonus,dc,action["kind"])}


def preview(stats, xp, sxp):
    fields(stats, ATTRIBUTES)
    for n in stats.values(): integer(n,-3,7)
    integer(xp); integer(sxp)
    level = max(i for i in range(1,31) if 250*i*(i-1) <= xp)
    return {"level":level,"xp_in_level":xp-250*level*(level-1),"sxp_rank":bisect_right(SKILL_THRESHOLDS,sxp)-1,
            **resource_formulas(stats,stats["SPI"]),"perk_points_from_levels":level+2}


def resource_formulas(effective, natural_spi):
    vit, spi = effective["VIT"], effective["SPI"]
    return {"hp_max":max(8,24+4*vit),"kindled_mp_max":max(0,12+4*spi),"sp_max":max(3,12+3*vit),
            "physical_defense":10+effective["AGI"],"magical_resistance":10+spi,
            "capacity_kg":max(10,40+10*effective["STR"]),"base_arcane_capacity":max(2,10+3*natural_spi)}


def creation_budget(level, stats, aptitude, affinities, skill_ranks, spent_c):
    """Only the approved starting budgets. No character or gear is granted."""
    integer(level,1,4)
    fields(stats,ATTRIBUTES)
    for n in stats.values(): integer(n,-3,3)
    remaining=level+1-sum(stats.values())
    require(remaining>=0,"attribute budget exceeded")
    require(aptitude in ("Kindled","Unkindled"),"invalid aptitude")
    require(isinstance(affinities,list) and all(c in CURRENTS for c in affinities) and len(affinities)==len(set(affinities)), "invalid affinities")
    kindled=aptitude=="Kindled"
    require(len(affinities) in ((1,2) if kindled else (0,)), "invalid starting affinity count")
    require(isinstance(skill_ranks,dict),"skill allocations required")
    used=0
    for name,rank in skill_ranks.items():
        label(name)
        require(kindled or name not in CURRENTS,"current allocation requires Kindled")
        used+=(0,1,3,6)[integer(rank,0,3)]
    skill_budget=8 if kindled else 12
    require(used<=skill_budget,"skill budget exceeded")
    return {"draft":True,"attribute_points_remaining":remaining,"perk_points_available":level+2,
            "skill_points_remaining":skill_budget-used,"spell_points_available":{0:0,1:4,2:2}[len(affinities)],
            "remaining_copper":5000-integer(spent_c,0,5000),"lifetime_xp":250*level*(level-1)}
