"""Source-parameterized acceptance probes. Only temporary QA state is used."""
from collections import Counter
from decimal import Decimal
from engine import encounter, equipment, kernel, professions, quantities
from catalogue import sources
from fixture import Session, doc, action, HARM
from test_m3 import Faces
from run import check


def production(lab, raw):
    db = lab.checkpoint()
    totals = Counter()
    try:
        for key, row in raw.items():
            if key.startswith("recipe."):
                recipe_id = key
                alchemy = False
                p = row
            elif key.startswith("consumable."):
                p = row["production"]
                recipe_id = p["recipe_id"]
                alchemy = True
            else:
                continue
            try:
                data = professions.recipe(db, dict(id=recipe_id, version=1))
            except ValueError as e:
                check("executable" in str(e), str(e))
                totals["unmapped"] += 1
                continue
            minutes = p["work_minutes"] if alchemy else row["base_work_minutes"]
            expected = Counter()
            for line in p["ingredients" if alchemy else "inputs"]:
                expected[line["material_id"]] += int(line["quantity"] * quantities.SCALE)
            if p.get("package_consumed"):
                expected[p["packaging_item_id"]] += quantities.SCALE
            actual = Counter()
            for line in data["inputs"]:
                actual[line["entry"]["id"]] += quantities.amount(line)
            check(actual == expected, key + " bill")
            check((data["skill"], data["facility"], data["production"]["base_dc"]) ==
                  (p["skill"], p["facility"], p["base_dc"]), key + " terms")
            for batch in (1, 2, 7):
                duration = minutes * batch if not alchemy else (
                    minutes * (5 + 3*(batch-1)) + 4) // 5
                check(professions.duration(data, batch) == duration * 60, key + " duration")
            totals["alchemy" if alchemy else "manufacture"] += 1
        lab.emit("recipe parameters", "exact bills, DC, facility, skill and three batch durations", totals=dict(totals))
    finally:
        db.close()


def throw(lab):
    blade = dict(id="weapon.dagger", version=1)
    s = Session(lab, "thrown", events=False, actors=False, gear=[blade["id"]])
    s.create("hero", doc(stats=doc()["stats"] | {"AGI":2, "INT":0}, perks=[], spells=[],
                         gear=[dict(entry=blade,count=1)]))
    s.create("seller", doc())
    s.turn(dict(op="introduce", id="n", sheet="seller"), dm=True)
    s.turn(action("move_item", lot=blade["id"], location="right", count=1))
    strike = action("attack", weapon=blade, attribute="AGI", skill="Bladed Weapons", target="seller",
                    reason="finesse comparison", modifier=0, advantage=False, disadvantage=False,
                    harm=dict(HARM, lethal=False))
    for thrown in (False, True):
        terms = dict(strike, thrown=True, distance_m=5) if thrown else strike
        s.rng = Faces([15, 3])
        result = s.turn(terms)
        lab.emit("QA-006" if thrown else "melee control", "1d4 roll of 3 plus AGI 2 gives 5 damage",
                 "pass" if result["damage"] == 5 else "failure", outcome=result, args=terms)
    s.close()


def doses(lab):
    from engine import catalogue_integration, catalogue_map, author
    if not hasattr(catalogue_map, "CONSUMABLE_PROGRAMS"):
        lab.emit("consumable pairs","native use programs","blocked",reason="P3 capability absent")
        return
    s = Session(lab,"overlap",actors=False,events=False,gear=["weapon.dagger"])
    catalogue_integration.import_production(s.db, lab.src/"review/Caldris-Final-Catalogue-Additions-v0.1.zip")
    origin = kernel.lookup(s.db,"fixture.origin")
    origin["version"] += 1
    pairs = [("stone_guard","stone_skin","ward:physical",2),("storm_dash","windstride","stride:ordinary",5)]
    ids = [dict(id="consumable."+k,version=1) for strong,weak,_,_ in pairs for k in (strong,weak)]
    origin["data"]["gear"].extend(ids)
    author.author_import(s.db,[origin])
    for i,(strong,weak,channel,power) in enumerate(pairs):
        who = "tester"+str(i)
        s.create(who,doc(origin=dict(id=origin["id"],version=origin["version"]),
                         gear=[dict(entry=r,count=1) for r in ids[2*i:2*i+2]]))
        for j,name in enumerate((strong,weak)):
            lot = "consumable."+name
            s.turn(action("use_item", actor=who, lot=lot, safe=True))
            active = encounter.protection(s.db,who,channel)
            lab.emit("QA-007" if j else "strong dose control","strongest active benefit",
                     "pass" if active==power else "failure",actor=who,lot=lot,channel=channel,
                     observed=active,expected_power=power)
    s.close()


def run(lab):
    raw,_,_=sources(lab)
    production(lab,raw)
    throw(lab)
    doses(lab)
