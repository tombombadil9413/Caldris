"""Owned lots, item condition and capacity. Quantities use authored sale units."""
import hashlib
import json
import re
from decimal import Decimal
from zipfile import ZipFile
from . import quantities as qty
from . import characters as c
from .resolution import ATTRIBUTES, fields, identifier, integer, require

QUALITIES = ("crude", "poor", "standard", "fine", "superior", "masterwork")
CAPACITY = (1, 3, 6, 10, 16, 24)
DURABILITY_PERCENT = (50, 75, 100, 125, 150, 200)
COAT_SECONDS = 600   # venom_veil: ten minutes or one damaging hit
LEATHER_WAX_SECONDS = 86400
INCIDENTAL_WEAR = {
    "ordinary_heat": ("ordinary", "ordinary_heat"),
    "ordinary_rain": ("ordinary", "ordinary_rain"),
    "exposure_heat": ("exposure", "ordinary_heat"),
    "exposure_rain": ("exposure", "ordinary_rain"),
}
WORN = {"head","neck","shoulders","back","torso","wrists","gloves","fingers","waist","legs","feet"}
HAND = {"left","right","both"}
ON_BODY = HAND | WORN | {"carried","pouch","backpack"}
FILES = {"weapons":"weapon","armor":"armor","shields":"shield","focuses":"focus",
         "mundane_items":"equipment","materials":"material"}


def import_equipment(db, path):
    from .author import MECH, author_import
    records = []
    with ZipFile(path) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        names = {key+".json" for key in FILES} | {"README.md","validation.json"}
        require(set(manifest["sha256"]) == names and len(archive.namelist()) == len(names)+1, "unexpected equipment package")
        for name in names:
            require(hashlib.sha256(archive.read(name)).hexdigest() == manifest["sha256"][name], "equipment checksum mismatch")
        for file,kind in FILES.items():
            raw=archive.read(file+".json")
            profiles=json.loads(raw)
            exact=json.loads(raw,parse_float=Decimal)
            for src,terms in zip(profiles,exact,strict=True):
                grams = terms.get("unit_weight_kg",terms.get("weight_kg"))*1000
                require(grams == int(grams),"sub-gram mass requires adjudication")
                data = {k:([] if t=="texts" else "See authored equipment profile") for k,t in MECH.items()}
                data.update(mass_g=int(grams),price_c=src["base_price_copper"],profile=src)
                deps = [{"id":src[k],"version":1} for k in ("ammunition_id","default_material_id") if src.get(k)]
                if kind in ("weapon","equipment","material","armor"):
                    data["properties"] = [p.replace("_","-") for p in src.get("properties",[])]
                if kind=="weapon":
                    match = re.fullmatch(r"(\d+)d(\d+)",src["damage_dice"])
                    require(match,"invalid weapon dice")
                    data.update(damage=dict(count=int(match[1]),sides=int(match[2])),damage_type=src["damage_type"])
                if kind in ("armor","shield"):
                    data["min_str"] = src["minimum_strength"]
                    if kind=="armor": data["dr"] = src["base_dr"]
                    else: data["defense"] = src["defense_bonus"]
                if kind=="focus":
                    data.update(function=src["quality_check_function"],reservoir_mp=src["reservoir_capacity"])
                records.append(dict(id=src["id"],version=src["revision"],name=src["name"],kind=kind,
                                    tags=["dm-equipment-draft"],dependencies=deps,data=data))
    require(len({r["id"] for r in records}) == len(records), "duplicate equipment id")
    author_import(db, records + price_revisions(records))
    return {"accepted": len(records)}


def price_revisions(records):
    from copy import deepcopy
    prices = json.loads((c.kernel.ROOT / "catalogues/reference-prices-v2.json").read_text())
    revisions = []
    for record in records:
        key = record["id"]
        if key not in prices:
            continue
        require(record["version"] == 1 and record["data"]["price_c"] == prices[key]["prior"], "reference price conflict")
        updated = deepcopy(record)
        updated["version"] = 2
        updated["data"]["price_c"] = prices[key]["approved"]
        updated["data"]["profile"].update(revision=2, base_price_copper=prices[key]["approved"])
        revisions.append(updated)
    return revisions


def apply_prices(db):
    from .author import author_import
    prices = json.loads((c.kernel.ROOT / "catalogues/reference-prices-v2.json").read_text())
    old = [c.kernel.lookup(db, key, 1) for key in prices if
           db.execute("SELECT 1 FROM head WHERE id=?", (key,)).fetchone()]
    if old:
        author_import(db, price_revisions(old))


def identity(line):
    return line.get("lot",line["entry"]["id"])


def lot(actor, key):
    matches = [line for line in actor["gear"] if identity(line)==key]
    require(len(matches)==1,"unknown inventory lot")
    return matches[0]


def where(line):
    return line.get("location","carried")


def storage(location):
    if location in ON_BODY: return
    group,sep,name = location.partition("/")
    require(group in {"residence","warehouse","vehicle","mount","ground","inside"} and sep and identifier(name),"invalid inventory location")


def active(line):
    return where(line) in HAND | WORN and line.get("condition",1)>0


CLOTH = frozenset({"material.cotton", "material.linen", "material.silk", "material.wool"})


def family(profile):
    """S8-01 (approved): metal replaces metal, wood wood, cloth cloth. Every other material stays as its recipe names it."""
    return "cloth" if profile["id"] in CLOTH else profile["category"] if profile["category"] in ("metal", "wood") else None


def substitution(db, entry, material):
    """The catalogue's own numbers for one item made of another material, relative to its usual one: durability, weight of the
    main material's share alone, enchantment capacity and the exact input. Only an item with a reviewed recipe has them."""
    from fractions import Fraction
    fields(material, ("id", "version"))
    item = c.kernel.lookup(db, entry["id"], entry["version"])["data"]
    usual = item.get("profile", {}).get("default_material_id")
    require(usual and material["id"] != usual, "name another material than the usual one")
    old = c.record(db, {"id": usual, "version": 1}, {"material"})
    new = c.record(db, material, {"material"})
    a, b = old["profile"], new["profile"]
    require(family(a) and family(a) == family(b) and a["unit"] == b["unit"], "metal replaces metal, wood wood and cloth cloth")
    row = db.execute("select body from content where id=? and version=1 and kind='recipe'", ("recipe." + entry["id"],)).fetchone()
    require(row, "no reviewed recipe makes this item")
    inputs = json.loads(row[0])["data"]["inputs"]
    main = next((x for x in inputs if x["entry"]["id"] == usual), None)
    require(main, "no reviewed recipe makes this item from its usual material")
    ratio = lambda key: Fraction(str(b[key])) / Fraction(str(a[key]))
    heavier = ratio("relative_weight_multiplier")
    amount = -(-qty.amount(main) * heavier // 1) if a["unit"] == "kg" else qty.amount(main)   # the same volume, or the same area
    parts = {x["entry"]["id"]: c.record(db, x["entry"], {"material"})["mass_g"] * qty.amount(x) for x in inputs if x["entry"]["id"] != "material.charcoal"}
    share = Fraction(parts[usual], sum(parts.values()))
    return dict(family=family(a), usual=main["entry"], amount=int(amount), durability=ratio("relative_durability_multiplier"),
                capacity=b["item_capacity_adjustment"], mass_g=max(1, int(-(-item["mass_g"] * (1 + share * (heavier - 1)) // 1))),
                copper=(new["price_c"] * int(amount) - old["price_c"] * qty.amount(main)) // qty.SCALE)


def unit_mass(db, line, data=None):
    return substitution(db, line["entry"], line["material"])["mass_g"] if "material" in line else (data or c.record(db, line["entry"], c.GEAR))["mass_g"]


def title(db, line):
    """The item's name, with its material when that is not the usual one."""
    name = c.kernel.lookup(db, line["entry"]["id"], line["entry"]["version"])["name"]
    return c.kernel.lookup(db, line["material"]["id"], line["material"]["version"])["name"] + " " + name if "material" in line else name


def item_info(db,line):
    data = c.record(db,line["entry"],c.GEAR)
    quality = line.get("quality","standard")
    require(quality in QUALITIES,"unknown item quality")
    tier = QUALITIES.index(quality)
    profile = data.get("profile",{})
    base = profile.get("base_durability",data.get("base_durability"))
    # Exact hundredths of a durability point avoid inventing a rounding rule.
    maximum = None if base is None else base*DURABILITY_PERCENT[tier]
    made = substitution(db,line["entry"],line["material"]) if "material" in line else None
    if made and maximum is not None: maximum = int(maximum*made["durability"])
    hp = line.get("condition",maximum)
    if hp is not None:
        require(maximum is not None,"untracked durability")
        integer(hp,0,maximum)
    band = "untracked" if hp is None else "broken" if hp==0 else "severe" if 4*hp<=maximum else "damaged" if 2*hp<=maximum else "worn" if 4*hp<=3*maximum else "excellent"
    adjustment = 0
    if made: adjustment = made["capacity"]
    elif profile.get("default_material_id"):
        mat = c.record(db,{"id":profile["default_material_id"],"version":1},{"material"})
        adjustment = mat["profile"]["item_capacity_adjustment"]
    return dict(quality=quality,maximum=maximum,condition=hp,band=band,penalty={"severe":-2,"damaged":-1}.get(band,0),
                capacity=CAPACITY[tier]+adjustment)


def held(actor,ref):
    lines=[g for g in actor["gear"] if g["entry"]==ref and where(g) in HAND and active(g)]
    require(lines,"usable held item required")
    return lines[0]


def load_band(load,capacity,thresholds,names):
    for threshold,name in zip(thresholds,names):
        if 100*load <= threshold*capacity: return name
    return names[-1]


def energized(db, actor, include_suppressed_load=False):
    from .bindings import definition
    from .enchanting import placed_right
    for line in actor["gear"]:
        if not active(line):
            continue
        for ref in line.get("enchants", []):
            data = definition(db, ref)
            binding = data["binding"]
            worn_effect = binding.get("worn_effect")
            suppressed = line.get("disabled", {}).get(ref["id"])
            if suppressed and not (include_suppressed_load and suppressed == "overload" and "catalogue_source" in data):
                continue
            if worn_effect and where(line) != worn_effect[1]:
                continue
            if binding.get("vessel") == "armor" and where(line) != "torso":
                continue
            if "tool_wear" in binding and where(line) not in HAND:
                continue
            if "form" in binding and not placed_right(db, line, binding["form"]):
                continue
            location = binding.get("reaction_location")
            if (location == "held" and where(line) not in HAND
                    or location == "worn" and where(line) not in WORN):
                continue
            if binding.get("kindled_only") and actor["aptitude"] != "Kindled":
                continue
            if binding.get("energy") and not binding.get("event") and not line.get("energy", {}).get(ref["id"], {}).get("active"):
                continue
            yield line, ref, data


def effects(db, actor):
    strongest = {}
    load = 0
    for line, ref, data in energized(db, actor, include_suppressed_load=True):
        effect = data["binding"]
        if effect["scope"] != "wearer":
            continue
        load += data["wearer_load"]
        if actor.get("relic") == {"lot": identity(line), "enchantment": ref["id"]} and where(line) in WORN:
            load -= min(data["wearer_load"], c.perk_effect(db, actor, "relic_load"))   # Living Relic
        if "attribute" not in effect or ref["id"] in line.get("disabled", {}):
            continue
        family = (effect["attribute"], effect["group"])
        strongest[family] = max(strongest.get(family, 0), effect["bonus"])
    bonuses = {}
    for (attribute, _), value in strongest.items():
        bonuses[attribute] = bonuses.get(attribute, 0) + value
    return bonuses, load


def mass_micrograms(db,actor):
    if not any(where(g).startswith("inside/") for g in actor["gear"]):
        return sum(unit_mass(db,g)*qty.amount(g) for g in actor["gear"] if where(g) in ON_BODY)
    from .enchanting import compartment
    by_key={identity(g):g for g in actor["gear"]}
    weights={};volumes={};total=0
    for g in actor["gear"]:
        data=c.record(db,g["entry"],c.GEAR)
        weight=unit_mass(db,g,data)*qty.amount(g)
        unit=data.get("sale_unit",data.get("profile",{}).get("unit"))
        volume=data.get("volume_ml",{"liter":1000,"m3":1000000}.get(unit))
        if volume is not None: volume*=qty.amount(g)
        loc=where(g);visited={identity(g)}
        spatial=bool(data.get("container",{}).get("spatial"))
        while loc.startswith("inside/"):
            parent=loc[7:]
            require(parent in by_key and parent not in visited,"missing container or containment cycle")
            visited.add(parent)
            bag=by_key[parent]
            limits=c.record(db,bag["entry"],c.GEAR).get("container")
            bound=compartment(db,bag)
            if bound:
                limits=bound
                # No catalogue item states a volume. Both authored compartments allow 1.5 ml per gram, so an item without
                # one is counted at that density and the weight limit decides (S6).
                if volume is None: volume=weight*3//2
            require(limits and bag["count"]==1,"individual container required")
            require(not (spatial and limits["spatial"]),"nested spatial storage unsupported")
            spatial=spatial or limits["spatial"]
            weights[parent]=weights.get(parent,0)+weight
            require(weights[parent]<=limits["mass_g"]*qty.SCALE,"container weight exceeded")
            if volume is not None:
                volumes[parent]=volumes.get(parent,0)+volume
                require(volumes[parent]<=limits["volume_ml"]*qty.SCALE,"container volume exceeded")
            elif len(visited)==2: raise ValueError("authored volume required for stowage")
            volume=None  # Outer container already accounts for the inner vessel's exterior.
            if limits["spatial"]: weight=0
            loc=where(bag)
        if loc in ON_BODY: total+=weight
    return total


def mass(db,actor):
    return (mass_micrograms(db,actor)+qty.SCALE-1)//qty.SCALE


def visible_lot(db, line):
    from .bindings import energy_at
    result = {**line, **({"name":title(db, line)} if "material" in line else {}), "lot":identity(line), "location":where(line), **item_info(db, line)}
    if "capture" in line:
        # QA-P2-07: the player sees the dose's stored mana only. The maker and project stay in the save record,
        # where the checkpoint reconciles them; they are not disclosed through a lot's description.
        result["capture"] = {"mp": line["capture"]["mp"]}
    if line.get("energy"):
        result["energy"] = {r["id"]:energy_at(db, line, r) for r in line["enchants"] if r["id"] in line["energy"]}
    return result


def inventory(db,actor):
    view=c.derived(db,actor)
    return dict(carried_micrograms=mass_micrograms(db,actor),carried_g=actor["carried_g"],capacity_g=view["carry_kg"]*1000,
                encumbrance=view["encumbrance"],arcane_load=view["arcane_load"],arcane_capacity=view["arcane_capacity"],
                arcane_status=view["arcane_status"],lots=[visible_lot(db, g) for g in actor["gear"]])


def validate(db,actor):
    keys=set()
    hands=set();gripped=None
    for g in actor["gear"]:
        fields(g,("count","entry"),("lot","location","quality","condition","enchants","micros","disabled","energy","experiment","unloaded","leather_wax_until","bound_mp","capture","imprint","coat","marks","material"))
        key=identifier(identity(g))
        require(key not in keys,"duplicate inventory lot")
        keys.add(key)
        loc=where(g)
        storage(loc)
        total=qty.validate(g,c.kernel.lookup(db,g["entry"]["id"],g["entry"]["version"]))
        info=item_info(db,g)
        data=c.record(db,g["entry"],c.GEAR)
        if loc in WORN | HAND or "condition" in g or g.get("enchants"):
            require(total==qty.SCALE,"individual item required")
        if "capture" in g:
            from .catalogue_map import capture_terms
            from .professions import capture_amount
            captured = g["capture"]
            fields(captured, ("mp", "maker", "project"))
            identifier(captured["maker"])
            identifier(captured["project"])
            dice = capture_terms(g["entry"], data)
            require(dice and total % qty.SCALE == 0
                    and integer(captured["mp"]) == capture_amount(dice, info["quality"]),
                    "invalid captured mana dose")
        if "imprint" in g:
            from .professions import validate_imprint
            validate_imprint(db, g["entry"], g["imprint"])
        if "coat" in g:
            from .professions import COAT
            fields(g["coat"], ("entry", "until"))
            require(g["coat"]["entry"] == COAT and "damage" in data and total == qty.SCALE, "invalid weapon coating")
            integer(g["coat"]["until"], 0, c.kernel.state(db)["seconds"] + COAT_SECONDS)
        if "marks" in g:
            require(g["entry"]["id"] == "consumable.track_chalk" and total == qty.SCALE, "marks belong to one opened chalk")
            integer(g["marks"], 1, 9)
        if "leather_wax_until" in g:
            require(total == qty.SCALE and info["maximum"] is not None and leather_vessel(data),
                    "wax requires an individual leather item")
            integer(g["leather_wax_until"], LEATHER_WAX_SECONDS,
                    c.kernel.state(db)["seconds"] + LEATHER_WAX_SECONDS)
        if "unloaded" in g:
            require(g["unloaded"] is True and "reload" in data.get("properties",[]) and total==qty.SCALE,"only a reload weapon is unloaded")
        if loc in HAND:
            occupied={"left","right"} if loc=="both" else {loc}
            require(not hands & occupied,"hands occupied")
            required=data.get("profile",{}).get("hands",2 if "two-handed" in data.get("properties",[]) else 1)
            if len(occupied)<required:   # Titan's Grip: one two-handed heavy melee weapon in one hand
                props=set(data.get("properties",[]))
                require({"heavy","two-handed"}<=props and data.get("profile",{}).get("skill")!="archery" and gripped is None
                        and c.perk_effect(db,actor,"titans_grip"),"two hands required")
                gripped=g
            hands.update(occupied)
        if loc in WORN:
            kind=c.kernel.lookup(db,g["entry"]["id"],g["entry"]["version"])["kind"]
            require(kind not in {"weapon","shield","material","consumable"},"item must be held or stored")
            if kind=="armor": require(loc=="torso","primary armor belongs on torso")
        used=0
        c.distinct(g.get("enchants",[]))
        disabled = g.get("disabled", {})
        require(isinstance(disabled, dict) and disabled.keys() <= {ref["id"] for ref in g.get("enchants", [])}
                and all(reason in ("manual", "overload") for reason in disabled.values()), "invalid suppression")
        from . import bindings
        families = set()
        for ref in g.get("enchants",[]):
            spell = bindings.definition(db, ref)
            effect = spell["binding"]
            family = (effect["scope"], effect["group"], effect.get("attribute"))
            require(family not in families, "overlapping binding on one vessel")
            families.add(family)
            if ref["id"] in disabled and disabled[ref["id"]] == "manual":
                require(effect.get("toggle"), "passive binding cannot switch off")
            bindings.require_vessel(db, g, spell)
            used+=spell["item_capacity"]
        bindings.validate_experiment(db, g, used - info["capacity"])
        if "bound_mp" in g:
            require(total == qty.SCALE, "individual reservoir required")
            c.record(db, g["entry"], {"focus"})
            reservoir_balance(db, g)
        bindings.validate_state(db, g)
    if gripped is not None:
        for g in actor["gear"]:
            if g is not gripped and where(g) in HAND and c.kernel.lookup(db,g["entry"]["id"],g["entry"]["version"])["kind"]=="weapon":
                require("light" in c.record(db,g["entry"],{"weapon"}).get("properties",[]),"only a light weapon beside a heavy one")
    require(sum(where(g)=="torso" and c.kernel.lookup(db,g["entry"]["id"],g["entry"]["version"])["kind"]=="armor" for g in actor["gear"])<=1,"only one primary armor")
    require(mass(db,actor)==actor["carried_g"],"saved inventory mass mismatch")


def take(actor,line,count):
    take_subunits(actor,line,integer(count,1)*qty.SCALE)


def take_subunits(actor,line,total):
    available=qty.amount(line)
    require(type(total) is int and 0<total<=available,"insufficient lot quantity")
    if total==available: actor["gear"].remove(line)
    else: qty.put(line,available-total)


def move(db,actor,a):
    line=lot(actor,a["lot"])
    count=qty.validate(a,c.kernel.lookup(db,line["entry"]["id"],line["entry"]["version"]))
    available=qty.amount(line)
    require(count<=available,"insufficient lot quantity")
    dest=a["location"]
    storage(dest)
    require(dest!=where(line),"already at location")
    if count<available:
        key=identifier(a.get("new_lot"))
        require(not any(identity(g)==key for g in actor["gear"]),"lot id in use")
        qty.put(line,available-count)
        line=qty.put({**line,"lot":key},count)
        actor["gear"].append(line)
    else: require("new_lot" not in a,"split requires partial quantity")
    if line.get("energy") and dest not in HAND | WORN:
        from .bindings import stop
        for key in line["energy"]:
            stop(db, line, key)
    line["location"]=dest


def transfer_tree(db, source, target, root, name, units):
    """Move a whole container and all descendants without reparenting unrelated lots."""
    old = identity(root)
    contents = {old}
    children = []
    while True:
        added = [g for g in source["gear"] if where(g).startswith("inside/")
                 and where(g)[7:] in contents and identity(g) not in contents]
        if not added:
            break
        children.extend(added)
        contents.update(map(identity, added))
    require(not children or units == qty.amount(root), "whole container required")
    require(not any(p["vessel"] in contents and p["status"] in ("working","choice")
                    for p in source.get("projects", {}).values()), "committed project vessel")
    occupied = {identity(g) for g in target["gear"]}
    for line in [root] + children:
        key = identity(line)
        new = name if line is root else key
        require(new not in occupied, "destination lot already exists")
        occupied.add(new)
        location = "carried" if line is root else where(line)
        if location == "inside/" + old:
            location = "inside/" + name
        amount = units if line is root else qty.amount(line)
        if line.get("energy"):
            from .bindings import stop
            for binding in line["energy"]:
                stop(db, line, binding)
        if key in source.get("charges", {}):
            require(amount == qty.amount(line) and new not in target.get("charges", {}), "ambiguous reservoir")
            target.setdefault("charges", {})[new] = source["charges"].pop(key)
        target["gear"].append(qty.put({**line, "lot":new, "location":location}, amount))
        take_subunits(source, line, amount)


def leather_vessel(data):
    return data.get("profile", {}).get("default_material_id") == "material.leather"


def require_leather_vessel(db, line):
    data = c.record(db, line["entry"], c.GEAR - {"material", "consumable"})
    info = item_info(db, line)
    require(qty.amount(line) == qty.SCALE and leather_vessel(data)
            and info["condition"], "wax requires an intact individual leather item")


def condition(db,line,a):
    info=item_info(db,line)
    require(info["maximum"] is not None and qty.amount(line)==qty.SCALE,"individual item with tracked durability required")
    points=integer(a["points"],1)
    if line.get("energy"):
        from .bindings import energy_at
        for ref in line["enchants"]:
            if ref["id"] in line["energy"]:
                line["energy"][ref["id"]] = energy_at(db, line, ref)
    if a["op"]=="wear_item":
        from .bindings import mitigated_wear
        bounds={"ordinary":(1,3),"demanding":(3,6),"impact":(5,15),"exposure":(5,20),"deliberate":(1,10**10)}
        event = a["event"]
        require(isinstance(event, str), "unknown wear event")
        event, cause = INCIDENTAL_WEAR.get(event, (event, None))
        if "cause" in a:
            require(cause is None and event in ("ordinary", "exposure")
                    and a["cause"] in ("ordinary_heat", "ordinary_rain"), "invalid incidental wear cause")
            cause = a["cause"]
        require(event in bounds,"unknown wear event")
        integer(points,*bounds[event])
        points = mitigated_wear(db, line, cause, points)
        if cause == "ordinary_rain" and "leather_wax_until" in line:
            if line.pop("leather_wax_until") > c.kernel.state(db)["seconds"]:
                points = max(0, points - 2)
        line["condition"]=max(0,info["condition"]-points*100)
    else:
        require(info["condition"]>0,"broken item requires reconstruction")
        line["condition"]=min(info["maximum"],info["condition"]+points*100)
    if line.get("energy") and not line["condition"]:
        from .bindings import stop
        for key in line["energy"]:
            stop(db, line, key)
    after=item_info(db,line)
    return {"condition":after["condition"],"band":after["band"],"threshold_crossed":after["band"]!=info["band"]}


def armor_effects(db, armor):
    from .bindings import definition

    effects = [definition(db, ref)["binding"] for ref in armor.get("enchants", [])
               if ref["id"] not in armor.get("disabled", {})]
    return max((effect.get("armor_dr", 0) for effect in effects), default=0), {
        effect["resistance"] for effect in effects if "resistance" in effect
    }


def primary_armor(db,actor):
    for g in actor["gear"]:
        if where(g)=="torso" and active(g):
            entry=c.kernel.lookup(db,g["entry"]["id"],g["entry"]["version"])
            if entry["kind"]=="armor":
                data=entry["data"]; info=item_info(db,g)
                extra, resistance = armor_effects(db, g)
                if resistance:
                    data = dict(data, binding_resistance=resistance)
                return data,max(0,data["dr"]+QUALITIES.index(info["quality"])-2+info["penalty"]+extra)
    return {},0


def weak_shield(db,actor):
    """VIII.3: insufficient STR for a held shield has the same consequence as for armor."""
    STR=c.derived(db,actor)["effective"]["STR"]
    for g in actor["gear"]:
        if where(g) in HAND and active(g):
            entry=c.kernel.lookup(db,g["entry"]["id"],g["entry"]["version"])
            if entry["kind"]=="shield" and entry["data"].get("min_str") is not None and STR<entry["data"]["min_str"]: return True
    return False


def physically_demanding(action):
    return bool(action.get("strenuous",False)) or action["skill"] in ("Stealth","Swimming","Athletics","Acrobatics")


def movement(db,actor,base):
    view=c.derived(db,actor)
    from .creatures import movement as stride
    walking=base<=stride(db,actor)
    armor,_=primary_armor(db,actor)
    rank=c.skill_rank(actor["skills"].get("Armor Handling",{"allocated":0,"earned_units":0}))
    if armor.get("dr",0)>=5: base-=0 if rank>=5 else 1 if rank>=3 else 2
    for g in actor["gear"]:
        if where(g) in HAND and active(g):
            base-=c.record(db,g["entry"],c.GEAR).get("profile",{}).get("movement_penalty_m",0)
    if armor.get("min_str") is not None and view["effective"]["STR"]<armor["min_str"] or weak_shield(db,actor): base//=2
    band=view["encumbrance"]
    if band=="loaded" and not (walking and c.perk_effect(db,actor,"loaded_march")): base-=2   # Steady March, never a Sprint
    if band=="burdened": base//=2
    if band=="heavily burdened": base//=4
    if band=="immobile": base=0
    return max(0,base)


def ammunition(db,actor,profile):
    name=profile.get("ammunition_id")
    if not name: return
    line=next((g for g in actor["gear"] if g["entry"]["id"]==name and where(g) in {"carried","pouch"}),None)
    require(line,"no accessible ammunition")
    take(actor,line,1)
    actor["carried_g"]=mass(db,actor)


def weapon_target_family(db, target):
    """Classify a native creature by its saved, source-pinned archetype."""
    from .creatures import source

    creature = target.get("creature") if target is not None else None
    if not creature:
        return None
    ref = creature["entry"]
    row = source(db, ref)
    require(row["id"] == ref["id"] and row["revision"] == ref["version"], "creature source identity mismatch")
    if row["category"] == "undead" and row["living"] is False:
        return "undead"
    if (row["category"] in ("wildlife", "giant fauna") and row["living"] is True
            and row["intelligence_label"] == "animal_or_directive"):
        return "natural_beast"
    return None


def weapon_terms(db, g, target=None):
    from .bindings import definition

    info = item_info(db, g)
    strongest = {}
    target_family = None
    classified = False
    if active(g):
        for ref in g.get("enchants", []):
            if ref["id"] in g.get("disabled", {}):
                continue
            effect = definition(db, ref)["binding"]
            if effect["scope"] == "intrinsic":
                if "target" in effect:
                    if not classified:
                        target_family = weapon_target_family(db, target)
                        classified = True
                    if effect["target"] != target_family:
                        continue
                # Catalogue intrinsic groups use one reviewed strength per group.
                # Retain the existing strongest-flat rule for legacy bindings.
                prior = strongest.get(effect["group"])
                if prior is None or effect.get("damage_flat", 0) > prior.get("damage_flat", 0):
                    strongest[effect["group"]] = effect
    accuracy = QUALITIES.index(info["quality"]) - 2 + info["penalty"]
    flat = sum(effect.get("damage_flat", 0) for effect in strongest.values())
    penetration = sum(effect.get("penetration", 0) for effect in strongest.values())
    components = [effect for effect in strongest.values() if "component" in effect]
    return accuracy, flat, penetration, components


def weapon_bonus(db, g):
    accuracy, flat, _, _ = weapon_terms(db, g)
    return accuracy, flat


def outer_location(actor,line):
    loc=where(line)
    while loc.startswith("inside/"): loc=where(lot(actor,loc[7:]))
    return loc


def focus_bonus(db,actor,function,currents=()):
    if actor["aptitude"]!="Kindled": return 0
    choices=[]
    for g in actor["gear"]:
        if not active(g): continue
        entry=c.kernel.lookup(db,g["entry"]["id"],g["entry"]["version"])
        profile=entry["data"].get("profile",{})
        if entry["kind"]!="focus" or profile.get("quality_check_function")!=function: continue
        # Active use: held, or worn for a handless focus (a talisman authored with zero hands).
        if profile.get("requires_active_use") and where(g) not in (HAND if profile.get("hands", 1) else HAND | WORN): continue
        permitted=profile.get("compatible_currents",[])
        if "any" not in permitted and (not currents or not set(currents)<=set(permitted)): continue
        info=item_info(db,g)
        choices.append(QUALITIES.index(info["quality"])-2+info["penalty"])
    return max(choices,default=0)


def impaired_check(db,actor,action):
    armor,_=primary_armor(db,actor)
    view=c.derived(db,actor)
    rank=c.skill_rank(actor["skills"].get("Armor Handling",{"allocated":0,"earned_units":0}))
    skill=action["skill"]
    demanding=physically_demanding(action)
    weight=armor.get("dr",0)
    stealth=skill in ("Stealth","Swimming")
    weak=armor.get("min_str") is not None and view["effective"]["STR"]<armor["min_str"] or weak_shield(db,actor)
    dis=bool(weak and demanding or weight>=5 and stealth)
    penalty=-2 if 3<=weight<=4 and stealth else 0
    if dis or penalty:
        if skill != "Armor Handling":
            penalty += min(rank, 2)
        if dis and rank>=6: penalty-=2;dis=False
    return penalty,dis or demanding and view["encumbrance"]=="heavily burdened"


def strenuous_cost(db,actor):
    armor,_=primary_armor(db,actor)
    rank=c.skill_rank(actor["skills"].get("Armor Handling",{"allocated":0,"earned_units":0}))
    view=c.derived(db,actor)
    surcharge=int(armor.get("dr",0)>=5 and rank<4)
    # Juggernaut: heavy armor whose Strength requirement is met; never stacks with Armor Handling's removal.
    if surcharge and (armor.get("min_str") is None or view["effective"]["STR"]>=armor["min_str"]):
        surcharge=max(0,surcharge-c.perk_effect(db,actor,"heavy_armor_surcharge_reduction"))
    return surcharge+int(view["encumbrance"]=="burdened")

RESERVOIR_LOCATIONS = HAND | {"carried", "pouch", "neck"}


def reservoir_capacity(db, line):
    """The best unsuppressed bound compartment on an intact focus."""
    from .bindings import definition
    if line.get("condition", 1) == 0:
        return 0
    return max((definition(db, ref)["binding"].get("reservoir_cap", 0)
                for ref in line.get("enchants", []) if ref["id"].startswith("enchant.reservoir_")
                and ref["id"] not in line.get("disabled", {})), default=0)


def reservoir_balance(db, line):
    """Project stored/stranded MP without refilling current capacity from quarantine on each draw."""
    cap = reservoir_capacity(db, line)
    previous = line.get("bound_mp", {"capacity": cap, "stored": 0, "stranded": 0})
    fields(previous, ("capacity", "stored", "stranded"))
    old_cap = integer(previous["capacity"], 0, 10)
    require(old_cap in (0, 4, 10), "invalid bound reservoir capacity")
    stored = integer(previous["stored"], 0, old_cap)
    stranded = integer(previous["stranded"], 0, 10 - stored)
    if stored or stranded:
        from .bindings import definition
        installed = max((definition(db, ref)["binding"].get("reservoir_cap", 0)
                         for ref in line.get("enchants", ()) if ref["id"].startswith("enchant.reservoir_")), default=0)
        require(stored + stranded <= installed, "stored mana has no installed capacity provenance")
    if cap < old_cap:
        moved = max(0, stored - cap)
        stored -= moved
        stranded += moved
    elif cap > old_cap:
        released = min(stranded, cap - stored)
        stored += released
        stranded -= released
    return dict(capacity=cap, stored=stored, stranded=stranded)


def quote_reservoir_draws(db, actor, choices, cost):
    """Quote both compartment kinds before mutating either balance."""
    require(isinstance(choices, (list, tuple)) and len(choices) <= 64, "invalid reservoir draws")
    draws = {}
    for spec in choices:
        fields(spec, ("focus", "limit"), ("compartment",))
        name = identifier(spec["focus"])
        kind = spec.get("compartment", "base")
        require(kind in ("base", "bound") and (name, kind) not in draws, "duplicate or unknown compartment")
        line = lot(actor, name)
        require(where(line) in RESERVOIR_LOCATIONS and line.get("condition", 1) > 0
                and qty.amount(line) == qty.SCALE, "reservoir not accessible")
        if kind == "bound":
            balance = reservoir_balance(db, line)
            require(balance["capacity"], "bound compartment unavailable")
            available = balance["stored"]
        else:
            require(name in actor.get("charges", {}), "base compartment unavailable")
            available = actor["charges"][name]
        draws[(name, kind)] = min(integer(spec["limit"], 1), available, cost)
        cost -= draws[(name, kind)]
    return draws, cost


def spend_reservoir_draws(db, actor, draws):
    for (name, kind), spent in draws.items():
        if kind == "base":
            actor["charges"][name] -= spent
        else:
            line = lot(actor, name)
            balance = reservoir_balance(db, line)
            balance["stored"] -= spent
            line["bound_mp"] = balance
