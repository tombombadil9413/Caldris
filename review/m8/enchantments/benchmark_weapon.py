"""Local attack-path timing for the two conditional weapon bindings."""
import json
import platform
import sqlite3
from statistics import median, quantiles
from time import perf_counter_ns

from engine import catalogue_integration as ci, characters, encounter
from test_m8_creatures import Recorder
from test_m8_enchantments import Enchantments, HARM, ROOT, version_one


def run():
    fixture = Enchantments()
    try:
        fixture.setUp()
        ci.import_population(fixture.db, ROOT/"review/Caldris-Final-Catalogue-Additions-v0.1.zip")
        fixture.spawn("undead", "wraith", "Synthetic benchmark target")
        fixture.spawn("wolf", "wolf", "Synthetic benchmark target")
        weapon = fixture.arm()
        attacker = characters.load(fixture.db, "pc")
        line = next(g for g in attacker["gear"] if g["entry"] == weapon)
        scenarios = (
            ("plain_vs_undead", "undead", None),
            ("consecrated_vs_undead", "undead", "consecrated_edge"),
            ("consecrated_vs_wildlife", "wolf", "consecrated_edge"),
            ("huntsman_vs_wildlife", "wolf", "huntsman_s_point"),
            ("plain_vs_wildlife", "wolf", None),
        )
        samples = {name: [] for name, _, _ in scenarios}
        for iteration in range(120):
            for name, target, binding in scenarios:
                line["enchants"] = [version_one("enchant."+binding)] if binding else []
                encounter.save(fixture.db, "pc", attacker)
                harm = dict(HARM, wound="structural" if target == "undead" else "acute", lethal=False)
                action = dict(op="attack", actor="pc", target=target, reason="Synthetic attack timing", public=True,
                              weapon=weapon, skill="Bladed Weapons", attribute="STR", modifier=0,
                              advantage=False, disadvantage=False, harm=harm)
                fixture.db.execute("SAVEPOINT timing")
                try:
                    start = perf_counter_ns()
                    outcome = encounter.physical(fixture.db, action, encounter.Rolls(Recorder(20)))
                    elapsed_ms = (perf_counter_ns()-start)/1_000_000
                    if not outcome["hit"]:
                        raise AssertionError(name)
                finally:
                    fixture.db.execute("ROLLBACK TO timing")
                    fixture.db.execute("RELEASE timing")
                if iteration >= 20:
                    samples[name].append(elapsed_ms)
        return dict(
            python=platform.python_version(), sqlite=sqlite3.sqlite_version,
            measured="physical attack and SQLite statements; excludes commit and ChatGPT",
            results={name: dict(n=len(values), p50_ms=round(median(values), 3),
                                p95_ms=round(quantiles(values, n=100)[94], 3))
                     for name, values in samples.items()},
        )
    finally:
        fixture.doCleanups()


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
