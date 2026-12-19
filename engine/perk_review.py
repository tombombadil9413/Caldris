"""Import the proposed XIV catalogue as immutable review-only native entries."""
from collections import Counter
from hashlib import sha256
import json
from zipfile import ZipFile
from .resolution import ATTRIBUTES, fields, integer, require, label
from .author import author_import

JSON_NAME="Caldris_6.0_Perk_Catalogue_v0.1.json"
MD_NAME="Caldris_6.0_Perk_Trees_v0.1.md"
# Bind candidate numeric mappings to this particular submitted source.
REVIEW_SHA="d42238b43e4b5f80337f9ad26ad27861df82c645021795f7e51f9b203a0033c4"
PASSIVES={"perk.str.powerful_build":{"carry_kg":20},"perk.vit.hardy":{"hp":6},
          "perk.vit.deep_reserves":{"sp":4},"perk.spi.mana_well":{"mp":6},
          "perk.spi.arcane_vessel":{"capacity":4},"perk.spi.deep_capacity":{"capacity":6}}


def import_review(db,path):
    with ZipFile(path) as bundle:
        require(set(bundle.namelist())=={JSON_NAME,MD_NAME,"manifest.json"} and len(bundle.namelist())==3,"invalid perk package layout")
        manifest=json.loads(bundle.read("manifest.json"))
        require(set(manifest["files"])=={MD_NAME,JSON_NAME},"manifest inventory mismatch")
        for name,digest in manifest["files"].items():
            require(sha256(bundle.read(name)).hexdigest()==digest,"perk review checksum mismatch")
        raw=bundle.read(JSON_NAME)
        require(sha256(raw).hexdigest()==REVIEW_SHA,"new perk revision needs review")
        doc=json.loads(raw)
    rows=doc["records"]
    require(doc["status"]=="authoring_draft_not_executable" and len(rows)==150,"invalid review status or count")
    names={r["id"]:r["name"] for r in rows}
    require(len(names)==len(rows) and len(set(names.values()))==len(rows),"duplicate perk identity")
    native=[]
    counts=Counter()
    for r in rows:
        tree=r["tree"].split("+")
        require(1<=len(tree)<=2 and len(set(tree))==len(tree) and set(tree)<=set(ATTRIBUTES),"invalid tree")
        tier=integer(r["tier"],1,4)
        if len(tree)==2: require(tier in (2,3),"invalid hybrid tier")
        require(r["natural_minima"]==dict.fromkeys(tree,2*tier-1),"invalid tier minima")
        require(r["point_cost"]==1 and r["aptitude"] in ("Kindled","Any"),"invalid cost or aptitude")
        require(r["type"] in ("passive","active","transformative","conditional","reactive"),"invalid perk type")
        require(r["prerequisite_names"]==[names.get(i) for i in r["prerequisites"]],"prerequisite name or identity mismatch")
        require(r["implementation_status"]=="authoring_draft_not_executable","invalid entry status")
        refs=[dict(id=i,version=1) for i in r["prerequisites"]]
        data=dict(tree=r["tree"],natural_minima=r["natural_minima"],prerequisites=refs,point_cost=1,
                  trigger=r["type"],requirements=[],costs=[],effects=[label(r["effect_text"],4000)],conditions=[],
                  activation=r["type"],duration="as authored",scaling="as authored",rounding="as authored",
                  stacking="as authored",test_cases=[],review_source=r,bonuses=PASSIVES.get(r["id"],{}))
        if r["aptitude"]=="Kindled": data["aptitude"]="Kindled"
        native.append(dict(id=r["id"],version=r["version"],name=r["name"],kind="perk",tags=["review-only"],dependencies=refs,data=data))
        counts[len(tree)]+=1
    require(counts=={1:120,2:30},"incorrect core/hybrid count")
    result=author_import(db,native)
    return {**result,"attribute_tree":120,"hybrid":30,"numeric_candidate_mappings":len(PASSIVES),"selectable":0,"status":"player_review"}
