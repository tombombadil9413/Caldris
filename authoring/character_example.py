"""Reproducible authoring/draft inputs, synthetic development fixtures only."""
from pathlib import Path
import json
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from authoring.make_templates import examples,ref
from engine.characters import PROFILE
from engine.resolution import ATTRIBUTES


def content():
    records=examples()
    by_kind={r["kind"]:r["data"] for r in records}
    by_kind["origin"].update(places=[ref("place")],ancestries=[ref("ancestry")],
                             spells=[ref("spell")],gear=[ref("equipment")])
    by_kind["perk"].update(tree="INT",natural_minima={"INT":1},point_cost=1,bonuses={"carry_kg":5})
    by_kind["equipment"].update(mass_g=800,price_c=100)
    return records


def draft():
    return {"profile":{k:(25 if k=="age" else "Synthetic "+k) for k in PROFILE},
            "ancestry":ref("ancestry"),"origin":ref("origin"),"place":ref("place"),
            "relationships":[{"npc":ref("npc"),"connection":"Synthetic acquaintance"}],
            "level":1,"stats":dict.fromkeys(ATTRIBUTES,0)|{"INT":2},
            "aptitude":"Kindled","affinities":["Arcane"],"skill_ranks":{"Medicine":1},
            "spells":[ref("spell")],"perks":[ref("perk")],"gear":[{"entry":ref("equipment"),"count":1}]}


if __name__=="__main__":
    def save(name,obj):
        (ROOT/"authoring"/name).write_text(json.dumps(obj,indent=2)+"\n")
    save("character-content.json",content())
    save("character-draft.json",{"id":"edit-1","expected_revision":0,"actions":[
        {"op":"edit_draft","actor":"fixture.actor","changes":draft()}]})
