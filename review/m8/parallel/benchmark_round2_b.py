"""Round 2 local synthetic benchmark. Run with PYTHONPATH=.:tests python3.12 -B."""
import json
import platform
import sqlite3

from benchmark import sample
from engine import characters as c, equipment as eq, kernel as k, portable
from test_m8_round2_b import Round2


def measured(unrelated):
    run = Round2()
    try:
        run.setUp()
        db = run.db
        fingerprint = portable.export(db, run.root / "identity.zip")["runtime"]
        run.workshop()
        station = run.grant("pc", "benchmark")
        project = run.stock_edge("pc")
        run.reservoir()
        pristine = k.encode(c.load(db, "pc"))
        db.execute("BEGIN")
        db.executemany("INSERT INTO actor VALUES (?,?)", ((f"background-{i}", pristine) for i in range(unrelated)))
        db.executemany("INSERT INTO scheduled(id,due,prompt,decision,visible) VALUES(?,?,?,0,0)",
                       ((f"background-event-{i}", 10**8+i, "Unrelated synthetic event") for i in range(unrelated)))
        db.commit()

        def prepare_start(_iteration):
            db.execute("UPDATE actor SET document=? WHERE id='pc'", (pristine,))
            return lambda: run.tx("start_project", station=station, **project)

        def prepare_quote(_iteration):
            actor = json.loads(pristine)
            line = eq.lot(actor, "store")
            line["bound_mp"] = {"capacity": 10, "stored": 5, "stranded": 0}
            return lambda: eq.quote_reservoir_draws(
                db, actor, [{"focus": "store", "compartment": "bound", "limit": 3}], 5)[1]

        starts = sample(prepare_start, 60, True)
        quotes = sample(prepare_quote, 60, True)
        assert db.execute("SELECT count(*) FROM actor WHERE id LIKE 'background-%' AND document=?",
                          (pristine,)).fetchone()[0] == unrelated
        assert db.execute("SELECT count(*) FROM scheduled WHERE id LIKE 'background-event-%' AND resolved=0").fetchone()[0] == unrelated
        return dict(unrelated_actors=unrelated, future_events=unrelated, runtime=fingerprint,
                    fixed_binding_start=starts, stored_mana_quote=quotes)
    finally:
        run.doCleanups()


if __name__ == "__main__":
    print(json.dumps(dict(python=platform.python_version(), sqlite=sqlite3.sqlite_version,
                          configurations=[measured(n) for n in (20, 10000)]), indent=2))
