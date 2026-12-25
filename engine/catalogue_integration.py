"""Adapters for reviewed creative sources. Prose is data, never an executable effect."""
import hashlib
import json
from decimal import Decimal
from zipfile import ZipFile
from . import author, quantities as qty
from .kernel import encode, lookup
from .professions import ENCHANT_SECONDS, ITEM_COST, TIER_DC
from .resolution import CURRENTS, identifier, integer, label, require

MODES={"passive":"self_sustaining","activated":"self_sustaining","permanent_utility":"self_sustaining",
       "charged":"charges","triggered_charged":"charges","mana_activated":"personal_mana","reservoir":"reservoir"}


def ref(key):
    return {"id":identifier(key),"version":1}


def archive_files(path,manifest_name,hash_key):
    with ZipFile(path) as z:
        manifest=json.loads(z.read(manifest_name))
        hashes=manifest[hash_key]
        require(manifest["version"]=="0.1" and len(z.namelist())==len(hashes)+1 and
                set(z.namelist())==set(hashes)|{manifest_name},"unexpected catalogue archive")
        files={name:z.read(name) for name in hashes}
        require(all(hashlib.sha256(raw).hexdigest()==hashes[name] for name,raw in files.items()),"catalogue checksum mismatch")
        return files


def source_text(value):
    """Preserve JSON decimal numbers without passing authored quantities through a float."""
    if isinstance(value,Decimal): return str(value)
    if isinstance(value,list): return "["+",".join(source_text(x) for x in value)+"]"
    if isinstance(value,dict):
        return "{"+",".join(encode(k)+":"+source_text(value[k]) for k in sorted(value))+"}"
    return encode(value)


def material_lines(src):
    return [dict(entry=ref(line["material_id"]),**qty.from_source(line["quantity"])) for line in src]


def validate_units(db,ingredients):
    for ingredient in ingredients:
        mat=lookup(db,ingredient["material_id"],1)
        require(mat["kind"]=="material" and ingredient["unit"]==mat["data"]["profile"]["unit"],"material sale unit mismatch")
        qty.validate(qty.from_source(ingredient["quantity"]),mat)


def staged(kind,ident,name,data,deps=()):
    core={k:([] if t=="texts" else "See pinned DM source") for k,t in author.MECH.items()}
    return {**ref(ident),"kind":kind,"name":name,"tags":["dm_only","awaiting_effect_review"],
            "dependencies":list(deps),"data":{**core,**data}}


def validate_enchantment(src):
    tier=integer(src["tier"],0,5)
    require(src["visibility"]=="dm_only" and src["revision"]==1 and
            src["binding_technique_id"]=="binding."+src["id"].removeprefix("enchant.") and
            src["requires_independent_binding_knowledge"] is True,"invalid binding identity or knowledge")
    currents=src["currents"]
    require(1<=len(currents)<=2 and len(set(currents))==len(currents) and set(currents)<=set(CURRENTS),"invalid binding currents")
    require(src["min_natural_int"]==(-3,-1,1,3,5,7)[tier],"binding INT gate mismatch")
    capacity=integer(src["item_capacity_cost"],ITEM_COST[tier])
    require(tier==5 or capacity==ITEM_COST[tier],"incorrect item capacity")
    vessel=src["vessel_category"]
    require(vessel in ("weapon","fixture","focus","wearable","container","armor","shield","tool","object"),"unknown vessel class")
    energy=src["energy"];mode=src["mode"]
    require(mode in MODES and energy["type"]==MODES[mode],"energy/mode mismatch")
    exempt=vessel in ("weapon","fixture") or mode=="reservoir"
    require(integer(src["personal_arcane_load"]["load"])==(0 if exempt else capacity),"incorrect personal capacity load")
    label(src["personal_arcane_load"]["condition"]);label(src["effect"]);label(src["limitations"])
    require(src["stacking_key"]==src["id"] and src["stacking_rule"]=="identical effects strongest only; complementary effects subject to general rules; no overlapping copies on one vessel","unsupported stacking declaration")
    b=src["binding"]
    work=Decimal(b["base_work_hours"])*3600
    dc=integer(b["completion_dc"],TIER_DC[tier])
    require(work>=ENCHANT_SECONDS[tier] and (tier==5 or (work==ENCHANT_SECONDS[tier] and dc==TIER_DC[tier])),"invalid tier work/DC")
    require(b["check_attribute"]=="INT" and b["check_skill"]=="Enchanting" and b["requires_enchanting_proficiency"] is True and
            b["vessel_consumed"] is False and b["mana_cost_is_total_project_not_hourly"] is True,"invalid binding terms")
    from .professions import BINDING_MP
    require(integer(b["mana_cost_provisional"],1) == BINDING_MP[tier], "incorrect project mana")
    require(b["materials_provisional"],"binding requires materials")
    require(energy["requires_personal_mp"] is (mode=="mana_activated"),"wrong power source")
    use=src["unkindled_use"]
    if mode=="mana_activated":
        require(use=="no" and energy["vitality_substitution"] is False and energy["reservoir_substitution"] is False,"invalid personal mana terms")
        integer(energy["activation_mp"],1)
    elif mode=="reservoir":
        require(vessel=="focus" and use=="transfer requires compatible Kindled donor; no personal casting" and
                energy["initial_mp"]==0 and energy["natural_regeneration"] is False and energy["recharge_method"]=="manual_transfer","invalid reservoir terms")
        integer(energy["storage_mp"],1);integer(energy["transfer_minutes_per_mp"],1)
    else:
        require(use=="yes" or (use=="no" and vessel=="focus"),"invalid Unkindled access")
    if energy["type"] in ("charges", "personal_mana"):
        from .bindings import validate_energy
        validate_energy(energy)
    if energy["type"]=="charges":
        integer(energy["cost_per_activation"],1,integer(energy["max_charges"],1))
        integer(energy["hours_per_charge"],1)
        require(energy["initial_charges"]==0 and energy["recharge_method"]=="natural" and energy["recharge_sequential"] is True and
                energy["recharge_while_intact_and_inactive"] is True,"invalid charge or recharge policy")


def enchantment_pair(raw):
    source_json=source_text(raw)
    src=raw
    validate_enchantment(src)
    b=src["binding"];deps=[ref(key) for key in src["spell_inspiration_ids"]]
    data=dict(tier=src["tier"],item_capacity=src["item_capacity_cost"],wearer_load=src["personal_arcane_load"]["load"],
              power_source=src["energy"]["type"],catalogue_source=source_json)
    effect=staged("enchantment",src["id"],src["name"],data,deps)
    technique=staged("recipe",src["binding_technique_id"],src["name"]+" binding",
                     dict(inputs=material_lines(b["materials_provisional"]),outputs=[],skill="Enchanting",
                          work_seconds=int(Decimal(b["base_work_hours"])*3600),facility="requires reviewed vessel and facility",
                          binding_source=ref(src["id"])),[ref(src["id"])])
    return effect,technique


def import_enchantments(db,path):
    files=archive_files(path,"MANIFEST.json","sha256")
    require(set(files)=={"enchantments.json","README_DM.md","VALIDATION.json"},"unexpected enchantment file set")
    entries=json.loads(files["enchantments.json"],parse_float=Decimal)["entries"]
    require(len(entries)==len({x["id"] for x in entries})==100,"expected 100 distinct enchantments")
    records=[r for entry in entries for r in enchantment_pair(entry)]
    author.author_import(db,records)
    return {"enchantments":100,"independent_techniques":100,"gameplay_enabled":0}


def production_records(files):
    records=[]
    for src in json.loads(files["recipes.json"],parse_float=Decimal):
        records.append(staged("recipe",src["id"],src["name"],dict(inputs=material_lines(src["inputs"]),
            outputs=[dict(entry=ref(x["item_id"]),count=integer(x["quantity"],1)) for x in src["outputs"]],
            work_seconds=src["base_work_minutes"]*60,skill=src["skill"],facility=src["facility"],catalogue_source=source_text(src))))
    for src in json.loads(files["consumables.json"],parse_float=Decimal):
        p=src["production"];inputs=material_lines(p["ingredients"])
        if p["package_consumed"]: inputs.append(dict(entry=ref(p["packaging_item_id"]),count=1))
        spell=src["scroll_spell_id"]
        require(spell==p["pinned_spell_id"],"scroll source mismatch")
        mass=src["weight_kg"]*1000
        require(mass==int(mass),"nonintegral consumable mass")
        records.append(staged("consumable",src["id"],src["name"],dict(mass_g=int(mass),price_c=src["reference_price_copper"],
            uses=1,potency=src["effect"]["description"],catalogue_source=source_text(src)),[ref(spell)] if spell else []))
        records.append(staged("recipe",p["recipe_id"],src["name"]+" formula",dict(inputs=inputs,
            outputs=[dict(entry=ref(src["id"]),count=integer(src["quantity_per_batch_unit"],1))],
            work_seconds=p["work_minutes"]*60,skill=p["skill"],facility=p["facility"],formula_source=ref(src["id"]))))
    return records


def import_production(db,path):
    records=production_records(archive_files(path,"MANIFEST.json","files"))
    require(len(records)==len({x["id"] for x in records})==310,"invalid production catalogue")
    author.author_import(db,records)
    return {"recipes":150,"alchemical_formulas":80,"consumables":80,"scrolls_staged":3}


def validate_source(db,r):
    d=r["data"]
    if "catalogue_source" in d:
        src=json.loads(d["catalogue_source"],parse_float=Decimal)
        require(src["id"]==r["id"] and src["revision"]==r["version"] and src["name"]==r["name"] and src["visibility"]=="dm_only","catalogue identity mismatch")
        if r["kind"]=="enchantment":
            validate_enchantment(src)
            require("binding" not in d and (d["tier"],d["item_capacity"],d["wearer_load"],d["power_source"])==
                    (src["tier"],src["item_capacity_cost"],src["personal_arcane_load"]["load"],src["energy"]["type"]),"binding projection mismatch")
            validate_units(db,src["binding"]["materials_provisional"])
            for key in src["spell_inspiration_ids"]: require(lookup(db,key,1)["kind"]=="spell","invalid inspiration")
        elif r["kind"]=="recipe":
            require(d["outputs"]==[dict(entry=ref(o["item_id"]),count=o["quantity"]) for o in src["outputs"]] and
                    d["work_seconds"]==src["base_work_minutes"]*60 and d["skill"]==src["skill"] and d["facility"]==src["facility"],"manufacturing projection mismatch")
            validate_units(db,src["inputs"])
            require(d["inputs"]==material_lines(src["inputs"]),"material bill mismatch")
        else:
            validate_units(db,src["production"]["ingredients"])
            require((d["mass_g"],d["price_c"],d["potency"])==(src["weight_kg"]*1000,src["reference_price_copper"],src["effect"]["description"]),"consumable projection mismatch")
            if src["scroll_spell_id"]:
                spell=lookup(db,src["scroll_spell_id"],1)
                require(spell["kind"]=="spell" and spell["data"]["tier"]==src["tier"] and "use" not in d,"scroll must retain its pinned spell")
    if "formula_source" in d or "binding_source" in d:
        binding="binding_source" in d
        target=d["binding_source" if binding else "formula_source"]
        original=lookup(db,**target)
        src=json.loads(original["data"]["catalogue_source"],parse_float=Decimal)
        source=src["binding" if binding else "production"]
        bill=material_lines(source["materials_provisional" if binding else "ingredients"])
        if not binding and source["package_consumed"]: bill.append(dict(entry=ref(source["packaging_item_id"]),count=1))
        expected_outputs=[] if binding else [dict(entry=target,count=src["quantity_per_batch_unit"])]
        seconds=source["base_work_hours"]*3600 if binding else source["work_minutes"]*60
        require(d["work_seconds"]==seconds and d["outputs"]==expected_outputs and "production" not in d,"unreviewed production mapping")
        require(d["inputs"]==bill and r["id"]==(src["binding_technique_id"] if binding else source["recipe_id"]),"invalid derived recipe")


def binding_review(db,actor_id,lot_id,binding_ref):
    """DM review of an actual vessel; generic form and physical capacity are independent checks."""
    from . import bindings, characters as c, equipment as eq
    actor=c.load(db,actor_id)
    lot=eq.lot(actor,lot_id)
    vessel=lookup(db,**lot["entry"])
    definition=lookup(db,**binding_ref)
    require(definition["kind"]=="enchantment" and "catalogue_source" in definition["data"],"authored enchantment required")
    src=json.loads(definition["data"]["catalogue_source"])
    category=src["vessel_category"]
    form="needs authored compatibility"
    if category in ("weapon","focus","shield","armor"):
        form="matching class" if vessel["kind"]==category else "incompatible class"
    elif vessel["kind"]=="equipment": form="matching class"
    effect = bindings.catalogue_effect(binding_ref, definition["data"])
    if effect and form == "matching class":
        try:
            bindings.require_vessel(db, lot, dict(binding=effect))
        except ValueError as exc:
            form = str(exc)
    maximum=eq.item_info(db,lot)["capacity"]
    used=sum(c.record(db,x,{"enchantment"})["item_capacity"] for x in lot.get("enchants",[]))
    duplicate=any(x["id"]==binding_ref["id"] for x in lot.get("enchants",[]))
    technique=ref(src["binding_technique_id"])
    return dict(form=form,item_capacity=maximum,item_load_before=used,item_load_after=used+src["item_capacity_cost"],
                within_item_capacity=used+src["item_capacity_cost"]<=maximum,duplicate_on_vessel=duplicate,
                potential_personal_load=src["personal_arcane_load"]["load"],activation_mode=src["mode"],
                energy_type=src["energy"]["type"],unkindled_use=src["unkindled_use"],known_technique=technique in actor.get("recipes",[]),
                meets_natural_int=actor["stats"]["INT"]>=src["min_natural_int"],
                reviewed_effect=effect is not None, gameplay_enabled=False)

def population_record(src):
    from .kernel import ROOT
    from . import people
    raw = source_text(src)
    if people.key_of(src):   # S10: the engine's own rows
        require(raw == people.raw(people.key_of(src)), "unreviewed population source")
        return people.record(people.key_of(src))
    digest = hashlib.sha256(raw.encode()).hexdigest()
    if src["revision"] == 2:   # approved authoring A1/A3/A5: a reviewed creature amendment with its own pin
        from .creatures import AMENDMENT_PINS
        require(AMENDMENT_PINS.get(src["id"]) == digest, "unreviewed population source")
    else:
        pins = json.loads((ROOT/"catalogues/m6-pins.json").read_text())
        require(pins.get(src["id"]) == digest and src["revision"] == 1, "unreviewed population source")
    require(src["implementation_status"] == "authored_requires_mapping", "invalid staging")
    if src["id"].startswith("ancestry."):
        require(not any(src[k] for k in ("affinity_grants","natural_attribute_adjustments","starting_budget_adjustments")),
                "unsupported ancestry grant")
        row = staged("ancestry",src["id"],src["name"],dict(traits=src["traits"], limits=src["limitations"]))
        row["tags"][0] = "player"
    else:
        require(src["scaling"] == "none" and src["visibility"] == "dm_only", "invalid creature policy")
        row = staged("creature",src["id"],src["name"],dict(attributes=src["attributes"],
                     attacks=[src["attack"]["name"]], resistances=[], habitat=", ".join(src["habitat"]),
                     conduct=src["behavior"]), [ref(x["material_id"]) for x in src["harvest_candidates"]])
    row["data"]["m6_source"] = raw
    row["version"] = src["revision"]
    return row


def import_population(db, path):
    files = archive_files(path,"MANIFEST.json","files")
    records = []
    for name, count in (("ancestries",10),("creatures",100)):
        entries = json.loads(files[name+".json"],parse_float=Decimal)
        require(len(entries) == count, "incomplete source")
        records.extend(map(population_record, entries))
    require(len({x["id"] for x in records}) == 110, "duplicate population ID")
    out = author.author_import(db,records)
    # Approved authoring A1, A3 and A5: the reviewed revision-2 creature rows, derived from the imported v1 rows.
    from .creatures import amendment_records
    author.author_import(db,amendment_records(db))
    return out
