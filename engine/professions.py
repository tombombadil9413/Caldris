"""Pinned production recipes, material expenditure and persistent work."""
import uuid
from . import characters as c, equipment as eq, encounter as combat, kernel
from . import quantities as qty, bindings
from .resolution import ATTRIBUTES, boolean, fields, identifier, integer, label, require

ACTIONS={"move_item","transfer_item","wear_item","learn_recipe","start_project","work_project",
         "finish_project","resolve_project","renew_project_grant","charge_bound_reservoir","use_item","unbind_item","set_binding","activate_binding"}
BINDING_MP = (1, 2, 4, 7, 11, 16)
QUALITY_DC=(-4,-2,0,3,6,9)
POTENCY_PERCENT = (50, 75, 100, 115, 130, 150)
ALCHEMY_SECONDS=(900,1800,7200,21600,57600,144000)
ENCHANT_SECONDS=(1800,7200,21600,57600,144000,360000)
TIER_DC=(5,10,14,18,22,26)
ITEM_COST=(1,2,4,6,9,12)
WORKSHOP={"improvised":-2,"basic":0,"established":1,"advanced":2,"master":3}


def validate_contract(kind,data,refs,*,derived=False):
    if "workshop" in data:
        w=data["workshop"]
        fields(w,("facility","grade","batch_limit"))
        label(w["facility"]);require(w["grade"] in WORKSHOP,"unknown workshop grade")
        integer(w["batch_limit"],1,10000)
    if "use" in data:
        use=data["use"]
        fields(use,("pool","count","sides","flat","rounding"))
        require(use["pool"] in ("hp","mp","sp") and use["rounding"] in ("up","down"),"invalid consumable effect")
        integer(use["count"],0,100);integer(use["sides"],2,100);integer(use["flat"],0,1000)
        require(data["uses"]==1,"only single-use consumables mapped")
    if "binding" in data:
        b=data["binding"]
        fields(b,("scope","group"),("attribute","bonus","damage_flat","toggle","kindled_only","protected","energy","control_dc"))
        if "energy" in b:
            require(b["scope"] == "wearer" and b.get("toggle") is True, "activation needs switchable wearer effect")
            bindings.validate_energy(b["energy"])
        if "control_dc" in b:
            require("energy" in b, "activation required")
            integer(b["control_dc"], 1, 100)
        for flag in ("toggle", "kindled_only", "protected"):
            if flag in b: boolean(b[flag])
        require(b["scope"] in ("wearer","intrinsic"),"unknown binding scope")
        identifier(b["group"])
        cost=ITEM_COST[data["tier"]]
        require(data["item_capacity"]==cost or data["tier"]==5 and data["item_capacity"]>=cost,"invalid binding cost")
        if b["scope"]=="wearer":
            require(b.get("attribute") in ATTRIBUTES and "damage_flat" not in b and data["wearer_load"]==data["item_capacity"],"invalid wearer effect")
            integer(b["bonus"],1,99)
        else:
            require(data["wearer_load"]==0 and "attribute" not in b and "bonus" not in b,"invalid intrinsic effect")
            integer(b["damage_flat"],1,1000)
    if "production" not in data: return
    p=data["production"]
    fields(p,("type","attribute","base_dc","quality_limit","mp","tier","severe","exceptional","extraordinary"),("binding","repair_points","vessel_entry","risk","salvage","composite","capture","inscribe"))
    if "inscribe" in p: require(p["type"]=="alchemy" and p["mp"]==0 and label(p["inscribe"]),"a scroll is alchemy that costs its spell's own mana")
    typ=p["type"];tier=integer(p["tier"],0,5)
    require(typ in ("craft","alchemy","enchant","repair") and p["attribute"] in ATTRIBUTES and p["quality_limit"] in eq.QUALITIES,"invalid production terms")
    integer(p["mp"]);integer(p["base_dc"],1,100)
    require(p["severe"]=="lose_inputs" and p["exceptional"] in ("target","improve") and p["extraordinary"] in ("target","improve"),"unmapped production outcome")
    require(data["inputs"] and bool(data["outputs"])==(typ in ("alchemy","craft")),"missing inputs or invalid outputs")
    for key in ("inputs","outputs"):
        c.distinct([q["entry"] for q in data[key]])
    if "composite" in p:
        spec = p["composite"]
        fields(spec, ("replaces", "components", "properties", "quality_limit"))
        require(typ == "craft" and "salvage" not in p, "requires a separate salvage bill")
        require(spec["replaces"] in data["inputs"], "provide the exact equivalent input")
        require(spec["quality_limit"] in eq.QUALITIES and eq.QUALITIES.index(spec["quality_limit"]) <=
                eq.QUALITIES.index(p["quality_limit"]), "invalid composite quality")
        require(isinstance(spec["properties"], list) and spec["properties"], "declare composite properties")
        for prop in spec["properties"]:
            label(prop)
        require(isinstance(spec["components"], list) and len(spec["components"]) >= 2, "missing components")
        c.distinct([x["entry"] for x in spec["components"]])
        for component in spec["components"]:
            fields(component, ("entry", "count"), ("micros",))
            fields(component["entry"], ("id", "version"))
            require(component["entry"] != spec["replaces"]["entry"], "circular substitution")
            qty.amount(component)
            refs.append((identifier(component["entry"]["id"]), integer(component["entry"]["version"], 1), "material"))
    if "risk" in p:
        require(typ == "enchant", "risk must specify an enchantment")
        bindings.validate_risk(p["risk"], refs)
    if "salvage" in p:
        require(isinstance(p["salvage"], list) and p["salvage"], "salvage schedule required")
        c.distinct([x["entry"] for x in p["salvage"]])
        for line in p["salvage"]:
            fields(line, ("entry","count"), ("micros",))
            require(any(x["entry"] == line["entry"] and qty.amount(line) <= qty.amount(x) for x in data["inputs"]),
                    "salvage exceeds consumed materials")
    require(("binding" in p)==(typ=="enchant"),"unexpected binding")
    require(("repair_points" in p)==(typ=="repair") and ("vessel_entry" in p)==(typ=="repair"),"invalid repair terms")
    if typ=="repair":
        integer(p["repair_points"],1)
        ref=p["vessel_entry"];fields(ref,("id","version"))
        refs.append((identifier(ref["id"]),integer(ref["version"],1),None))
    if typ in ("alchemy","enchant"):
        require(p["attribute"]=="INT" and data["skill"]==("Alchemy" if typ=="alchemy" else "Enchanting"),"wrong magical trade")
        expected=(ALCHEMY_SECONDS if typ=="alchemy" else ENCHANT_SECONDS)[tier]
        require(data["work_seconds"]==expected or tier==5 and data["work_seconds"]>=expected,"incorrect tier work time")
        require(p["base_dc"]==TIER_DC[tier] or tier==5 and p["base_dc"]>=26,"incorrect tier DC")
    if "capture" in p:
        require(derived and typ == "alchemy" and p["capture"] in (2, 4), "invalid production capture terms")
    if typ=="enchant":
        ref=p["binding"];fields(ref,("id","version"))
        refs.append((identifier(ref["id"]),integer(ref["version"],1),"enchantment"))
        require(p["mp"]>0,"binding needs mana")


def recipe(db,ref):
    data=c.record(db,ref,{"recipe"})
    if "binding_source" in data:
        reviewed = bindings.technique_plan(db, ref, data)
        require(reviewed, "recipe needs executable terms")
        validate_contract("recipe", reviewed, [])
        return reviewed
    if "production" not in data:
        from .catalogue_map import production_plan
        formula=c.record(db,data["formula_source"],{"consumable"}) if "formula_source" in data else None
        plan=production_plan(ref,data,formula)
        if plan and ("capture" not in plan or getattr(c, "CAPTURE_ESCROW_V1", False)):
            data=dict(data,production=plan,requirements=[])
            validate_contract("recipe",data,[],derived=True)
    require("production" in data and not data["requirements"],"recipe needs executable terms")
    return data


def consumable(ref,data):
    """The executable terms of a consumable: an authored M4 use, or a reviewed catalogue program (batch P3)."""
    if "catalogue_source" not in data and "use" in data:
        return dict(use=data["use"],blocked={})
    from .catalogue_map import consumable_program
    return consumable_program(ref,data)


def dedicated(ref,data):
    """The reviewed catalogue program, or None for an authored M4 use or an item with its own consumer."""
    from .catalogue_map import CONSUMABLE_PROGRAMS
    return consumable(ref,data) if "catalogue_source" in data and ref["id"] in CONSUMABLE_PROGRAMS else None


def usable_consumable(ref,data):
    """Whether some native path uses this consumable: a program, or one of the dedicated consumers below. Trade asks this."""
    from .catalogue_map import AREA_DOSES
    if ref["id"] in AREA_DOSES or ref["id"] in (ENDURANCE_KEY,"consumable.repair_resin"):
        return type(ref["version"]) is int and ref["version"]==1
    return bool(consumable(ref,data))


def consumable_effect(db,ident,ref,channel,power,seconds,*,target=None,note="Private effect expires"):
    """QA-007: each dose keeps its own expiry; identical enhancements do not stack because protection() projects
    only the strongest active consumable effect per channel, and a check effect is claimed once per source."""
    key=uuid.uuid4().hex
    db.execute("insert into scheduled(id,due,prompt,decision,visible) values(?,?,?,0,0)",(key,kernel.state(db)["seconds"]+integer(seconds,1),note))
    db.execute("insert into effect values(?,?,?,?,?,?,?,?,?)",(key,ident,target or ident,ref["id"],ref["version"],channel,power,0,key))
    return key


# ---- Section 3: doses that depend on the scene, on their maker or on a patient ------------------------------------
COAT = {"id": "consumable.venom_veil", "version": 1}


def validate_imprint(db, ref, value):
    """What the maker fixed in a dose: free text (venom family, recorded sound), one authored choice, a prepared
    anchor's place, or the maker's own INT + Alchemy."""
    from .catalogue_map import IMPRINTS
    kind = IMPRINTS.get(ref["id"])
    require(kind, "this item carries no maker's record")
    if kind == "check":
        integer(value, -5, 30)
    elif kind == "anchor":
        require(db.execute("select 1 from identity_ref where id=? and kind='place'", (identifier(value),)).fetchone(), "an anchor stands at an authored place")
    elif kind == "text":
        label(value, 120)
    elif kind == "potency":   # a scroll: the maker's own terms when the spell was written and paid for
        fields(value, ("INT", "SPI", "prof", "affinity"))
        integer(value["INT"], -5, 30); integer(value["SPI"], -10, 30); integer(value["prof"], 0, 10); integer(value["affinity"], 0, 1)
    else:
        require(value in kind, "choose one of: " + ", ".join(kind))


def maker_choice(db, ident, recipe_data, value):
    """The choice a new project fixes in its output, or None. The maker's own check is recorded on completion."""
    from .catalogue_map import IMPRINTS
    ref = recipe_data["outputs"][0]["entry"] if recipe_data.get("outputs") else {"id": ""}
    kind = IMPRINTS.get(ref["id"])
    require((value is not None) == (kind is not None and kind not in ("check", "potency")),
            "state what the dose is prepared for" if kind and kind not in ("check", "potency") else "this recipe fixes no choice")
    if value is not None:
        validate_imprint(db, ref, value)
        if kind == "anchor":
            from . import atlas
            here = atlas.presence(db, ident)
            require(here.get("place") == value or atlas.known(db, ident, value), "the maker has not inspected that anchor")
    return value


def output_imprint(db, actor, project, ref):
    from .catalogue_map import IMPRINTS
    from .ancestry import skill_bonus
    if IMPRINTS.get(ref["id"]) == "check":
        return {"imprint": c.derived(db, actor)["effective"]["INT"] + combat.rank(actor, "Alchemy") + skill_bonus(actor, "Alchemy")}
    return {"imprint": project["imprint"]} if "imprint" in project else {}


def item_states(db, viewer):
    """The item effects a player can see: on their own body, and placed where they are."""
    import json
    from .features import where
    out = [dict(effect=r["id"], item=r["spell"], effect_on="you", kind=r["channel"].split(":", 1)[-1], power=r["power"], ends=r["due"],
                **({} if r["prompt"] == "Private effect expires" else {"note": r["prompt"]})) for r in db.execute(
        "select e.*,s.due,s.prompt from effect e join scheduled s on s.id=e.expiry where e.target=? and (e.spell like 'consumable.%' or e.spell like 'enchant.%' and e.channel not like 'lockout:%') "
        "and e.id not in (select effect from feature where effect is not null) order by s.due,e.id", (viewer,))]
    for f in db.execute("select f.*,s.due from feature f left join effect e on e.id=f.effect left join scheduled s on s.id=e.expiry "
                        "where f.place=? and f.kind='enclosure' and f.origin='dm' order by f.id", (where(db, viewer),)):
        t = json.loads(f["terms"])
        if t.get("illusion") and f["owner"] != viewer:   # others learn of an illusion from the fiction
            continue
        out.append(dict(item=f["source"], effect_on="this place", feature=f["id"], at=f["label"], **t,
                        **({"effect": f["effect"], "ends": f["due"]} if f["effect"] else {})))
    from .workings import active
    return out + active(db, viewer)


def sees_by_item(db, ident, light, distance):
    """Dusk eye: ordinary dim light as daylight. Night salve and the sight adaptation: ordinary darkness, to their range."""
    if light not in ("ordinary_dim", "ordinary_darkness"):
        return False
    from .enchanting import sees
    if sees(db, ident, light, integer(distance)):   # Darkglass
        return True
    channel = "state:dark_sight"
    if light == "ordinary_dim" and db.execute("select 1 from effect where target=? and channel='state:dim_sight'", (ident,)).fetchone():
        return True
    return bool(db.execute("select 1 from effect where target=? and channel=? and power>=?", (ident, channel, integer(distance))).fetchone())


def soften_fall(db, target, raw, rolls):
    row = db.execute("select id,power from effect where target=? and channel='state:fall_guard' order by id limit 1", (target,)).fetchone()
    if not row:
        return raw, None
    combat.stop_effect(db, row["id"])
    left = cut = rolls.dice("Windlift", row["power"], 6)
    if not isinstance(raw, list):
        kept = max(0, raw - cut)
        return kept, raw - kept
    parts = []
    for part in raw:
        taken = min(left, part["raw"])
        left -= taken
        parts.append({**part, "raw": part["raw"] - taken})
    return parts, cut - left


def coated_hit(db, attacker, lot, target, other, dealt, rolls):
    """Venom veil: the first damaging hit within ten minutes spends the coat. No effect on a poison-immune target."""
    now = kernel.state(db)["seconds"]
    actor = c.load(db, attacker)
    line = eq.lot(actor, lot)
    if now > line["coat"]["until"]:
        del line["coat"]
        combat.save(db, attacker, actor)
        return {"expired": True}
    if dealt <= 0:
        return None
    until = line["coat"]["until"]
    del line["coat"]
    combat.save(db, attacker, actor)
    from .creatures import resist, terms
    prog = terms(db, other)
    if other.get("life") == "dead" or prog and "poison" in prog["immune_conditions"]:
        return {"affected": False}
    test = resist(db, target, "SPI", 14, None, "Resist venom veil", rolls)
    if test["met_dc"] or until <= now:
        return {"affected": False, "resisted": test["met_dc"]}
    consumable_effect(db, attacker, COAT, "condition:dazzled", 1, until - now, target=target)
    return {"affected": True, "resisted": False}


def finish_regrowth(db, row):
    """The end of a regrowth elixir's 24 hours. Death before then interrupted it; ending the effect early gives nothing."""
    other = c.load(db, row["target"])
    if other.get("life") == "dead":
        return
    injury = row["channel"][7:]
    if injury != "none":
        mended(other, injury)
    combat.restore(db, row["target"], other, {"op": "heal"}, row["power"], False)
    combat.save(db, row["target"], other)


def mended(other, injury):
    other["injuries"] = [i for i in other.get("injuries", []) if i["id"] != injury]
    other["wounds"] = [i["type"] for i in other["injuries"]]


SCENE_FIELDS = {"placed": ("at",), "mark": ("at",), "signal": ("at",), "step": (), "anchor": (), "clot": ("patient",), "mend": ("patient", "injury_id"),
                "regrow": ("patient",), "toxin": ("toxin", "dc"), "dispel": ("effect",), "coat": ("weapon",)}
SCENE_OPTIONAL = {"placed": ("feature",), "clot": ("injury_id", "dc", "binary"), "regrow": ("injury_id",), "toxin": ("venom", "effect")}


def scene_use(db, actor, ident, lot, prog, scene, safe, factor, rolls):
    """One dose whose use the DM frames. The DM states the place, distance and authored conditions; the engine owns every
    number, the application time, the action and the lifetime. Returns (result, whether the unit is used up)."""
    from . import antimagic, atlas, features
    from .creatures import biological
    t = prog["scene"]
    kind, ref = t["kind"], dict(lot["entry"])
    fields(scene, ("basis", "confirmed") + SCENE_FIELDS[kind] + (("distance_m",) if "range_m" in t else ()), SCENE_OPTIONAL.get(kind, ()))
    label(scene["basis"])
    require(scene["confirmed"] == t["needs"], "the DM confirms exactly: " + ("; ".join(t["needs"]) or "nothing"))
    if "range_m" in t:
        integer(scene["distance_m"], 0, t["range_m"])
    if "at" in scene:
        label(scene["at"], 120)
    from .catalogue_map import IMPRINTS
    require(ref["id"] not in IMPRINTS or "imprint" in lot, "this dose has no maker's record")
    imprint = lot.get("imprint")
    patient, other = scene.get("patient"), None
    also = []
    if patient is not None:
        other = actor if identifier(patient) == ident else c.load(db, patient)
        require(atlas.colocated(db, [ident, patient]), "the patient is not present")
        biological(db, other, "this treatment")
        require(other.get("life") != "dead", "true death is irreversible")
        if other is not actor:
            also = [(patient, other)]
        if "injury_id" in scene:
            allowed = {"clot": ("hemorrhage",), "mend": ("acute", "structural"), "regrow": ("structural", "catastrophic")}[kind]
            require(any(i["id"] == scene["injury_id"] and i["type"] in allowed for i in other.get("injuries", [])),
                    "this treatment does not suit that injury")
    subject = None
    if kind == "placed":
        require(("feature" in scene) == bool(t.get("subject")), "name the existing object" if t.get("subject") else "no object is named here")
        if t.get("subject"):
            subject = features.structure(db, ident, scene["feature"])
    if kind == "mark":
        require(qty.amount(lot) == qty.SCALE, "separate one stick of chalk first")
    if kind == "coat":
        blade = eq.lot(actor, identifier(scene["weapon"]))
        data = kernel.lookup(db, blade["entry"]["id"], blade["entry"]["version"])
        require(data["kind"] == "weapon" and eq.where(blade) in eq.ON_BODY and qty.amount(blade) == qty.SCALE
                and not data["data"].get("profile", {}).get("ammunition_id"), "treat one held or carried weapon that strikes the target itself")
    if kind == "toxin":
        label(scene["toxin"], 120)
        require(not {"venom", "effect"} <= scene.keys(), "one toxin for each dose")
        if "venom" in scene:
            require(any(x["id"] == scene["venom"] for x in actor.get("delayed", [])), "that venom is not in this body")
        if "effect" in scene:
            require(db.execute("select 1 from effect where id=? and target=? and spell like 'creature.%'", (label(scene["effect"]), ident)).fetchone(),
                    "that toxin is not on this body")
        integer(scene["dc"], 1, 40)
    if kind == "dispel":
        magic = db.execute("select * from effect where id=?", (label(scene["effect"]),)).fetchone()
        basis = db.execute("select * from effect_basis where effect=?", (scene["effect"],)).fetchone()
        require(magic and basis and 1 <= basis["tier"] <= t["max_tier"], "only an active tier I or II spell can be dispelled this way")
        antimagic.anchored(db, ident, magic)
    if kind == "anchor":
        require(atlas.presence(db, ident)["kind"] == "place" and atlas.accessible(db, imprint), "the anchor cannot be reached")
        require(imprint != atlas.presence(db, ident)["place"], "already at the anchor")
        require(not combat.movement_held(db, ident), "release the hold first")
        require(not db.execute("select 1 from combatant where actor=?", (ident,)).fetchone(), "leave the battle order first")

    if kind == "clot":   # the check comes first: a dying patient cannot wait for the dressing
        return clot(db, actor, ident, patient, other, also, scene, prog, rolls), True
    wait = prog["application"] or t.get("setup", 0)
    if wait:
        _, elapsed = combat.timed_activity(db, ident, actor, wait, safe, also)
        require(elapsed == wait, "application interrupted before completion")
        if other is not None:
            require(other.get("life") != "dead" and atlas.colocated(db, [ident, patient]), "the patient was lost")
        if subject is not None:
            subject = features.structure(db, ident, scene["feature"])
    else:
        combat.consume_turn(db, ident)
    actor["rest_until"] = None

    def lasting(seconds):
        return seconds * factor // 100 if t["scaled"] == "duration" else seconds
    if kind == "placed":
        hp = max(1, t["hp"] * factor // 100) if "hp" in t else None
        seconds = lasting(t["seconds"])
        key = consumable_effect(db, ident, ref, t.get("channel", "place:" + ref["id"][11:]), t.get("power", hp or 0), seconds)
        feature = features.create_dose(db, key, ref, ident, scene["at"], hp, t["place"], subject)
        return dict(effect_id=key, feature=feature, seconds=seconds, **t["place"], **({"hp": hp} if hp else {})), True
    if kind == "mark":
        feature = features.create_dose(db, None, ref, ident, scene["at"], None, {}, None)
        lot = eq.lot(actor, eq.identity(lot))
        made = lot.get("marks", 0) + 1
        if made < t["marks"]:
            lot["marks"] = made
        return dict(feature=feature, marks_left=t["marks"] - made), made == t["marks"]
    if kind == "signal":
        out = dict(t["place"], at=scene["at"], **({"seconds": t["seconds"]} if t["seconds"] else {}))
        if t["scaled"] == "volume":
            out["volume_ml"] = out["volume_ml"] * factor // 100
        return dict(out, **({"sound": imprint} if ref["id"] == "consumable.sound_bead" else {})), True
    if kind == "step":
        return {"teleported_m": scene["distance_m"]}, True
    if kind == "anchor":
        combat.save(db, ident, actor)
        atlas.locate(db, ident, imprint)
        actor.clear()
        actor.update(c.load(db, ident))
        return {"arrived": imprint}, True
    if kind in ("mend", "regrow"):
        count, flat = t["heal"]
        raw = rolls.dice("Restorative potency", count, 6, flat) * factor // 100
        if kind == "regrow":
            key = consumable_effect(db, ident, ref, "regrow:" + scene.get("injury_id", "none"), raw, t["seconds"], target=patient)
            return {"effect_id": key, "seconds": t["seconds"], "patient": patient}, True
        mended(other, scene["injury_id"])
        healed = combat.restore(db, patient, other, {"op": "heal"}, raw, False)
        if other is not actor:
            combat.save(db, patient, other)
        return {"repaired": scene["injury_id"], "healed": healed}, True
    if kind == "toxin":
        ended = rolls.check("Cleansing draught", "INT", imprint, 0, 0, scene["dc"])["met_dc"]
        if ended and "venom" in scene:
            actor["delayed"] = [x for x in actor["delayed"] if x["id"] != scene["venom"]]
            if not actor["delayed"]:
                del actor["delayed"]
            db.execute("update scheduled set resolved=1 where id=?", ("venom/" + scene["venom"],))
        if ended and "effect" in scene:
            combat.stop_effect(db, scene["effect"])
        return {"ended": ended, "toxin": scene["toxin"]}, True
    if kind == "dispel":
        out = antimagic.contest(rolls, "Ward break", imprint, sum(basis[x] for x in ("attribute", "proficiency", "affinity", "modifier")))
        if out["succeeded"]:
            combat.stop_effect(db, magic["id"])
        return {"dispelled": out["succeeded"], "opposition": out}, True
    blade["coat"] = dict(entry=ref, until=kernel.state(db)["seconds"] + t["lasts"])
    return {"coated": eq.identity(blade), "until": blade["coat"]["until"]}, True


def clot(db, actor, ident, patient, other, also, scene, prog, rolls):
    """Field clot: +1 on the Medicine stabilization check; success stabilizes a dying patient and, after the minute's
    dressing, controls the named external bleeding. No HP. The dose is spent either way."""
    from .ancestry import skill_bonus
    dying = other.get("life") == "dying"
    require(patient != ident or not dying, "a dying patient cannot treat themselves")
    require(dying or "injury_id" in scene, "name the bleeding this treats")
    require({"dc", "binary"} <= scene.keys(), "declare the Medicine check")
    require(not db.execute("select active from encounter_guard").fetchone()[0], "activity unavailable in combat")
    check = rolls.check("Stabilization", "INT", c.derived(db, actor)["effective"]["INT"], combat.rank(actor, "Medicine"),
                        1 + skill_bonus(actor, "Medicine"), integer(scene["dc"], 1), who=actor)
    passed = combat.binary(check, scene["binary"]) or (check["degree"] == "near success" and c.perk_effect(db, actor, "treatment_near_success") > 0)
    if passed and dying:
        combat.set_life(db, patient, other, "stable")
    _, elapsed = combat.timed_activity(db, ident, actor, prog["application"], True, also)
    controlled = passed and "injury_id" in scene and elapsed == prog["application"]
    if controlled:
        mended(other, scene["injury_id"])
    if other is not actor:
        combat.save(db, patient, other)
    return {"stabilized": passed and dying, "bleeding_controlled": controlled}


def station(db,actor,key,data,batch,*,ident=None):
    require(not data.get("fixed_required") or fixed_station(key), "reviewed fixed workshop required")
    if fixed_station(key):
        return resolve_facility(db, ident, key, data, batch)
    line=eq.lot(actor,key)
    require(eq.where(line) in eq.ON_BODY and line.get("condition",1)>0,"workshop unavailable")
    w=c.record(db,line["entry"],{"equipment"}).get("workshop",{})
    require(w.get("facility")==data["facility"] and batch<=w["batch_limit"],"facility or batch capacity mismatch")
    return w


def resources_for_work(db, actor, project, data, *, ident=None, settling=False):
    key = project["station"]
    workshop = (resolve_facility(db, ident, key, data, project["batch"], current=False)
                if settling and fixed_station(key) else station(db, actor, key, data, project["batch"], ident=ident))
    if project["vessel"] is not None:
        vessel = eq.lot(actor, project["vessel"])
        require(eq.where(vessel) in eq.ON_BODY and vessel.get("condition", 1) > 0, "vessel unavailable")
        require("reviewed_vessel" not in data or vessel["entry"] == data["reviewed_vessel"], "unreviewed binding vessel")
    return workshop


EFFORT = {"superior": 2, "masterwork": 4}   # B-4 (approved): finer work takes longer; rolling a better result than intended does not


def remade(db, data, material):
    """S8-01: the recipe with its usual material replaced by another of the same family."""
    require(data["production"]["type"] == "craft" and len(data["outputs"]) == 1, "only a crafted item is made of another material")
    made = eq.substitution(db, data["outputs"][0]["entry"], material)
    inputs, extra = [], made["amount"]
    for line in data["inputs"]:
        if line["entry"] == made["usual"]: continue
        if line["entry"] == material: extra += qty.amount(line)
        else: inputs.append(line)
    return dict(data, inputs=[qty.put(dict(entry=dict(material)), extra)] + inputs)


def duration(data,batch):
    if data["production"]["type"]=="alchemy":
        return ((data["work_seconds"]*(5+3*(batch-1))+299)//300)*60
    return data["work_seconds"]*batch


def repair_duration(db, data, treatment):
    """Resin applies once to a compatible ordinary repair with an exactly representable work interval."""
    from .catalogue_map import repair_resin
    plan = data["production"]
    require(plan["type"] == "repair" and plan["mp"] == 0, "resin requires an ordinary repair")
    repair_resin(treatment, c.record(db, treatment, {"consumable"}))
    item = c.record(db, plan["vessel_entry"], c.GEAR - {"consumable", "material"})
    material = item.get("profile", {}).get("default_material_id")
    require(material, "repair target needs an authored inorganic material")
    profile = c.record(db, {"id": material, "version": 1}, {"material"})["profile"]
    require(profile["category"] in ("crystal", "metal", "mineral"), "repair target needs an authored inorganic material")
    seconds = duration(data, 1)
    require(seconds % 4 == 0, "resin work interval is not a whole number of seconds")
    return seconds * 3 // 4


def capture_amount(dice, quality):
    return (6 * dice * POTENCY_PERCENT[eq.QUALITIES.index(quality)] + 99) // 100


def reserved_capture(actor):
    """Total personal MP in open production escrows, excluded from the free-mana ceiling."""
    return sum(project.get("capture_reserved", 0) for project in actor.get("projects", {}).values())


def free_mana_ceiling(db, actor):
    maximum = c.derived(db, actor)["maxima"]["mp"]
    return None if maximum is None else max(0, maximum - reserved_capture(actor))


def release_capture(db, actor, project, retained):
    escrow = project.pop("capture_reserved")
    require(0 <= retained <= escrow, "captured energy exceeds its paid reservation")
    ceiling = free_mana_ceiling(db, actor)
    require(ceiling is not None, "capture requires personal mana")
    actor["resources"]["mp"] = min(ceiling, actor["resources"]["mp"] + escrow - retained)


def audit_captured_doses(db):
    """At a full checkpoint, reconcile conserved output counts with completed paid projects."""
    import json
    totals = {}
    for (doc,) in db.execute("SELECT document FROM actor"):
        for line in json.loads(doc).get("gear", []):
            if "capture" not in line:
                continue
            captured = line["capture"]
            require(isinstance(captured, dict) and set(captured) == {"mp", "maker", "project"}
                    and type(captured["mp"]) is int and captured["mp"] >= 0
                    and isinstance(captured["maker"], str) and isinstance(captured["project"], str),
                    "invalid capture record")
            key = (captured["maker"], captured["project"])
            if key not in totals:
                maker = c.load(db, key[0])
                project = maker.get("projects", {}).get(key[1])
                require(project and project["status"] == "complete" and "capture_paid" in project,
                        "capture has no paid manufacturing receipt")
                formula = recipe(db, project["recipe"])
                totals[key] = (formula["outputs"][0]["entry"], project["quality"], project["capture_paid"], 0)
            entry, quality, paid, counted = totals[key]
            require(line["entry"] == entry and line.get("quality", "standard") == quality,
                    "captured dose does not match paid manufacturing")
            counted += captured["mp"] * (qty.amount(line) // qty.SCALE)
            require(counted <= paid, "captured mana exceeds manufactured supply")
            totals[key] = (entry, quality, paid, counted)


ENDURANCE_PIN = "720bb5f108be1660bba87f38a4350b202fafcb260ee8eadb4396540ba35b25a6"
ENDURANCE_CHANNEL = "attribute:VIT"
ENDURANCE_KEY = "consumable.endurance_elixir"


def endurance_terms(ref, data, factor):
    import hashlib
    source = data.get("catalogue_source")
    require(ref == {"id": ENDURANCE_KEY, "version": 1} and type(ref["version"]) is int and data["uses"] == 1
            and isinstance(source, str) and hashlib.sha256(source.encode()).hexdigest() == ENDURANCE_PIN,
            "unreviewed endurance elixir")
    return 2, 3600 * factor // 100


def sync_endurance(db, ident, actor):
    """Reproject the strongest dose into the actor's effective modifiers without touching natural VIT."""
    value = db.execute("SELECT coalesce(max(power),0) FROM effect WHERE target=? AND channel=? AND spell=?",
                       (ident, ENDURANCE_CHANNEL, ENDURANCE_KEY)).fetchone()[0]
    require(value in (0, 2), "invalid endurance power")
    if value:
        actor["modifiers"][ENDURANCE_KEY] = {"VIT": value}
    else:
        actor["modifiers"].pop(ENDURANCE_KEY, None)


def reconcile_endurance(db, ident, actor):
    """sync_endurance, then clamp HP/SP to the current ceilings (no harm event, no vitality-debt change)."""
    sync_endurance(db, ident, actor)
    c.clamp(db, actor, ident)


def reconcile_stored(db, ident):
    """Expiry or removal: reconcile the stored actor now (an in-flight copy is reconciled again when it is saved)."""
    actor = c.load(db, ident)
    if ENDURANCE_KEY in actor["modifiers"]:
        reconcile_endurance(db, ident, actor)
        combat.save(db, ident, actor)


def debit(db,actor,data,batch,station_id,vessel,reservoirs=()):
    for needed in data["inputs"]:
        remaining=qty.amount(needed)*batch
        for g in list(actor["gear"]):
            if g["entry"]!=needed["entry"] or eq.where(g) not in {"carried","pouch","backpack"}: continue
            if any(p["status"] in ("working", "choice") and eq.identity(g) in (p["station"], p["vessel"])
                   for p in actor.get("projects", {}).values()):
                continue
            if eq.identity(g) in (station_id,vessel) or g.get("enchants") or eq.identity(g) in actor.get("charges",{}): continue
            n=min(remaining,qty.amount(g))
            eq.take_subunits(actor,g,n);remaining-=n
            if not remaining: break
        require(remaining==0,"insufficient usable ingredients")
    plan = data["production"]
    mp = BINDING_MP[plan["tier"]] if plan["type"] == "enchant" else plan["mp"] * batch
    draws = {}
    if reservoirs:
        # R-M8-07(c): an alchemy bill may draw on declared, accessible precharged reservoirs first (each with an
        # explicit limit), then personal MP. Never vitality; no ambient or remote mana.
        require(plan["type"] == "alchemy" and mp, "reservoirs fund only a magical alchemy bill")
        draws, mp = eq.quote_reservoir_draws(db, actor, reservoirs, mp)
    require(not mp or mp<=(c.spendable_mp(actor) or 0),"insufficient personal mana")
    eq.spend_reservoir_draws(db, actor, draws)
    if mp: actor["resources"]["mp"]-=mp
    return mp + sum(draws.values())


def methodical(required):
    """25% less work, rounded up to whole minutes, never more than before."""
    return min(required, -(-required * 3 // 240) * 60)


def device(db, data):
    """A nonmagical mechanical device: a mundane object made with Artifice."""
    return data["skill"] == "Artifice" and mundane_object(db, data)


def craft_rate(db, actor, data):
    """The maker's personal progress per second of work: Efficient Craftsman, and Master Artificer on a device."""
    from fractions import Fraction
    fx = c.perk_effects(db, actor)
    rate = Fraction(max([100] + fx.get("mundane_craft_pct", [])), 100) if mundane_object(db, data) else Fraction(1)
    return rate * Fraction(max([100] + fx.get("device_craft_pct", [])), 100) if device(db, data) else rate


def work_time(project, rate):
    """Seconds of real work left at this rate."""
    left = project["required"] - project["worked"]
    return -(-left * rate.denominator // rate.numerator)


def credit(project, seconds, rate):
    project["worked"] = min(project["required"], project["worked"] + int(seconds * rate))


def start(db,actor,a):
    key=identifier(a["project"])
    projects=actor.setdefault("projects",{})
    require(key not in projects and a["recipe"] in actor.get("recipes",[]),"unknown recipe or used project id")
    data=recipe(db,a["recipe"]);p=data["production"]
    imprint=maker_choice(db,a["actor"],data,a.get("imprint"))
    batch=integer(a["batch"],1,10000)
    if "inscribe" in p:   # the spell's normal mana, once for each scroll, paid now by a maker who knows the spell
        from .catalogue_map import spell_program
        from .workings import potency
        ref=dict(id=p["inscribe"],version=1);entry=c.record(db,ref,{"spell"});prog=spell_program(ref,entry)
        plan=combat.spell_plan(db,dict(requirements=prog["requirements"],distance_m=0),actor,ref,entry,"ritual" in prog)
        imprint=potency(plan)
        data=dict(data,production=dict(p,mp=plan["cost"]))
    station(db,actor,a["station"],data,batch,ident=a["actor"])
    quality=a["quality"]
    require(quality in eq.QUALITIES and eq.QUALITIES.index(quality)<=eq.QUALITIES.index(p["quality_limit"]),"material quality limit")
    vessel=a.get("vessel")
    if p["type"]=="enchant":
        item=eq.lot(actor,vessel)
        require(batch==1 and eq.where(item) in eq.ON_BODY and qty.amount(item)==qty.SCALE and item.get("condition",1)>0 and actor["aptitude"]=="Kindled" and combat.rank(actor,"Enchanting")>0,"ineligible enchanter or vessel")
        require(actor["stats"]["INT"]>=(-3,-1,1,3,5,7)[p["tier"]],"binding INT gate")
        binding = bindings.definition(db, p["binding"])
        require(binding["tier"] == p["tier"], "binding recipe mismatch")
        bindings.require_vessel(db, item, binding)
        require("reviewed_vessel" not in data or item["entry"] == data["reviewed_vessel"], "unreviewed binding vessel")
        require(all(ref["id"]!=p["binding"]["id"] for ref in item.get("enchants",[])),"binding already present on vessel")
        used=sum(c.record(db,ref,{"enchantment"})["item_capacity"] for ref in item.get("enchants",[]))
        for ref in item.get("enchants", []):
            prior = bindings.definition(db, ref)["binding"]
            require(any(prior.get(field) != binding["binding"].get(field) for field in ("group","scope","attribute")),
                    "same family already bound")
        excess = used + binding["item_capacity"] - eq.item_info(db,item)["capacity"]
        if excess > 0:
            bindings.experiment(db, item, p, excess, a.get("accept_risk"))
        else:
            require("risk" not in p, "wrong procedure for this capacity")
        require(quality==item.get("quality","standard"),"use existing vessel quality")
    elif p["type"]=="repair":
        item=eq.lot(actor,vessel)
        info=eq.item_info(db,item)
        require(batch==1 and item["entry"]==p["vessel_entry"] and eq.where(item) in eq.ON_BODY and qty.amount(item)==qty.SCALE and
                info["condition"] is not None and 0<info["condition"]<info["maximum"] and info["quality"]==quality,"unsuitable repair target")
    else: require(vessel is None,"unexpected vessel")
    if vessel is not None:
        require(not any(proj["vessel"]==vessel and proj["status"] in ("working","choice") for proj in projects.values()),"vessel already committed")
    composite = boolean(a.get("composite", False))
    if composite:
        spec = p.get("composite")
        require(spec and eq.QUALITIES.index(quality) <= eq.QUALITIES.index(spec["quality_limit"]), "unavailable composite")
        inputs = [line for line in data["inputs"] if line != spec["replaces"]] + spec["components"]
        data = dict(data, inputs=inputs)
    if "material" in a:
        require(not composite, "choose the composite or another material")
        data = remade(db, data, a["material"])
    effort = EFFORT.get(quality, 1) if p["type"] in ("craft", "alchemy") else 1
    required = duration(data, batch) * effort
    if "method" in a:   # Master of Methods, chosen once as the project starts
        require(a["method"] in ("check", "time") and mundane_object(db, data) and c.perk_effect(db, actor, "method_check"), "no such project method")
        if a["method"] == "time": required = methodical(required)
    resin = None
    if "resin" in a:
        resin = eq.lot(actor, identifier(a["resin"]))
        require(eq.where(resin) in eq.HAND | {"carried", "pouch"} and eq.identity(resin) not in (a["station"], vessel),
                "resin lot is not accessible")
        required = repair_duration(db, data, resin["entry"])
        eq.take(actor, resin, 1)
    reserved = 0
    if "capture" in p:
        highest = eq.QUALITIES[min(eq.QUALITIES.index(quality) + 1, eq.QUALITIES.index(p["quality_limit"]))]
        reserved = capture_amount(p["capture"], highest) * batch
        require(actor["aptitude"] == "Kindled" and (c.spendable_mp(actor) or 0) >= reserved,
                "insufficient personal mana for captured-energy reservation")
        actor["resources"]["mp"] -= reserved
    spent = debit(db,actor,data,batch,a["station"],vessel,a.get("reservoirs",()))
    project=dict(recipe=a["recipe"],station=a["station"],batch=batch,quality=quality,vessel=vessel,
                 required=required,worked=0,status="working")
    if reserved:
        project["capture_reserved"] = reserved
    if resin is not None:
        project["resin"] = resin["entry"]
    if composite:
        project["composite"] = True
    if imprint is not None:
        project["imprint"] = imprint
    if "method" in a:
        project["method"] = a["method"]
    if "material" in a:
        project["material"] = a["material"]
    if effort > 1:
        project["effort"] = effort
    if "risk" in p:
        project["risk_consent"] = True
    projects[key]=project
    return dict(project=key,required_seconds=project["required"],spent_mp=spent,
                **({"capture_reserved": reserved} if reserved else {}))


def complete(db,actor,key,project,data,quality,*,ident=None):
    if project["vessel"] is not None:
        g=eq.lot(actor,project["vessel"])
        require(eq.where(g) in eq.ON_BODY and g.get("condition",1)>0,"vessel unavailable")
        if data["production"]["type"]=="repair":
            require(g["entry"]==data["production"]["vessel_entry"],"repair vessel mismatch")
            eq.condition(db,g,{"op":"repair","points":data["production"]["repair_points"]})
        else:
            plan = data["production"]
            binding = plan["binding"]
            g.setdefault("enchants", []).append(binding)
            if bindings.definition(db, binding)["binding"].get("energy"):
                g.setdefault("energy", {})[binding["id"]] = bindings.new_state(db)
            if "risk" in plan:
                g["experiment"] = dict(recipe=project["recipe"], result="bound", instability=plan["risk"]["instability"])
                project["risk_result"] = "bound"
    else:
        for i,output in enumerate(data["outputs"]):
            line = dict(lot="output/"+key+"/"+str(i), entry=output["entry"], quality=quality, **output_imprint(db, actor, project, output["entry"]),
                        **({"material": project["material"]} if "material" in project else {}))
            if "capture" in data["production"]:
                per_unit = capture_amount(data["production"]["capture"], quality)
                release_capture(db, actor, project, per_unit * project["batch"])
                project["capture_paid"] = per_unit * project["batch"]
                line["capture"] = dict(mp=per_unit, maker=ident, project=key)
            actor["gear"].append(qty.put(line, qty.amount(output)*project["batch"]))
    project.update(status="complete",quality=quality)


def project_action(db,actor,a,rolls):
    key=identifier(a["project"]);project=actor.get("projects",{}).get(key)
    require(project,"unknown project")
    data=recipe(db,project["recipe"]);p=data["production"]
    w=resources_for_work(db, actor, project, data, ident=a["actor"])
    if a["op"]=="work_project":
        require(project["status"]=="working" and project["worked"]<project["required"],"project has no work due")
        requested=integer(a["seconds"],1)
        start=kernel.state(db)["seconds"]
        rate = craft_rate(db, actor, data)
        limit = min(requested, work_time(project, rate))
        if w.get("ends") is not None:
            limit = min(limit, w["ends"] - start)
        def lost():
            # QA-P2-12: the same access check the work started with, against the post-event state. A closure, an
            # inoperable facility or a revoked grant ends earned work at the event's second, as for queued work.
            # The common local-access gate (atlas) applies to portable and fixed stations alike.
            from . import atlas
            where = atlas.presence(db, a["actor"])
            if where["kind"] == "place" and not atlas.accessible(db, where["place"]):
                return True
            try:
                resources_for_work(db, c.load(db, a["actor"]), project, data, ident=a["actor"])
            except ValueError:
                return True
            return False
        result=combat.hold(db,[(a["actor"],actor)],limit,until=lost)
        elapsed=result["seconds"]-start
        project=actor["projects"][key]
        credit(project, elapsed, rate)
        actor["rest_until"]=None
        return {**result,"worked":project["worked"],"required":project["required"]}
    if a["op"]=="resolve_project":
        require(project["status"]=="choice","no pending project choice")
        if a["choice"]=="rework":
            extension=(duration(data,project["batch"])*project.get("effort",1)*project["extension_percent"]+99)//100
            project.update(required=project["required"]+extension,status="working")
        else:
            require(a["choice"]=="lower" and p["type"]=="craft" and a.get("quality") in eq.QUALITIES and eq.QUALITIES.index(a["quality"])<eq.QUALITIES.index(project["quality"]),"choose a lower feasible quality")
            complete(db,actor,key,project,data,a["quality"],ident=a["actor"])
        del project["extension_percent"]
    else:
        require(project["status"]=="working" and project["worked"]==project["required"],"work incomplete")
        attr=p["attribute"]
        q=eq.QUALITIES.index(project["quality"])
        aid=0
        if p["type"]=="enchant":  # an enchanting focus of the binding's currents aids the binding check
            import json as _json
            b=c.record(db,p["binding"],{"enchantment"})
            currents=_json.loads(b["catalogue_source"])["currents"] if "catalogue_source" in b else b.get("currents",[])
            aid=eq.focus_bonus(db,actor,"enchanting",currents)
        if "resin" in project and "last_degree" not in project:
            aid += 2  # The one authored check; subsequent rework uses its ordinary interval and check.
        if project.get("tempered"): aid+=2 if project["tempered"] is True else project["tempered"]   # Tempering Frame, or a linked spell
        quality_dc=QUALITY_DC[q] if p["type"] in ("craft","alchemy") else 0
        if mundane_object(db,data):
            # M8.1 perks: Methodical Craftsman (+2; the known recipe and validated station are the design and tools),
            # Master Artisan (superior and masterwork modifiers only).
            aid+=c.perk_effect(db,actor,"mundane_craft_check")
            ease=c.perk_effect(db,actor,"mundane_craft_quality_dc_reduction") if eq.QUALITIES[q] in ("superior","masterwork") else 0
            if device(db,data):   # Master Artificer's check; Enginewright from fine upward, never with Master Artisan
                aid+=c.perk_effect(db,actor,"device_craft_check")
                if q>=eq.QUALITIES.index("fine"): ease=max(ease,c.perk_effect(db,actor,"device_quality_dc_reduction"))
            quality_dc-=ease
            if project.get("method")=="check" and "last_degree" not in project: aid+=c.perk_effect(db,actor,"method_check")
        from .ancestry import skill_bonus
        check=rolls.check("Complete production",attr,c.derived(db,actor)["effective"][attr],combat.rank(actor,data["skill"]),
                          max(WORKSHOP[w["grade"]],forge(db,a["actor"],data))+aid+skill_bonus(actor,data["skill"]),p["base_dc"]+quality_dc,who=actor)  # R-M8-07(b)
        degree=check["degree"]
        if degree=="severe failure":
            project["status"] = "failed"
            if "capture_reserved" in project:
                release_capture(db, actor, project, 0)
            for i, line in enumerate(p.get("salvage", [])):
                recovered = dict(lot=f"salvage/{key}/{i}", entry=line["entry"])
                actor["gear"].append(qty.put(recovered, qty.amount(line) * project["batch"]))
            if "risk" in p:
                project["risk_result"] = p["risk"]["severe"]
                if project["risk_result"] == "destroy":
                    actor["gear"].remove(eq.lot(actor, project["vessel"]))
                    actor.get("charges", {}).pop(project["vessel"], None)
        elif degree in ("near success","failure"):
            project.update(status="choice",extension_percent=10 if degree=="near success" else 25)
        else:
            improve=degree in ("extraordinary success","exceptional success") and p[degree.split()[0]]=="improve"
            ceiling = p["composite"]["quality_limit"] if project.get("composite") else p["quality_limit"]
            target=min(q+int(improve),eq.QUALITIES.index(ceiling))
            complete(db,actor,key,project,data,eq.QUALITIES[target],ident=a["actor"])
        project["last_degree"]=degree
    result = dict(project)
    if fixed_station(project["station"]):
        result["station"] = "fixed workshop"
    return result


def forge(db,ident,data):
    """Forge of Embers: +3 to eligible Smithing checks at its forge, in place of a smaller workshop bonus."""
    if data["skill"]!="Smithing": return -99
    from .workings import place_best
    best=place_best(db,ident,"smithing")
    return best[1]["smithing"] if best else -99


def mundane_object(db,data):
    """A mundane non-consumable craft: a craft recipe with no mana whose every output is not a consumable."""
    p=data["production"]
    return p["type"]=="craft" and not p["mp"] and bool(data.get("outputs")) and all(
        kernel.lookup(db,o["entry"]["id"],o["entry"]["version"])["kind"]!="consumable" for o in data["outputs"])


def validate_projects(db,actor,ident=None):
    recipes=actor.get("recipes",[])
    c.distinct(recipes)
    for ref in recipes: recipe(db,ref)
    assignment=actor.get("assigned_work")
    if assignment:
        fields(assignment,("project","since","due"))
        proj=actor["projects"].get(assignment["project"])
        require(proj and proj["status"]=="working","missing assigned project")
        if fixed_station(proj["station"]):
            principal = facility_principal(db, proj["station"])
            require(ident is None or ident == principal, "workshop claim principal mismatch")
            validate_facility_claim(db, principal, assignment, proj["station"])
        else:
            resources_for_work(db, actor, proj, recipe(db, proj["recipe"]))
        since=integer(assignment["since"],0,kernel.state(db)["seconds"])
        integer(assignment["due"], max(since + 1, kernel.state(db)["seconds"]), since+proj["required"]-proj["worked"])
    for key,proj in actor.get("projects",{}).items():
        identifier(key)
        fields(proj,("recipe","station","batch","quality","vessel","worked","required","status"),("last_degree","extension_percent","risk_consent","risk_result","composite","resin","capture_reserved","capture_paid","imprint","method","material","effort","tempered"))
        require((proj.get("tempered",True) is True or proj["tempered"] in (2,3)) and proj["recipe"] in recipes and proj["quality"] in eq.QUALITIES,"invalid project terms")
        data=recipe(db,proj["recipe"])
        if "imprint" in proj:
            validate_imprint(db, data["outputs"][0]["entry"], proj["imprint"])
        if boolean(proj.get("composite", False)):
            spec = data["production"].get("composite")
            require(spec and eq.QUALITIES.index(proj["quality"]) <= eq.QUALITIES.index(spec["quality_limit"]), "invalid composite")
        risk = data["production"].get("risk")
        require(("risk_consent" in proj) == bool(risk) and (not risk or proj["risk_consent"] is True), "invalid risk consent")
        if risk and proj["status"] in ("failed", "complete"):
            require(proj.get("risk_result") == ("bound" if proj["status"] == "complete" else risk["severe"]), "invalid risk result")
        else:
            require("risk_result" not in proj, "unexpected experimental result")
        batch=integer(proj["batch"],1,10000)
        if fixed_station(proj["station"]):
            principal = facility_principal(db, proj["station"])
            require(ident is None or principal == ident, "workshop project principal mismatch")
            resolve_facility(db, principal, proj["station"], data, batch, current=False)
        else:
            label(proj["station"])
        if proj["vessel"] is not None: identifier(proj["vessel"])
        require((proj["vessel"] is not None)==(data["production"]["type"] in ("repair","enchant")),"vessel mismatch")
        base_required = duration(data, batch)
        if "effort" in proj:   # absent on projects begun before B-4, and on ordinary quality
            require(proj["effort"] in EFFORT.values() and data["production"]["type"] in ("craft", "alchemy"), "invalid project effort")
            base_required *= proj["effort"]
        if "material" in proj:
            require("composite" not in proj, "invalid project material")
            remade(db, data, proj["material"])
        if "method" in proj:
            require(proj["method"] in ("check", "time") and mundane_object(db, data), "invalid project method")
            if proj["method"] == "time": base_required = methodical(base_required)
        if "resin" in proj:
            require(batch == 1, "resin treats one repair")
            base_required = repair_duration(db, data, proj["resin"])
            if "last_degree" not in proj:
                require(proj["required"] == base_required, "unsettled resin work interval mismatch")
        integer(proj["worked"],0,integer(proj["required"],base_required))
        capture = data["production"].get("capture")
        open_capture = capture is not None and proj["status"] in ("working", "choice")
        paid_capture = capture is not None and proj["status"] == "complete"
        require(("capture_reserved" in proj) == open_capture and ("capture_paid" in proj) == paid_capture,
                "captured-energy project state mismatch")
        if open_capture:
            highest = eq.QUALITIES[min(eq.QUALITIES.index(proj["quality"]) + 1,
                                        eq.QUALITIES.index(data["production"]["quality_limit"]))]
            require(integer(proj["capture_reserved"]) == capture_amount(capture, highest) * batch,
                    "incorrect personal-MP reservation")
        if paid_capture:
            require(integer(proj["capture_paid"]) == capture_amount(capture, proj["quality"]) * batch,
                    "incorrect final captured mana")
        require(proj["status"] in ("working","complete","failed","choice"),"invalid project state")
        require(proj["status"]=="working" or proj["worked"]==proj["required"],"incomplete settled project")
        require(("extension_percent" in proj)==(proj["status"]=="choice"),"invalid rework state")
        if proj["status"]=="choice": require(proj["extension_percent"] in (10,25),"invalid rework terms")


def area_dose(db, actor, ident, declaration, terms, factor, rolls, what="manufactured burst"):
    """Resolve a DM's bounded exposure declaration through the existing D08 harm transaction."""
    fields(declaration, ("point", "distance_m", "exposed"), ("excluded",))
    label(declaration["point"])
    integer(declaration["distance_m"], 0, terms["distance"])
    exposed, excluded = declaration["exposed"], declaration.get("excluded", [])
    require(isinstance(exposed, list) and 1 <= len(exposed) <= 64
            and isinstance(excluded, list) and len(excluded) <= 64, "bounded area declaration required")
    people = {}
    for target in exposed:
        fields(target, ("target", "basis", "separation_m", "harm"))
        who = identifier(target["target"])
        require(who not in people, "duplicate exposure")
        label(target["basis"])
        integer(target["separation_m"], 0, terms["radius"])
        other = actor if who == ident else c.load(db, who)
        combat.living(other)
        from .atlas import colocated
        require(colocated(db, [ident, who]), "exposed creature is not present")
        combat.harm_for(db, other, target["harm"])
        require(target["harm"]["penetration"] == 0, "dose does not penetrate armor")
        people[who] = other
    excluded_ids = set()
    for target in excluded:
        fields(target, ("target", "reason"))
        who = identifier(target["target"])
        require(who not in people and who not in excluded_ids, "conflicting area exposure")
        label(target["reason"])
        excluded_ids.add(who)
    from .atlas import together
    together(db, [ident, *people])
    # Determine both resistance and damage terms before the first roll. An area dose has no caster SPI.
    modifiers = {who: c.derived(db, other)["effective"][terms["stat"]] for who, other in people.items()}
    combat.consume_turn(db, ident)
    combat.reveal(db, ident)
    results = {}
    for target in exposed:
        who = target["target"]
        other = people[who]
        resisted = rolls.check("Resist " + what, terms["stat"], modifiers[who], 0, 0, terms["dc"], who=other)["met_dc"]
        raw = rolls.dice(what.capitalize() + " damage", terms["count"], 6) * factor // 100
        dealt = combat.damage(db, who, other, raw // (2 if resisted else 1), terms["channel"],
                              target["harm"], rolls, supernatural=True)
        results[who] = {"resisted": resisted, "damage": dealt}
    for who, other in people.items():
        if who != ident:
            combat.save(db, who, other)
    actor["rest_until"] = None
    return {"targets": results, "radius_m": terms["radius"]}



def charge_bound_reservoir(db, actor, action):
    require(getattr(kernel, "BOUND_CHARGE_V1", False), "bound charging awaits shared time dispatch")
    line = eq.lot(actor, identifier(action["lot"]))
    require(eq.where(line) in eq.RESERVOIR_LOCATIONS and qty.amount(line) == qty.SCALE,
            "own accessible reservoir required")
    focus = c.record(db, line["entry"], {"focus"})
    currents = focus.get("profile", {}).get("compatible_currents", [])
    require(actor["aptitude"] == "Kindled" and actor["resources"]["mp"] is not None
            and ("any" in currents or set(currents).intersection(actor["affinities"])), "compatible Kindled donor required")
    balance = eq.reservoir_balance(db, line)
    amount = integer(action["amount"], 1)
    require(not balance["stranded"] and amount <= balance["capacity"] - balance["stored"]
            and amount <= c.spendable_mp(actor), "insufficient mana or bound storage")
    # QA-P2-06: the authored Reservoir Keeper percentage, as on the ordinary reservoir path (60 s per MP at 100%).
    pct = max([100] + c.perk_effects(db, actor).get("reservoir_transfer_pct", []))
    start = kernel.state(db)["seconds"]
    result = combat.hold(db, [(action["actor"], actor)], -(-amount * 60 * 100 // pct))
    transferred = min(amount, (result["seconds"] - start) * pct // 6000)
    line = eq.lot(actor, identifier(action["lot"]))
    balance = eq.reservoir_balance(db, line)
    balance["stored"] += transferred
    line["bound_mp"] = balance
    actor["resources"]["mp"] -= transferred
    actor["rest_until"] = None
    return {**result, "transferred": transferred}


def dispatch(db,a,aid,slot,rng,*,dm=False):
    from .adjudication import projection
    a=dict(a);visibility=a.pop("roll_visibility",{})
    op=a["op"]
    from .enchanting import released
    params={"move_item":("lot","count","location"),"transfer_item":("lot","count","target","new_lot"),"wear_item":("lot","points","event"),
            "learn_recipe":("recipe","source"),"renew_project_grant":("project","grant"),"charge_bound_reservoir":("lot","amount"),"start_project":("project","recipe","station","quality","batch"),
            "queue_project":("project","seconds"),"pause_project":("project",),"work_project":("project","seconds"),"finish_project":("project",),"resolve_project":("project","choice"),
            "use_item":("lot",),"unbind_item":("lot","binding"),"set_binding":("lot","binding","enabled"),"activate_binding":("lot","binding")}
    optional={"resolve_project":("quality",),"start_project":("vessel","accept_risk","composite","reservoirs","resin","imprint","method","material"),"move_item":("new_lot","micros"),"transfer_item":("micros",),"use_item":("safe","target_lot","area","scene","cast","attested","patient","injury_id")}
    fields(a,("op","actor","public")+params[op],optional.get(op,()))
    if "area" in a:
        require(dm and "target_lot" not in a and "safe" not in a, "DM area adjudication required")
    if "scene" in a:
        require(dm and "area" not in a and "target_lot" not in a, "DM scene adjudication required")
    public=boolean(a["public"])
    ident=a["actor"];actor=c.load(db,ident)
    combat.living(actor,True)
    rolls=combat.Rolls(rng);result={}
    in_battle=db.execute("select active from encounter_guard").fetchone()[0]
    if op not in ("use_item","move_item"): require(not in_battle,"this operation requires out-of-combat handling")
    if op=="charge_bound_reservoir":
        result=charge_bound_reservoir(db, actor, a)
    elif op=="renew_project_grant":
        project = actor.get("projects", {}).get(identifier(a["project"]))
        require(project and project["status"] in ("working", "choice") and fixed_station(project["station"])
                and "assigned_work" not in actor, "pause fixed workshop project before changing its grant")
        station_ref = dict(project["station"], grant=identifier(a["grant"]))
        station(db, actor, station_ref, recipe(db, project["recipe"]), project["batch"], ident=ident)
        project["station"] = station_ref
    elif op=="learn_recipe":
        recipe(db,a["recipe"]);label(a["source"])
        known=actor.setdefault("recipes",[])
        require(a["recipe"] not in known,"already known")
        known.append(a["recipe"])
    elif op in ("queue_project","pause_project"): result=queue_work(db,actor,ident,a)
    elif op=="move_item":
        line=eq.lot(actor,a["lot"])
        origin=eq.outer_location(actor,line);dest=a["location"]
        outer=eq.outer_location(actor,eq.lot(actor,dest[7:])) if dest.startswith("inside/") else dest
        for place in (origin,outer):
            if place not in eq.ON_BODY: require(place.partition("/")[2]==actor["place"]["id"],"storage is elsewhere")
        if in_battle:
            before=eq.where(line)
            battle=db.execute("select round,turn from battle").fetchone()
            require(battle and db.execute("select 1 from combatant where actor=? and position=?",(ident,battle["turn"])).fetchone(),"not active combatant")
            require(origin in eq.ON_BODY and (outer in eq.ON_BODY or outer.startswith("ground/")),"storage inaccessible in battle")
            require(before!="torso" and dest!="torso","armor change requires work time")
            free_draw=(before in eq.HAND and dest=="carried") or (before=="carried" and dest in eq.HAND)
            if outer.startswith("ground/"): pass
            elif free_draw and actor.get("draw_round")!=battle["round"]: actor["draw_round"]=battle["round"]
            elif free_draw and quick_draw(db,ident,actor,line): pass
            else: combat.consume_turn(db,ident)
        if dest!=eq.where(line) and "new_lot" not in a: released(db,ident,line)
        eq.move(db,actor,a)
    elif op=="transfer_item":
        require(a["target"]!=ident,"use move_item for owned inventory")
        target=c.load(db,a["target"])
        from .atlas import colocated
        require(colocated(db,[ident,a["target"]]),"recipient not at same place")
        line=eq.lot(actor,a["lot"]);n=qty.validate(a,kernel.lookup(db,line["entry"]["id"],line["entry"]["version"]))
        require(eq.where(line) in eq.ON_BODY,"item not present")
        released(db, ident, line)
        eq.transfer_tree(db, actor, target, line, identifier(a["new_lot"]), n)
        target["carried_g"]=eq.mass(db,target);c.clamp(db,target,a["target"]);combat.save(db,a["target"],target)
    elif op=="wear_item":
        require(isinstance(a["event"], str) and a["event"] not in eq.INCIDENTAL_WEAR, "DM incidental wear required")
        result=eq.condition(db,eq.lot(actor,a["lot"]),a)
    elif op=="start_project": result=start(db,actor,a)
    elif op in ("work_project","finish_project","resolve_project"): result=project_action(db,actor,a,rolls)
    elif op=="activate_binding":
        result = bindings.activate(db, actor, eq.lot(actor, a["lot"]), a["binding"], rolls)
    elif op=="set_binding":
        g = eq.lot(actor, a["lot"])
        require(eq.active(g) and a["binding"] in g.get("enchants", []), "binding not worn")
        effect = bindings.definition(db, a["binding"])["binding"]
        require(not effect.get("kindled_only") or actor["aptitude"] == "Kindled", "Kindled use only")
        key = a["binding"]["id"]
        disabled = g.setdefault("disabled", {})
        if boolean(a["enabled"]):
            require("energy" not in effect and key in disabled, "already energized or requires activation")
            del disabled[key]
        else:
            require(effect.get("toggle") and key not in disabled, "manual deactivation unavailable")
            bindings.stop(db, g, key)
            disabled[key] = "manual"
        result = dict(enabled=a["enabled"])
    elif op=="unbind_item":
        require(combat.rank(actor,"Enchanting")>0,"trained enchanter required")
        g=eq.lot(actor,a["lot"])
        require(eq.where(g) in eq.ON_BODY and a["binding"] in g.get("enchants",[]),"binding unavailable")
        require(not any(p["vessel"] == a["lot"] and p["status"] in ("working", "choice")
                        for p in actor.get("projects", {}).values()), "committed vessel")
        released(db, ident, g, a["binding"])
        if "experiment" in g:
            plan = recipe(db, g["experiment"]["recipe"])["production"]
            require(plan["binding"] == a["binding"], "remove experimental effect first")
            del g["experiment"]
        if bindings.definition(db, a["binding"])["binding"].get("reservoir_cap"):
            balance = eq.reservoir_balance(db, g)
            g["enchants"].remove(a["binding"])
            cap = eq.reservoir_capacity(db, g)
            require(balance["stored"] + balance["stranded"] <= cap, "bound MP cannot fit after removal")
            if cap:
                g["bound_mp"] = dict(capacity=cap, stored=balance["stored"] + balance["stranded"], stranded=0)
            else:
                g.pop("bound_mp", None)
        else:
            g["enchants"].remove(a["binding"])
        g.get("disabled", {}).pop(a["binding"]["id"], None)
        g.get("energy", {}).pop(a["binding"]["id"], None)
    else:
        g=eq.lot(actor,a["lot"])
        require(eq.where(g) in {"carried","pouch"}|eq.HAND,"consumable not accessible")
        data=c.record(db,g["entry"],{"consumable"})
        factor=POTENCY_PERCENT[eq.QUALITIES.index(g.get("quality","standard"))]
        spent=True
        who, other = ident, actor   # the one who receives the dose
        if "patient" in a or "injury_id" in a:
            require(dm and not {"area","scene","target_lot","cast"} & a.keys(), "the DM confirms who receives the dose")
            shape = dedicated(g["entry"],data) or {}
            require(g["entry"]["id"] == ENDURANCE_KEY or "capture" in g or "use" in shape or "effects" in shape, "this item is not given to a patient")
        if a.get("patient", ident) != ident:
            from .atlas import colocated
            from .creatures import biological
            who = identifier(a["patient"])
            require(colocated(db, [ident, who]), "the patient is not present")
            other = c.load(db, who)
            require(other.get("life") != "dead" and not combat.in_stasis(db, who), "this patient cannot take a dose")
            biological(db, other, "this dose")
        if g["entry"]["id"] == ENDURANCE_KEY:
            require(getattr(combat, "ENDURANCE_EXPIRY_V1", False) and "area" not in a and "target_lot" not in a,
                    "endurance elixir awaits shared expiry support")
            power, seconds = endurance_terms(g["entry"], data, factor)
            combat.consume_turn(db, ident)
            effect = consumable_effect(db, ident, g["entry"], ENDURANCE_CHANNEL, power, seconds, target=who)
            reconcile_endurance(db, who, other)
            result = {"duration_seconds": seconds, "effect": effect}
        elif "scene" in a or "scene" in (dedicated(g["entry"],data) or {}):
            prog=dedicated(g["entry"],data) or {}
            require("scene" in prog, "this item needs no scene")
            require("scene" in a and "area" not in a and "target_lot" not in a, "DM scene adjudication required")
            result, spent = scene_use(db, actor, ident, g, prog, a["scene"], a.get("safe",False), factor, rolls)
            g=eq.lot(actor,a["lot"])
        elif "scroll" in (dedicated(g["entry"],data) or {}):
            from .workings import read_scroll
            require("cast" in a and "area" not in a and "target_lot" not in a and "imprint" in g, "declare the casting; this scroll needs its maker's record")
            made, spell = g["imprint"], dedicated(g["entry"],data)["scroll"]
            eq.take(actor,g,1)
            actor["carried_g"]=eq.mass(db,actor);combat.save(db,ident,actor)
            result = {"released": spell, "cast": read_scroll(db, ident, made, spell, a, rolls)}
            actor = c.load(db, ident)
            spent = False
        elif "capture" in g:
            from .catalogue_map import capture_terms
            require(getattr(c, "CAPTURE_ESCROW_V1", False) and "area" not in a and "target_lot" not in a,
                    "captured-energy use awaits shared escrow support")
            dice = capture_terms(g["entry"], data)
            require(dice and other["resources"]["mp"] is not None, "Kindled recipient required")
            ceiling = free_mana_ceiling(db, other)
            combat.consume_turn(db, ident)
            raw = rolls.dice("Stored personal mana", dice, 6) * factor // 100
            gain = min(max(0, ceiling - other["resources"]["mp"]), g["capture"]["mp"], raw)
            other["resources"]["mp"] += gain
            result = {"pool": "mp", "restored": gain}
        elif "area" in a:
            from .catalogue_map import area_dose as dose_terms
            result = area_dose(db, actor, ident, a["area"], dose_terms(g["entry"], data), factor, rolls)
        else:
            prog=consumable(g["entry"],data)
            require(prog,"missing executable consumable")
            treated = None
            cure = prog.get("cures")
            if "injury_id" in a:
                require(cure and any(i["id"] == a["injury_id"] and i["type"] == cure for i in other.get("injuries", [])), "this dose does not suit that injury")
            if "wear_treatment" in prog:
                treated = eq.lot(actor, identifier(a.get("target_lot")))
                require(eq.where(treated) in eq.ON_BODY, "treatment target is not accessible")
                eq.require_leather_vessel(db, treated)
            else:
                require("target_lot" not in a, "unexpected treatment target")
            if prog.get("application"):
                # A decision can stop world advancement before the required application time.
                _, elapsed = combat.timed_activity(db,ident,actor,prog["application"],a.get("safe",False),*([[(who,other)]] if who!=ident else []))
                require(elapsed == prog["application"], "application interrupted before completion")
                g = eq.lot(actor, a["lot"])   # QA-P2-09: the refreshed document's lots
                if treated is not None:
                    treated = eq.lot(actor, identifier(a.get("target_lot")))
            else:
                combat.consume_turn(db,ident)
            if treated is not None:
                expires = kernel.state(db)["seconds"] + eq.LEATHER_WAX_SECONDS
                treated["leather_wax_until"] = expires
                result = {"treated": eq.identity(treated), "expires": expires}
            elif "use" in prog:
                use=prog["use"]
                pool=use["pool"];maxima=c.derived(db,other)["maxima"]
                require(maxima[pool] is not None,"unavailable resource")
                cap=maxima[pool]-(other.get("vitality",0) if pool=="hp" else 0)
                locked=prog.get("lockout") and db.execute("select 1 from effect where target=? and spell=? and channel=?",(who,g["entry"]["id"],"lockout:"+g["entry"]["id"])).fetchone()
                if locked:
                    gain=0  # the authored interval: another dose has no effect, and is still consumed
                else:
                    magnitude=rolls.dice("Manufactured potency",use["count"],use["sides"],use["flat"])
                    gain=min(max(0,cap-other["resources"][pool]),(magnitude*factor+99*(use["rounding"]=="up"))//100)
                    if prog.get("lockout"): consumable_effect(db,ident,g["entry"],"lockout:"+g["entry"]["id"],0,prog["lockout"],target=who)
                if "injury_id" in a: mended(other,a["injury_id"])
                if pool=="hp" and (who!=ident or prog.get("stabilizes")): gain=combat.restore(db,who,other,{"op":"mend" if prog.get("stabilizes") else "heal"},gain,False)
                else: other["resources"][pool]+=gain
                result={"pool":pool,"restored":gain,**({"treated":a["injury_id"]} if "injury_id" in a else {})}
            else:
                effects={}
                note={}
                if "imprint" in g and "variants" not in prog: note=dict(note="Prepared for "+g["imprint"])
                from .catalogue_map import IMPRINTS
                require(g["entry"]["id"] not in IMPRINTS or "imprint" in g,"this dose has no maker's record")
                for e in prog["effects"]:
                    if "variants" in prog and prog["variants"][g["imprint"]]!=e["channel"]: continue
                    seconds=e["seconds"]*factor//100 if prog["scaled"] else e["seconds"]
                    channel=e["op"]+":"+e["channel"]
                    effects[channel]=dict(effect_id=consumable_effect(db,ident,g["entry"],channel,e["flat"],seconds,target=who,**note),seconds=seconds)
                result={"effects":effects}
            if prog["blocked"]: result["not_modelled"]=sorted(prog["blocked"])
        if spent: eq.take(actor,g,1)
        if who!=ident:
            result["patient"]=who
            c.clamp(db,other,who);combat.save(db,who,other)
    actor["carried_g"]=eq.mass(db,actor);c.clamp(db,actor,ident);combat.save(db,ident,actor)
    if rolls.records: db.execute("insert into dice values(?,?,?,?)",(aid,slot,kernel.encode(a),kernel.encode(rolls.records)))
    if public and rolls.records: result["rolls"]=projection(rolls.records,visibility)
    return result if public else {"concealed":True}


QUEUE_PREFIX="production/"
ACTIONS.update({"queue_project","pause_project"})


def queue_id(ident,key):
    return QUEUE_PREFIX+kernel.encode([ident,key])


def queue_work(db,actor,ident,a):
    key=identifier(a["project"]);p=actor.get("projects",{}).get(key)
    require(p,"unknown project")
    event=queue_id(ident,key)
    clock=kernel.state(db)["seconds"]
    if a["op"]=="queue_project":
        require("assigned_work" not in actor and p["status"]=="working","worker or project unavailable")
        data = recipe(db, p["recipe"])
        workshop = resources_for_work(db, actor, p, data, ident=ident)
        seconds = integer(a["seconds"], 1, work_time(p, craft_rate(db, actor, data)))
        if workshop.get("ends") is not None:
            seconds = min(seconds, workshop["ends"] - clock)
        due = integer(clock + seconds)
        if fixed_station(p["station"]):
            claim_facility(db, ident, key, p["station"], due)
        actor["assigned_work"]={"project":key,"since":clock,"due":due}
        db.execute("insert into scheduled(id,due,prompt,decision,visible,resolved) values(?,?,?,0,0,0) on conflict(id) do update set due=excluded.due,resolved=0",
                   (event,clock+seconds,"Production interval elapsed"))
        actor["rest_until"]=None
    else:
        assignment=actor.get("assigned_work",{})
        require(assignment.get("project")==key,"worker is not assigned to this project")
        credit(p, min(clock, assignment["due"])-assignment["since"], craft_rate(db, actor, recipe(db, p["recipe"])))
        if fixed_station(p["station"]):
            release_facility(db, ident, key)
        del actor["assigned_work"]
        db.execute("update scheduled set resolved=1 where id=?",(event,))
    return {"worked":p["worked"],"assignment":actor.get("assigned_work")}


def settle_due(db,event):
    import json
    ident,key=json.loads(event[len(QUEUE_PREFIX):])
    actor=c.load(db,ident)
    from . import atlas
    location=atlas.presence(db,ident)
    require(location["kind"]=="place" and atlas.accessible(db,location["place"]),"worksite unavailable")
    combat.living(actor, True)
    project = actor["projects"][key]
    resources_for_work(db, actor, project, recipe(db, project["recipe"]), ident=ident, settling=True)
    assignment=actor.pop("assigned_work")
    require(assignment["due"] == kernel.state(db)["seconds"], "production interval mismatch")
    require(assignment["project"]==key,"production assignment mismatch")
    if fixed_station(project["station"]):
        validate_facility_claim(db, ident, assignment, project["station"])
        release_facility(db, ident, key)
    credit(actor["projects"][key], assignment["due"]-assignment["since"], craft_rate(db, actor, recipe(db, project["recipe"])))
    combat.save(db,ident,actor)


def quick_draw(db, ident, actor, line):
    """M8.2 Quick Draw: once per turn, a weapon or handheld focus moves between hand and carried as a free minor
    action once the round's native free draw is spent; with that draw it completes one switch. Never a packed
    item (the native carried/hand rule) or armor (torso is refused above)."""
    from . import limited
    if kernel.lookup(db, line["entry"]["id"], line["entry"]["version"])["kind"] not in ("weapon", "focus"):
        return False
    use = limited.available(db, ident, actor, "quick_draw")
    if use:
        limited.spend(db, ident, use)
    return bool(use)


FACILITY_TYPES = {
    "forge", "woodshop", "sewing_bench", "leather_shop", "jewel_bench", "artifice_shop",
    "bindery", "glassworks", "kiln", "alchemy_bench", "alchemy_lab", "bench",
}
FACILITY_DM_ACTIONS = {"introduce_facility", "grant_facility", "revoke_facility", "set_facility_operational"}


def fixed_station(reference):
    return isinstance(reference, dict)


def facility_row(db, reference):
    fields(reference, ("kind", "id", "type", "grant"))
    fields(reference["type"], ("id", "version"))
    require(reference["kind"] == "fixed" and integer(reference["type"]["version"], 1, 1) == 1,
            "invalid fixed station reference")
    facility = db.execute("SELECT * FROM fixed_facility WHERE id=?", (identifier(reference["id"]),)).fetchone()
    require(facility and facility["type_id"] == reference["type"]["id"], "unknown pinned fixed workshop")
    return facility


def facility_permit(db, facility, grant, principal):
    access = db.execute("SELECT * FROM facility_grant WHERE id=?", (identifier(grant),)).fetchone()
    require(access and access["facility"] == facility["id"] and access["principal"] == principal
            and access["grantor"] == facility["operator"], "named workshop grant required")
    return access


def facility_principal(db, reference):
    facility_row(db, reference)
    grant = db.execute("SELECT principal FROM facility_grant WHERE id=?",
                       (identifier(reference["grant"]),)).fetchone()
    require(grant, "named workshop grant required")
    return grant["principal"]


def resolve_facility(db, ident, reference, recipe, batch, *, current=True):
    """Resolve a named permit and exact recipe capability, checking presence and active capacity in play."""
    from . import atlas

    facility = facility_row(db, reference)
    access = facility_permit(db, facility, reference["grant"], ident)
    require(facility["type_id"] == recipe["facility"] and batch <= facility["batch_limit"],
            "facility or batch capacity mismatch")
    if current:
        now = kernel.state(db)["seconds"]
        require(facility["operational"] and access["revoked"] is None and access["begins"] <= now
                and (access["ends"] is None or now < access["ends"]), "workshop unavailable or grant expired")
        presence = atlas.presence(db, ident)
        require(presence == {"kind": "place", "place": facility["place"], "version": facility["place_version"]}
                and atlas.accessible(db, facility["place"]), "worker not at open workshop")
        others = db.execute("SELECT count(*) FROM facility_claim WHERE facility=? AND actor<>?",
                            (facility["id"], ident)).fetchone()[0]
        require(others < facility["slots"], "workshop has no free slot")
    return dict(grade=facility["grade"], ends=access["ends"])


def claim_facility(db, ident, project, reference, due):
    db.execute("INSERT INTO facility_claim(actor,project,facility,permit,due) VALUES(?,?,?,?,?)",
               (ident, project, reference["id"], reference["grant"], due))


def release_facility(db, ident, project):
    db.execute("DELETE FROM facility_claim WHERE actor=? AND project=?", (ident, project))


def validate_facility_claim(db, ident, assignment, station):
    saved = db.execute("SELECT project,facility,permit,due FROM facility_claim WHERE actor=?", (ident,)).fetchone()
    require(saved and tuple(saved) == (assignment["project"], station["id"], station["grant"], assignment["due"]),
            "workshop assignment claim mismatch")
    access = facility_permit(db, facility_row(db, station), station["grant"], ident)
    require(access["ends"] is None or assignment["due"] <= access["ends"], "assignment exceeds workshop permit")


def facility_admin(db, action):
    """Call only from authenticated DM dispatch. Never auto-create a paid permit."""
    op = action["op"]
    now = kernel.state(db)["seconds"]
    if op == "introduce_facility":
        fields(action, ("op", "id", "type", "place", "operator", "grade", "batch_limit", "slots", "operational"))
        fields(action["type"], ("id", "version"))
        place = action["place"]
        fields(place, ("id", "version"))
        c.record(db, place, {"place"})
        c.load(db, identifier(action["operator"]))
        kind = action["type"]["id"]
        require(isinstance(kind, str) and kind in FACILITY_TYPES and action["grade"] in WORKSHOP
                and (kind != "bench" or place["id"] == "fixture.place"), "unreviewed workshop type or grade")
        ident = identifier(action["id"])
        require(not db.execute("SELECT 1 FROM fixed_facility WHERE id=?", (ident,)).fetchone(), "duplicate workshop")
        db.execute("INSERT INTO fixed_facility VALUES(?,?,?,?,?,?,?,?,?,?)",
                   (ident, kind, integer(action["type"]["version"], 1, 1), place["id"], place["version"],
                    action["operator"], action["grade"], integer(action["batch_limit"], 1, 10000),
                    integer(action["slots"], 1, 10000), boolean(action["operational"])))
        return {"concealed": True}
    if op == "grant_facility":
        fields(action, ("op", "id", "facility", "principal", "grantor", "begins"), ("ends",))
        workshop = db.execute("SELECT * FROM fixed_facility WHERE id=?", (identifier(action["facility"]),)).fetchone()
        require(workshop and workshop["operator"] == identifier(action["grantor"]), "workshop operator required")
        c.load(db, identifier(action["principal"]))
        begins = integer(action["begins"], now)
        ends = integer(action["ends"], begins + 1) if "ends" in action else None
        ident = identifier(action["id"])
        require(not db.execute("SELECT 1 FROM facility_grant WHERE id=?", (ident,)).fetchone(), "duplicate workshop grant")
        db.execute("INSERT INTO facility_grant VALUES(?,?,?,?,?,?,NULL)",
                   (ident, workshop["id"], action["principal"], action["grantor"], begins, ends))
        return {"concealed": True}
    if op == "revoke_facility":
        fields(action, ("op", "grant"))
        grant = identifier(action["grant"])
        cursor = db.execute("UPDATE facility_grant SET revoked=? WHERE id=? AND revoked IS NULL", (now, grant))
        require(cursor.rowcount == 1, "no current workshop grant")
        claims = db.execute("SELECT actor FROM facility_claim WHERE permit=?", (grant,)).fetchall()
    else:
        require(op == "set_facility_operational", "unknown facility action")
        fields(action, ("op", "facility", "operational"))
        ident = identifier(action["facility"])
        operational = boolean(action["operational"])
        cursor = db.execute("UPDATE fixed_facility SET operational=? WHERE id=?", (operational, ident))
        require(cursor.rowcount == 1, "unknown fixed workshop")
        claims = [] if operational else db.execute("SELECT actor FROM facility_claim WHERE facility=?", (ident,)).fetchall()
    interrupt_facility_claims(db, claims)
    return {"concealed": True}


def interrupt_facility_claims(db, claims):
    for entry in claims:
        who = entry["actor"]
        actor = c.load(db, who)
        combat.interrupt_work(db, who, actor)
        combat.save(db, who, actor)


def interrupt_facilities_at(db, place):
    """Call at the actual authored place closure before any further time advances."""
    claims = db.execute("SELECT facility_claim.actor FROM fixed_facility "
                        "JOIN facility_claim ON facility_claim.facility=fixed_facility.id WHERE place=?",
                        (identifier(place),)).fetchall()
    interrupt_facility_claims(db, claims)


def audit_facilities(db):
    """Combined-reader checkpoint audit. Play uses single actor/facility indexed reads."""
    oversubscribed = db.execute(
        "SELECT 1 FROM facility_claim JOIN fixed_facility ON fixed_facility.id=facility_claim.facility "
        "GROUP BY facility_claim.facility HAVING COUNT(*) > slots LIMIT 1").fetchone()
    require(not oversubscribed, "capacity exceeded in saved workshop")
    import json
    for who, doc in db.execute("SELECT id,document FROM actor"):
        actor = json.loads(doc)
        for project in actor.get("projects", {}).values():
            station = project["station"]
            if fixed_station(station):
                require(facility_principal(db, station) == who, "workshop project principal mismatch")
        assignment = actor.get("assigned_work")
        claim_row = db.execute("SELECT project FROM facility_claim WHERE actor=?", (who,)).fetchone()
        if assignment:
            station = actor["projects"][assignment["project"]]["station"]
            if fixed_station(station):
                validate_facility_claim(db, who, assignment, station)
                continue
        require(claim_row is None, "orphan workshop claim")
