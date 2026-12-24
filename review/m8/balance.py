"""M8 balance matrix. Usage: python3.12 -B review/m8/balance.py OUT.json

Duels run through the real engine (create, start_battle, attack, cast, end_turn) on disposable synthetic saves with the
catalogue's own weapons, armor, spells, perks and creatures. Spell and economy tables are exact arithmetic on the pinned
rows. Seeds are fixed, so a rerun on the same runtime gives the same numbers.

Assumptions: a lone character against the stated opponents; nobody uses reactions, potions, enchantments, terrain, special
abilities or active perks; everyone attacks every turn and fights to 0 HP. Real play is kinder to a careful player and
harsher against creatures with strong abilities. Skill ranks and gear quality by level are assumptions, listed in PLAN."""
import copy
import json
import random
import sqlite3
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
from engine import catalogue_integration as ci, catalogue_map as cm, characters as c, commerce, encounter as e, equipment as eq, kernel as k  # noqa: E402
from engine.resolution import outcome  # noqa: E402

FIGHTS, ROUNDS = 40, 40
HARM = dict(dr=0, penetration=0, susceptibility="ordinary", wound="acute", lethal=True, injury_dc=15, binary="threshold")
PLAN = {1: dict(rank=2, quality="standard"), 4: dict(rank=3, quality="standard"), 10: dict(rank=4, quality="fine"),
        20: dict(rank=5, quality="superior"), 30: dict(rank=6, quality="masterwork")}
SXP = (0, 25, 75, 175, 375, 775, 1575)
# attribute order: first to 3 at creation, then to 7 in turn with the levels
CRAFTERS = {"novice +5": 5, "expert +11": 11, "master +13": 13}   # attribute 3/7/7 + rank 2/4/6, in a basic workshop with no perk
BUILDS = {
    "shield": dict(order=("STR", "VIT", "AGI"), aptitude="Unkindled", weapon="weapon.longsword", skill="Bladed Weapons", hand="right", shield="shield.heater", armor=True, trees=("str", "vit")),
    "greatsword": dict(order=("STR", "VIT", "AGI"), aptitude="Unkindled", weapon="weapon.greatsword", skill="Bladed Weapons", hand="both", armor=True, trees=("str", "vit")),
    "archer": dict(order=("AGI", "VIT", "STR"), aptitude="Unkindled", weapon="weapon.longbow", skill="Archery", hand="both", attribute="AGI", trees=("agi", "vit")),
    "mage": dict(order=("INT", "SPI", "VIT"), aptitude="Kindled", weapon="weapon.dagger", skill="Bladed Weapons", hand="right", trees=("int", "spi"), currents=("Flame", "Frost")),
    "spellblade": dict(order=("STR", "INT", "VIT", "SPI"), aptitude="Kindled", weapon="weapon.longsword", skill="Bladed Weapons", hand="right", shield="shield.buckler", armor=True, trees=("str", "int"), currents=("Arcane", "Flame")),
}
RANGED = "archer from 60 m"   # the same archer, whose foes spend their first turns closing 60 m at twice their movement
FOES = {"wolf": ["wolf"], "3 wolves": ["wolf"] * 3, "bear": ["bear"], "giant boar": ["giant_boar"], "stone elemental": ["stone_elemental"],
        "iron golem": ["iron_golem"], "elder treant": ["elder_treant"], "ash dragon": ["ash_dragon"]}
ARMOR = ("armor.full_plate", "armor.chainmail", "armor.leather")


def ref(key, version=1):
    return {"id": key, "version": version}


def spread(level, order):
    stats = dict(STR=0, AGI=0, VIT=0, INT=0, SPI=0, CHA=0)
    stats[order[0]], stats[order[1]], stats["CHA"] = 3, 1, -1
    if level == 1: stats[next(n for n in ("SPI", "INT", "AGI") if n not in order[:2])] -= 1
    left = level + 1 - sum(stats.values())
    for name in (*order, *(n for n in stats if n not in order)):
        add = min(left, 7 - stats[name])
        stats[name] += add
        left -= add
    return stats


def base():
    """One synthetic save with every catalogue, kept in memory and copied for each fight."""
    import test_m8_enchanting as fixture

    class Save(fixture.Base):
        def runTest(self): pass
    t = Save()
    t.setUp()
    ci.import_population(t.db, ROOT / "review/Caldris-Final-Catalogue-Additions-v0.1.zip")
    t.person("foe")
    return t


def attacks(db, stats, currents):
    """The mage's options: every catalogue spell that damages one creature, is not a zone and passes the INT gate."""
    out = []
    for (key,) in db.execute("select id from content where kind='spell' and id not like 'fixture%'"):
        entry = c.record(db, ref(key), {"spell"})
        prog = cm.spell_program(ref(key), entry)
        if prog and prog["effect"]["op"] == "damage" and "zone" not in prog and entry["int_gate"] <= stats["INT"] and set(entry["currents"]) <= set(currents):
            out.append((prog["effect"]["count"] * (prog["effect"]["sides"] + 1) / 2, key))
    return [key for _, key in sorted(out, reverse=True)]


def dress(t, name, level):
    b, plan = BUILDS[name], PLAN[level]
    db, stats = t.db, spread(level, b["order"])
    gear = [dict(entry=ref(b["weapon"]), count=1, lot="arm", location=b["hand"], quality=plan["quality"])]
    if "shield" in b: gear.append(dict(entry=ref(b["shield"]), count=1, lot="shield", location="left", quality=plan["quality"]))
    if b.get("armor"):
        for key in ARMOR if level >= 10 else ARMOR[1:]:
            if c.record(db, ref(key), {"armor"}).get("min_str", 0) <= stats["STR"]: break
    else: key = ARMOR[-1]
    gear.append(dict(entry=ref(key), count=1, lot="armor", location="torso", quality=plan["quality"]))
    if name == "archer": gear.append(dict(entry=ref("item.arrow"), count=200, location="carried"))
    skills = {b["skill"]: plan["rank"], "Armor Handling": plan["rank"], **{x: plan["rank"] for x in b.get("currents", ())}}
    perks = []
    extra = dict(resources=dict(hp=1, mp=0, sp=0), xp=250 * level * (level - 1), skills={n: dict(allocated=0, earned_units=SXP[r] * 3600) for n, r in skills.items()},
                 affinities=list(b.get("currents", ())), spells=[ref(x) for x in attacks(db, stats, b.get("currents", ()))])
    unit = c.skill_rank(extra["skills"][b["skill"]])
    assert unit == plan["rank"], (unit, plan)
    t.person("pc", stats=stats, gear=gear, aptitude=b["aptitude"], **copy.deepcopy(extra))
    # perks: cheapest first, own trees first, through the ordinary budget and prerequisites
    rows = [(x, c.record(db, ref(x), {"perk"})) for (x,) in db.execute("select id from content where kind='perk' and id like 'perk.%'")]
    rows.sort(key=lambda r: (next((i for i, tree in enumerate(b["trees"]) if r[0].startswith("perk." + tree + ".")), 9), r[1]["point_cost"], r[0]))
    changed = True
    while changed:
        changed = False
        for key, row in rows:
            if key in perks: continue
            try: cost = c.perk_cost(db, [ref(x) for x in (*perks, key)], stats, b["aptitude"])
            except ValueError: continue
            if cost <= level + 2: perks.append(key); changed = True
    t.person("pc", stats=stats, gear=gear, aptitude=b["aptitude"], perks=perks, **copy.deepcopy(extra))
    actor = c.load(db, "pc")
    actor["resources"].update({n: v for n, v in c.derived(db, actor)["maxima"].items() if v is not None})
    e.save(db, "pc", actor)
    return stats, perks


class Fight:
    def __init__(self, source, seed):
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = sqlite3.Row
        self.db.deserialize(source)
        self.db.execute("pragma foreign_keys=on")
        self.rng = random.Random(seed)

    def do(self, **action):
        rev = k.state(self.db)["revision"]
        return k.transact(self.db, dict(id=f"b-{rev}", expected_revision=rev, actions=[action]), self.rng, dm=True)["outcomes"][0]

    def up(self, who):
        return c.load(self.db, who)["resources"]["hp"] > 0


def duel(job):
    name, level, foes, seeds = job
    label, name = name, "archer" if name == RANGED else name
    t = SAVES[(name, level)]
    b = BUILDS[name]
    wins = rounds = hp = mp = 0
    for seed in seeds:
        f = Fight(t, seed)
        try:
            place = c.load(f.db, "pc")["place"]
            enemies = []
            for n, key in enumerate(FOES[foes]):
                version = f.db.execute("select version from head where id=?", ("creature." + key,)).fetchone()[0]
                f.do(op="spawn_creature", actor=f"x{n}", creature=ref("creature." + key, version), place=place, name="Synthetic")
                row = c.record(f.db, ref("creature." + key, version), {"creature"})["m6_source"]
                enemies.append((f"x{n}", json.loads(row) if isinstance(row, str) else row))
            f.do(op="start_battle", actors=["pc"] + [x for x, _ in enemies], public=True)
            closing = {x: -(-60 // (2 * d["movement_m"])) if label == RANGED else 0 for x, d in enemies}
            data = {x: d["attack"] for x, d in enemies}
            alive = {x: d["living"] for x, d in enemies}
            for _ in range(ROUNDS * (1 + len(enemies))):
                who = f.db.execute("select actor from combatant where position=(select turn from battle)").fetchone()[0]
                target = next((x for x, _ in enemies if f.up(x)), None)
                if target is None or not f.up("pc"): break
                if who == "pc": strike(f, b, target, HARM if alive[target] else dict(HARM, wound="structural"))
                elif closing[who]: closing[who] -= 1
                elif f.up(who):
                    a = data[who]
                    f.do(op="attack", actor=who, target="pc", reason="Synthetic", weapon=None, skill=a["skill"], attribute=a["attribute"], modifier=0,
                         advantage=False, disadvantage=False, harm=HARM, interceptable=True, public=True)
                if who == "pc": rounds += 1
                f.do(op="end_turn", actor=who, public=True)
            pc = c.load(f.db, "pc")
            wins += pc["resources"]["hp"] > 0 and not any(f.up(x) for x, _ in enemies)
            hp += max(0, pc["resources"]["hp"])
            mp += pc["resources"]["mp"] or 0
        finally: f.db.close()
    return label, level, foes, wins, rounds, hp, mp


def strike(f, b, target, harm):
    me = c.load(f.db, "pc")
    for spell in me["spells"]:
        entry = c.record(f.db, spell, {"spell"})
        prog = cm.spell_program(spell, entry)
        cost = max(1, entry["mp"] - (set(entry["currents"]) <= set(me["affinities"])))
        if cost > me["resources"]["mp"]: continue
        spec = dict(op="cast", actor="pc", spell=spell, distance_m=0, requirements=prog["requirements"], vitality=False, public=True)
        if "area" in prog: spec.update(shape=prog["area"]["shapes"][0], exposed=[dict(target=target, basis="Synthetic", harm=harm)])
        else: spec.update(target=target, harm=harm, **({"displacement_feasible": False} if (prog.get("rider") or {}).get("kind") in ("push", "pull") else {}))
        return f.do(**spec)
    ranged = b["skill"] == "Archery"
    f.do(op="attack", actor="pc", target=target, reason="Synthetic", weapon=ref(b["weapon"]), skill=b["skill"], attribute=b.get("attribute", "STR"), modifier=0,
         advantage=False, disadvantage=False, harm=harm, public=True, **(dict(distance_m=10) if ranged else {}))


SAVES = {}


def clone(db):
    db.commit()   # a backup waits forever on an open write
    mem = sqlite3.connect(":memory:")
    mem.row_factory = sqlite3.Row
    db.backup(mem)
    return mem


def prepare():
    first = base()
    for name in BUILDS:
        for level in PLAN:
            t = copy.copy(first)
            t.db = clone(first.db)
            stats, perks = dress(t, name, level)
            t.db.commit()
            SAVES[(name, level)] = t.db.serialize()
            SHEETS[f"{name} {level}"] = dict(stats=stats, perks=perks, sheet={n: v for n, v in c.derived(t.db, c.load(t.db, "pc")).items() if n in ("maxima", "physical_defense", "magical_resistance")})


SHEETS = {}


def spell_table(db):
    """Exact mean damage of each damaging spell on one creature at Learned, with SPI 3, and its mana with affinity."""
    out = []
    for (key,) in db.execute("select id from content where kind='spell' and id not like 'fixture%' order by id"):
        entry = c.record(db, ref(key), {"spell"})
        prog = cm.spell_program(ref(key), entry)
        x = prog["effect"] if prog else {}
        if x.get("op") not in ("damage", "heal", "mend"): continue
        mean = x["count"] * (x["sides"] + 1) / 2 + x["flat"] + (3 if x["spi"] else 0)
        mp = max(1, entry["mp"] - 1)
        out.append(dict(id=key, op="damage" if x["op"] == "damage" else "healing", tier=entry["tier"], currents=entry["currents"], mp=mp, mean=mean, per_mp=round(mean / mp, 2),
                        many="area" in prog or "group" in prog, lasting="zone" in prog))
    return out


def craft_table():
    """Exact value added by each authored recipe: catalogue prices of what goes in and what comes out, per 8 h of work."""
    from zipfile import ZipFile
    with ZipFile(ROOT / "review/Caldris-Final-Catalogue-Additions-v0.1.zip") as z:
        rows = json.loads(z.read("recipes.json"))
    return [dict(id=r["id"], dc=r["base_dc"], hours=round(r["base_work_minutes"] / 60, 2), cost=r["input_cost_copper"], value=r["base_output_value_copper"],
                 day=round((r["base_output_value_copper"] - r["input_cost_copper"]) * 480 / r["base_work_minutes"]),
                 income={who: income(r, bonus) for who, bonus in CRAFTERS.items()}) for r in rows]


def degrees(bonus, dc):
    """Exact chance of each degree of an ordinary check, by the engine's own outcome()."""
    out = {}
    for face in range(1, 21):
        d = outcome(face, face + bonus, dc, "skill")["degree"]
        out[d] = out.get(d, 0) + 1 / 20
    return out


def income(row, bonus):
    """Best expected copper per 8 h over target qualities, bought at 100% and sold to a merchant at 75%, as the engine resolves
    production: near success and failure add 10% and 25% work and a new check, a severe failure loses the inputs, and an exceptional
    result improves quality one step."""
    best = None
    for q, quality in enumerate(eq.QUALITIES):
        p = degrees(bonus, row["base_dc"] + (-4, -2, 0, 3, 6, 9)[q])
        near, fail = p.get("near success", 0), p.get("failure", 0)
        ends = 1 - near - fail
        if ends <= 1e-9: continue
        plain, fine = p.get("success", 0), p.get("exceptional success", 0) + p.get("extraordinary success", 0)
        sale = row["base_output_value_copper"] * 0.75 / 100
        gain = (plain * commerce.QUALITY[quality] + fine * commerce.QUALITY[eq.QUALITIES[min(q + 1, 5)]]) * sale / ends - row["input_cost_copper"]
        minutes = row["base_work_minutes"] * {"superior": 2, "masterwork": 4}.get(quality, 1) * (1 + (0.10 * near + 0.25 * fail) / ends)
        if best is None or gain * 480 / minutes > best[0]: best = (gain * 480 / minutes, quality)
    return [round(best[0]), best[1]]


def check_table():
    """Exact chance to meet each DC. Social and crafting builds are judged by this: attribute + rank at each level."""
    bonus = {1: 5, 4: 8, 10: 11, 20: 12, 30: 13}   # attribute 3/5/7/7/7 + rank 2/3/4/5/6
    good = ("success", "exceptional success", "extraordinary success")
    return {level: {dc: round(sum(v for d, v in degrees(b, dc).items() if d in good), 2) for dc in (10, 15, 20, 25, 30, 35)} for level, b in bonus.items()}


def main(out):
    prepare()
    jobs = [(name, level, foes, range(n, n + FIGHTS // 2)) for name in (*BUILDS, RANGED) for level in PLAN for foes in FOES for n in (0, FIGHTS // 2)]
    cells = {}
    with ProcessPoolExecutor(4) as pool:
        for name, level, foes, *got in pool.map(duel, jobs, chunksize=4):
            cell = cells.setdefault(f"{name}|{level}|{foes}", [0] * 4)
            for i, v in enumerate(got): cell[i] += v
    duels = {key: dict(win=round(v[0] / FIGHTS, 3), rounds=round(v[1] / FIGHTS, 1), hp=round(v[2] / FIGHTS, 1), mp=round(v[3] / FIGHTS, 1)) for key, v in cells.items()}
    t = base()
    Path(out).write_text(json.dumps(dict(fights=FIGHTS, plan=PLAN, sheets=SHEETS, duels=duels, spells=spell_table(t.db), crafts=craft_table(), checks=check_table()), indent=1, sort_keys=True) + "\n")


if __name__ == "__main__":
    main(sys.argv[1])
