"""Independent M8 work allocation. Reviewed groups apply ONLY to the five exact sources below.
The codes describe required behavior for review. They never dispatch engine effects."""
from collections import Counter
from itertools import combinations
import json
from catalogue import sources, write
from run import check

ARCHIVES={
"20b497bf3175491bfaca12b6e466cc8bee5b1514bbb3dd18b6b0b789e17350de",
"ed44bebcfa576fa13ec48a7aafa794f2887d1f5553903bbae8e7ed879563e419",
"00db6b189e2cbc2fa26ef5f6f69598716ed53624229d9f8b40f565610163fe28",
"d504bbcd47d019febaba19346d43f3d18aec042339d048d7c7c845821e4d4bf7",
"4bcbafc024208f264c088ed9b286430131d8a39dd44624c28ead1c93ab0efcd7"}

# Primary mechanism and additional consumers. Keys are unique source suffixes, not keyword matching.
SPELLS="""
object+move mage_hand telekinesis suspended_masonry floating_platform force_disk
sense detect_magic spatial_sense ley_survey heat_sense cold_trace glimmer_trace light_of_witness stone_sense ore_appraisal seismic_listen echo_locate wind_compass sonic_probe plant_sense herbal_insight scent_trail revelation_of_shadows
sense+object identify
sense+language comprehend_script
sense+opposition arcane_probe
boundary+object+signal alarm phantom_sentinel
object+lock arcane_seal freeze_lock
move blink leap flight
move+anchor anchor_point teleport
move+anchor+boundary gateway
opposition counterspell dispel greater_dispel
object+structure force_cage force_barrier force_bastion
object+structure+matter ice_bastion glacial_bastion stone_wall winter_citadel
object+container spatial_satchel
object+prepay spell_matrix ward_relay
object+thermal kindle quench forgehand cauterizing_spark smoke_vent heat_sink chill thaw dry thermal_exchange
thermal+check warmth
object+visual ember_trail
object+thermal+hit heat_metal
ward+trigger+hit fire_shield
visual+zone thermal_lens fog_veil mistform_screen dust_screen shade shadow_screen eclipse
thermal+boundary firebreak ashen_boundary
thermal+work smelt furnace_heart glassworks magma_channel bound_furnace
thermal+work+check tempered_steel forge_of_embers
thermal+zone thermal_refuge thermal_sanctuary
targets+check flare gravel_grip pollen_screen
recurrence+targets+hit wall_of_flame firestorm thunder_barrier
recurrence+targets+hit+thermal solar_furnace
recurrence+targets+hit+move fire_vortex northern_gale
recurrence+targets+hit+visual sandstorm
recurrence+targets+hit+split crown_of_tempests
object+matter shape_water condense waterway deep_freeze water_dominion shape_earth mason_s_touch metal_bend metal_weave
zone+trigger+move rime_slick cyclone
object+structure ice_hook glacial_harbor stone_brace repair_masonry fortify_structure
breath breathe_water breath_of_air
object+structure+move ice_bridge earthen_ramp tunnel mountain_passage citadel_raising
object+preserve preserve preservation_ward
zone+visual+move whiteout
life+preserve cryostasis
visual+targets twilight_lantern
visual+thermal mirage_ember
visual+matter ghost_mist hidden_masonry
visual+signal false_footsteps grand_masquerade
thermal+clean sterile_hearth
boundary+opposition+biology sanctified_threshold consecrated_bastion
signal+visual signal_of_dawn
heal+rest accelerated_regeneration
thermal+growth controlled_burn wintering
object+container+preserve cold_vault
object+structure+growth living_foundations living_bridge
move+reaction vector_gate
growth+trigger living_instrument
visual+zone+biology veil_of_mercy
visual+knowledge sealed_memory_theater
zone+rest+targets restorative_garden
zone+clean+breath clear_air_ward
zone+rest+check sanctuary_of_renewal
object+structure+move suspended_citadel
visual+signal+check+targets the_unseen_procession
visual+object light guiding_light beacon
injury+check comfort respite
object+clean sanitary_seal cleanse_object mineral_filter
life+clean purify
visual+trigger+biology spirit_lantern
biology+move rebuke
targets+mend shared_mend
zone+targets+check circle_of_sanctuary hallowed_refuge
opposition+curse unbinding sever_malediction
injury+heal restoration regenerate
object+weapon sharpen
targets+hit+condition earth_tremor thunderclap
matter+check crystal_prism
ward+move bulwark
biology+summon stone_sentinel ancient_ent
signal whisper voice_carry
signal+zone silence
weather+move wind_sail air_passage great_wind_road
weather+work vacuum_pocket
boundary+reaction wind_wall
weather+zone storm_shelter weather_turn
visual disguise_self false_image moving_mirage invisibility deep_veil dreamweave unseen_sanctuary hall_of_reflections phantom_legion city_of_phantoms
visual+sense shadow_sight borrowed_eyes
visual+object+knowledge shade_mark false_trail
zone+targets+condition terror_field
visual+zone+signal night_without_stars
biology+opposition calm_animal
growth sprout pollinate orchard_bloom
growth+check natural_splint graft harvest_covenant
biology+signal beast_rapport
rest+heal accelerate_recovery tissue_renewal
growth+move living_ladder briar_maze
biology+check animal_vigor natural_adaptation
growth+targets+condition+object entangling_grove
biology+sense animal_scout
biology+form beast_form great_metamorphosis
growth+structure forest_awakening
minor+visual dimwick shadow_doodle soft_outline paper_silhouette dusk_tint glow greeting_spark sun_dot ember_color frost_pattern mist_puff mineral_glint arcane_glimmer
minor+consent soothe
minor+object clear_speck dust_sweep pebble_polish sand_script clay_pinch paper_flutter dry_fingertips air_ribbon seed_turn feather_lift tiny_orbit force_tap static_align
minor+thermal candlelight warm_sip cool_trinket wax_softener cool_sip ice_bead
minor+matter dew_drop
minor+signal gentle_breeze soft_chime
minor+growth freshen_leaf bud_opening leaf_curl garden_scent
object+hit force_dart force_lance firebolt ice_shard water_jet glacial_spear stone_dart spark
object+move+targets force_push gust
object+hit+structure force_cataclysm fault_strike earthshatter
object+reservoir mana_transfer
object+structure+condition arcane_snare ice_prison stone_snare
object+thermal+hit fireball combustion_pulse inferno skybreaker glacial_silence
targets courage misdirection
injury greater_mend
object+move tempest
"""
# Rows in the reviewed archive order. Each source index resolves to an explicit ID in the CSV.
# '+' denotes required composition, never a fallback. Additional prerequisite closure below.
PERKS="""
derived weapon check check+move shield+check progress weapon weapon+cost check move+trigger
shield+move object+hit weapon+trigger trigger+resource condition+cost trigger+move shield weapon move+trigger condition+trigger
move check trigger+equipment check weapon check weapon+cost reaction weapon+cover move+check
check weapon+cost reaction+weapon weapon trigger+weapon move+check+cost move reaction trigger+move trigger+weapon
derived derived check travel resource+trigger check rest injury+check cost+move check
travel reaction+move life+trigger check rest cost+trigger check reaction+check trigger+move ward
progress check check work+check research+check check progress sense+check check progress+work
modify progress research+progress modify work+check injury+check check research+trigger trigger+check work+trigger
derived check derived check check reservoir+progress resource overcast focus derived
vitality reaction+ward derived+resource overcast focus vitality check overcast resource+rest derived+binding
check check check check check check check progress check targets+cost
check+clock check check check+trigger check targets+resource+trigger social+trigger targets trigger+check visual+clock
weapon trigger+weapon armor+cost move+cost check work+progress weapon+modify trigger+weapon trigger+targets targets
check travel check injury+check reaction+cost reaction+move check social+clock check injury+check
check reaction+check reaction+targets reaction+ward check ritual+progress check progress check ritual+targets
"""
DOSES="""
injury+check injury life clean biology object object heal check check
check sense thermal thermal visual check sense check clean object
visual heal+injury clean+life breath sense check ward ward ward move
sense visual+zone zone+move thermal growth+condition signal sense check check heal+injury
injury visual targets+hit targets+hit check move biology+signal opposition visual breath
thermal+boundary object+structure signal growth object+structure heal+injury targets+check visual ward ward
ward move form+creator move injury+heal zone+visual targets+hit object+thermal object+structure move
growth+structure move+anchor reservoir resource+trigger reservoir prepay prepay prepay weapon+trigger derived
"""
ENCHANTS="""
visual check sense check visual reaction weapon+visual visual condition visual
visual+zone visual visual clean check heal visual trigger+hit+biology reaction+check clean
sense life+trigger heal+injury boundary+biology thermal thermal ward check sense trigger+hit
reaction+ward thermal+work thermal object hit+targets thermal+work thermal check matter check
thermal trigger+hit breath preserve+container visual+zone ward matter+structure life+preserve sense weapon
check check sense weapon armor sense matter check object+structure matter
weather thermal check sense signal trigger+hit reaction+move move sense weather+travel
move weather+zone preserve check check check sense check growth+condition weapon+biology
growth check growth growth+structure object trigger+signal sense check reservoir trigger+hit
reaction+ward container reservoir opposition container anchor+move visual rest thermal+work preserve
"""
CREATURES="""
move+sense sense trigger+weapon condition trigger+hit move move move+sense move+condition trigger+life
move+sense travel sense move+knowledge move move travel move+sense travel trigger+hit
move condition trigger+condition move+condition move+condition trigger+life condition+move move+thermal move+sense condition
visual visual ward+hit ward+condition ward move+hit growth+condition move visual+zone move+heal
ward sense ward ward+move trigger+hit move+sense visual move move+visual injury
ward ward ward+condition trigger+life+move ward+condition move+ward ward+check ward+weapon ward+move+condition ward+hit
ward ward+shield ward+check ward ward sense+ward ward+hit move+ward ward check+condition
visual+hit+ward visual+hit+heal ward+hit+thermal ward+hit+move ward+move move+ward+hit ward+growth+condition hit+move rest+trigger targets
condition move+targets move+condition trigger+life form move growth+condition visual ward move+targets
move+ward+targets move+ward+targets move+ward+targets growth+targets move+ward+heal move+ward move+visual hit+targets move+targets visual+targets+check
"""
ANCESTRIES="check+clock visual+check check check check ward+check check move+check breath+check choice"

def classify(raw,ledger):
    tags={}
    for family,codes in [("perk",PERKS),("consumable",DOSES),("creature",CREATURES),
                         ("ancestry",ANCESTRIES),("enchantment",ENCHANTS)]:
        ids=[k for k in raw if ledger[k]["family"]==family]
        for k,code in zip(ids,codes.split(),strict=True):
            tags[k]=set(code.split("+"))
    spells={}
    for line in SPELLS.strip().splitlines():
        needs,*suffixes=line.split()
        for name in suffixes:
            check(name not in spells,name)
            spells[name]=set(needs.split("+"))
    edges,terms,scope={}, {}, {}
    ammo={a["ammunition_id"] for k,a in raw.items() if k.startswith("weapon.")}
    for k,l in ledger.items():
        family=l["family"]
        links=edges[k]=set()
        title=k.rsplit(".",1)[-1]
        scope[k]="work"
        if l["origin"]=="derived":
            continue
        a=raw[k]
        if family=="spell":
            partial=l.get("blocked") or {}
            if l["status"] in ("ready","tested") and not partial:
                tags[k]=set()
                scope[k]="mapped"
            else:
                tags[k]=spells[title].copy()
                if partial:
                    scope[k]="partial"
                if "ritual" in a["casting_time"]: tags[k].add("ritual")
                if a["resolution"]=="opposed_magic": tags[k].add("opposition")
                if a["resolution"]=="illusion": tags[k].add("visual")
                if l.get("family_handler")=="A1.area-damage": tags[k].add("targets")
            terms[k]=" | ".join([a["resolution"],a["target"],str(a["range_m"])+" m",a["casting_time"],
                      a["duration"],"focus" if a["concentration"] else "free of concentration",a["spi_scaling"],
                      a["requirements"],a["effect"],a["refined"],a["mastered"],a["limitations"]])
        elif family=="perk":
            links.update(a["prerequisites"])
            if title=="wrestling_expert": tags[k].add("cost")
            if title=="steady_hands": tags[k].add("clock")
            if title=="trade_strategist": tags[k].add("progress")
            terms[k]=f"{a['type']} / {a['aptitude']} / {a['natural_minima']} / {a['point_cost']} pt / "+a["effect_text"]
        elif family=="ancestry":
            tags[k].add("choice")
            terms[k]=" | ".join(a["traits"])
        elif family=="creature":
            tags[k].add("biology")
            if l["status"] in ("ready", "tested"):
                scope[k] = "partial" if l.get("blocked") else "mapped"
            if a["harvest_candidates"]: tags[k].add("harvest")
            if not a["living"]: tags[k].add("nonliving")
            if a["attack"]["resolution"]=="magical_attack": tags[k].add("hit")
            terms[k]=str(a["attack"])+" | "+a["special_abilities_text"]
        elif family=="recipe":
            tags[k]={"work-order"}
            if l["status"]=="tested":
                tags[k]={"facility"}
                scope[k]="partial"
            if a["skill"]=="Pottery" and l["status"] not in ("ready", "tested"): tags[k].add("trade")
            terms[k]=f"{a['skill']} {a['attribute']} DC{a['base_dc']} / {a['facility']} / {a['base_work_minutes']} min"
        elif family=="consumable":
            tags[k].add("dose")
            if a["scroll_spell_id"]: links.add(a["scroll_spell_id"])
            if l["status"]=="tested":
                scope[k]="partial"
                tags[k]={"administer"}
                for rule in l.get("blocked",{}).values():
                    tags[k].update({"B-INJURY":{"injury"},"B-WEATHER":{"weather"},
                                    "R-M8-03":{"object"}}.get(rule,set()))
                if title in ("stone_guard","stone_skin","storm_dash","windstride") and any(
                        code == "R-M8-07" for code in (l.get("blocked") or {}).values()):
                    tags[k].add("stacking")
            e=a["effect"]
            terms[k]=" | ".join([a["form"],e["description"],e["limitations"],e["duration_label"],e["quality_scaled_field"]])
        elif family=="enchantment":
            tags[k].add("binding")
            tags[k].update({"charges":{"charge"},"personal_mana":{"payment"},
                            "reservoir":{"reservoir"},"self_sustaining":set()}[a["energy"]["type"]])
            terms[k]=" | ".join([a["vessel_category"],a["mode"],a["energy"]["type"],a["stacking_key"],a["effect"],str(a["limitations"])])
        elif family=="equipment-materials":
            scope[k]="profile"
            kind=ledger[k]["kind"]
            if k.startswith("item."):
                tags[k]={"lot"}
                if a["category"]=="containers" or title in {"quiver","bolt_case","saddlebags"}: tags[k].add("container")
                if k in ammo: tags[k].add("weapon")
                terms[k]=a["category"]+" / "+a["description"]
            elif kind=="material":
                tags[k]={"substitution"}
                terms[k]=a["unit"]+" / "+str([a[f] for f in ("relative_weight_multiplier","relative_durability_multiplier","item_capacity_adjustment")])
            elif kind=="focus":
                fn=a["quality_check_function"]
                tags[k]={"focus-check"}
                if fn in ("magical_detection","ritual_control"): tags[k].add("sense" if fn=="magical_detection" else "ritual")
                terms[k]=fn+" / "+str(a["compatible_currents"])
            elif kind=="weapon":
                tags[k]={"weapon"}
                if "thrown" in a["properties"]: tags[k].add("throw")
                if "reload" in a["properties"]: tags[k].add("reload")
                terms[k]=f"{a['skill']} / {a['hands']} hands / {a['properties']} / range {a['effective_range_m']} / ammo {a['ammunition_id']}"
            else:
                tags[k]={kind}
                terms[k]=str(a.get("coverage_note",a.get("properties","")))+" / minimum STR "+str(a["minimum_strength"])
        else:
            raise ValueError(family)
    for k,a in raw.items():
        if k.startswith("consumable."):
            p=a["production"]
            b=p["recipe_id"]
            tags[b]={"alchemy"}
            if p["requires_qualified_magical_source"]: tags[b].add("payment")
            if p["energy_reservation"]: tags[b].add("reservoir")
            if ledger[b]["status"]=="tested":
                scope[b]="partial"
                tags[b]={"facility"} | ({"R-M8-07"} if "R-M8-07" in (ledger[b].get("blocked") or {}).values() else set())
            if a["scroll_spell_id"]: edges[b].add(a["scroll_spell_id"])
            terms[b]=f"{p['facility']} / {p['work_minutes']} min / package {p['packaging_item_id']} / {p['energy_reservation']}"
        if k.startswith("enchant."):
            b=a["binding_technique_id"]
            tags[b]={"vessel"}
            edges[b].add(k)
            terms[b]=f"{a['vessel_category']} tier {a['tier']} / D10 cost once / {a['item_capacity_cost']} item / {a['personal_arcane_load']['load']} wearer"
    check(set(tags)==set(ledger)==set(terms),"unclassified ID")
    return tags,edges,terms,scope


def run(lab):
    raw,owner,hashes=sources(lab)
    check(set(hashes.values())==ARCHIVES,"source changed, re-review grouping")
    entries=json.loads((lab.src/"review/m8/ledger.json").read_text())
    ledger={x["id"]:x for x in entries if x["head"]}
    prices=json.loads((lab.src/"catalogues/reference-prices-v2.json").read_text())
    check(len(raw)==1240 and len(ledger)==1420 and len(prices)==6 and len(entries)==1426,
          "authored, derived and revision totals")
    check(set(raw)=={k for k,r in ledger.items() if r["origin"]=="authored"}, "authored heads")
    check({(r["id"],r["version"]) for r in entries}=={(k,1) for k in ledger}|{(k,2) for k in prices},
          "all revisions and six price changes")
    tags,edges,terms,scope=classify(raw,ledger)
    def closure(k,seen):
        check(k not in seen,"cycle "+k)
        return tags[k].union(*(closure(dep,seen|{k}) for dep in edges[k]))
    needs={k:closure(k,set()) for k in ledger}
    rows=[]
    for k,l in sorted(ledger.items()):
        a=raw.get(k,{})
        # Lot references consume an inventory profile, not every use of the output item.
        refs={x["material_id"] for x in a.get("inputs",[])}|{x["item_id"] for x in a.get("outputs",[])}
        if l["origin"]=="derived":
            parent=raw["consumable."+k.split(".",1)[1]] if k.startswith("alchemy.") else raw[next(iter(edges[k]))]
            if k.startswith("alchemy."):
                p=parent["production"]
                refs.update(x["material_id"] for x in p["ingredients"])
                if p["package_consumed"]: refs.add(p["packaging_item_id"])
            else:
                refs.update(x["material_id"] for x in parent["binding"]["materials_provisional"])
        if a.get("ammunition_id"): refs.add(a["ammunition_id"])
        if a.get("default_material_id"): refs.add(a["default_material_id"])
        check(refs<=set(ledger),k)
        rows.append(dict(id=k,v=l["version"],family=l["family"],origin=l["origin"],status=l["status"],scope=scope[k],
                         direct=" ".join(sorted(tags[k])),requires=" ".join(sorted(edges[k])),
                         lot_refs=" ".join(sorted(refs)),closure=" ".join(sorted(needs[k])),
                         handler=l.get("family_handler") or "", declared_tests=" | ".join(l.get("tests") or ()),
                         exclusions=" | ".join(f"{facet}: {code}" for facet,code in (l.get("blocked") or {}).items()),
                         terms=terms[k],row_sha256=l["row_sha256"]))
    write(lab,"dependencies.csv",rows)
    results={}
    for family in ["spell","perk","creature","enchantment","ancestry","recipe","consumable","equipment-materials",
                   "alchemical-formula","binding-technique","authored","spell-new","spell-partial"]:
        ids=[k for k,l in ledger.items() if needs[k] and
             (l["family"]==family or (family=="authored" and l["origin"]=="authored")
              or (family=="spell-new" and l["family"]=="spell" and scope[k]=="work")
              or (family=="spell-partial" and l["family"]=="spell" and scope[k]=="partial"))]
        counts=Counter(frozenset(needs[k]) for k in ids)
        # Exact subset score for a fixed budget. Hardware cost and mapping effort are not assumed equal.
        best=[]
        for n in (1,2,3):
            candidates=set().union(*(g for g in counts if len(g)<=n))
            options=[]
            for group in combinations(sorted(candidates),n):
                matched=sum(counts[frozenset(sub)] for i in range(1,n+1) for sub in combinations(group,i))
                if matched: options.append((matched,group))
            if options:
                maximum=max(x for x,g in options)
                best.append(dict(size=n,rows=maximum,sets=[g for x,g in options if x==maximum]))
        results[family]=dict(rows=len(ids),touches=Counter(t for k in ids for t in needs[k]),best=best)
    lab.save("leverage.json",results)
    lab.emit("coverage","every head classified with reference closure",rows=len(rows),authored=len(raw),derived=len(ledger)-len(raw),revisions=len(entries),
             scope=Counter(scope.values()))
