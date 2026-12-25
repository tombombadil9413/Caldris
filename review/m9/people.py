"""Fights against people, alone and with allies. Usage: python3.12 -B review/m9/people.py OUT.json

The same engine, heroes and assumptions as review/m8/balance.py: everyone attacks every turn, nobody retreats, talks, drinks
a potion or uses a reaction. The people are engine/people.py's own sheets with their own weapons and spells. Seeds are fixed."""
import json
import random
import sqlite3
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tests"), str(ROOT / "review/m8")]
import balance as b  # noqa: E402
from engine import catalogue_map as cm, characters as c, equipment as eq, people  # noqa: E402

FIGHTS, ROUNDS = 30, 30
LEVELS = (1, 4, 10, 20)
SOLO = ("shield", "archer", "mage")
CROWD = {name: [name] for name in people.ROWS}
CROWD.update({"2 thugs": ["thug"] * 2, "3 thugs": ["thug"] * 3, "2 bandits": ["bandit"] * 2, "4 bandits": ["bandit"] * 4, "2 town guards": ["town_guard"] * 2,
              "captain and 3 bandits": ["bandit_captain"] + ["bandit"] * 3, "2 soldiers": ["soldier"] * 2, "sergeant and 3 soldiers": ["sergeant"] + ["soldier"] * 3})
PARTY = ("shield", "archer", "mage")
AGAINST = ("3 thugs", "4 bandits", "captain and 3 bandits", "sergeant and 3 soldiers", "knight", "battle_mage")


def cast(f, who, target):
    """The best affordable damaging spell on one target, or None."""
    me = c.load(f.db, who)
    best = None
    for spell in me["spells"]:
        entry = c.record(f.db, spell, {"spell"})
        prog = cm.spell_program(spell, entry)
        cost = max(1, entry["mp"] - (set(entry["currents"]) <= set(me["affinities"])))
        if not prog or prog["effect"]["op"] != "damage" or cost > me["resources"]["mp"]: continue
        mean = prog["effect"]["count"] * (prog["effect"]["sides"] + 1)
        if best is None or mean > best[0]: best = (mean, spell, prog)
    if not best: return False
    _, spell, prog = best
    spec = dict(op="cast", actor=who, spell=spell, distance_m=0, requirements=prog["requirements"], vitality=False, public=True)
    if "area" in prog: spec.update(shape=prog["area"]["shapes"][0], exposed=[dict(target=target, basis="Synthetic", harm=b.HARM)])
    else: spec.update(target=target, harm=b.HARM, **({"displacement_feasible": False} if (prog.get("rider") or {}).get("kind") in ("push", "pull") else {}))
    f.do(**spec)
    return True


def act(f, who, target):
    if cast(f, who, target): return
    me = c.load(f.db, who)
    arms = [x for x in people.strikes(f.db, me) if x["location"] in ("right", "both")]
    if arms:
        x = arms[0]
        f.do(op="attack", actor=who, target=target, reason="Synthetic", weapon=x["weapon"], skill=x["skill"], attribute=x["attribute"], modifier=0, advantage=False, disadvantage=False,
             harm=b.HARM, public=True, **(dict(distance_m=10) if x["skill"] == "Archery" else {}))
        spent = next((g for g in c.load(f.db, who)["gear"] if g["entry"] == x["weapon"] and g.get("unloaded")), None)
        if spent: f.do(op="reload", actor=who, weapon_lot=eq.identity(spent), public=True)   # the turn's unused movement
        return
    f.do(op="attack", actor=who, target=target, reason="Synthetic", weapon=None, skill="Unarmed", attribute="STR", modifier=0, advantage=False, disadvantage=False, harm=b.HARM,
         public=True)


def fight(job):
    heroes, level, foes, seeds = job
    wins = alive = rounds = 0
    for seed in seeds:
        f = b.Fight(b.SAVES[(heroes[0], level)], seed)
        try:
            place = c.load(f.db, "pc")["place"]
            side = ["pc"]
            for n, name in enumerate(heroes[1:], 1):
                other = sqlite3.connect(":memory:")
                other.deserialize(b.SAVES[(name, level)])
                doc = other.execute("select document from actor where id='pc'").fetchone()[0]
                other.close()
                f.db.execute("insert into actor values(?,?)", (f"ally{n}", doc))
                side.append(f"ally{n}")
            f.db.commit()
            enemies = []
            for n, key in enumerate(CROWD[foes]):
                f.do(op="spawn_creature", actor=f"x{n}", creature=b.ref("creature." + key), place=place, name="Synthetic")
                enemies.append(f"x{n}")
            f.do(op="start_battle", actors=side + enemies, public=True)
            aim = random.Random(seed)
            for _ in range(ROUNDS * (len(side) + len(enemies))):
                who, now = f.db.execute("select actor,(select round from battle) from combatant where position=(select turn from battle)").fetchone()
                mine, theirs = [x for x in side if f.up(x)], [x for x in enemies if f.up(x)]
                if not mine or not theirs: break
                if f.up(who): act(f, who, theirs[0] if who in side else aim.choice(mine))
                f.do(op="end_turn", actor=who, public=True)
            wins += not any(f.up(x) for x in enemies)
            alive += sum(f.up(x) for x in side)
            rounds += now
        finally: f.db.close()
    return heroes, level, foes, wins, alive, rounds


def main(out):
    base = b.base

    def with_people():
        t = base()
        people.import_people(t.db)
        return t
    b.base = with_people
    b.PLAN = {x: b.PLAN[x] for x in LEVELS}
    b.BUILDS = {x: b.BUILDS[x] for x in SOLO}
    b.prepare()
    jobs = [((hero,), level, foes, range(FIGHTS)) for hero in SOLO for level in LEVELS for foes in CROWD]
    jobs += [(PARTY[:n], level, foes, range(FIGHTS)) for n in (2, 3) for level in LEVELS for foes in AGAINST]
    cells = {}
    with ProcessPoolExecutor(4) as pool:
        for heroes, level, foes, wins, alive, rounds in pool.map(fight, jobs, chunksize=2):
            cells["+".join(heroes) + f"|{level}|{foes}"] = dict(win=round(wins / FIGHTS, 2), standing=round(alive / FIGHTS, 1), rounds=round(rounds / FIGHTS, 1))
    xp = {name: sum(people.ROWS[x]["reward_xp_reference"] for x in foes) for name, foes in CROWD.items()}
    Path(out).write_text(json.dumps(dict(fights=FIGHTS, xp=xp, cells=cells), indent=1, sort_keys=True) + "\n")


if __name__ == "__main__":
    main(sys.argv[1])
