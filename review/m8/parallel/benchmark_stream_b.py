"""Local synthetic player/DM transaction timings.

Run with PYTHONPATH=.:tests python -B review/m8/parallel/benchmark_stream_b.py.
Fixture imports and resetting the measured actor occur outside each sample.
"""
import json
import platform
import sqlite3

from benchmark import sample
from engine import characters as c, equipment as eq, kernel as k, portable
from test_m8_stream_b import StreamB, ref


def fixture(background, repetitions=60):
    run = StreamB()
    try:
        run.setUp()
        db = run.db
        run.give("pc", "item.leather_boots", "boots")
        run.give("pc", "consumable.leather_wax", "wax")
        run.give("pc", "item.smith_hammer", "hammer")
        run.document("pc", lambda actor: eq.lot(actor, "hammer").update(
            enchants=[ref("enchant.forged_memory")], location="right", quality="fine"))
        document = k.encode(c.load(db, "pc"))
        receipt = portable.export(db, run.root / "identity.zip")
        db.execute("begin")
        db.executemany("insert into actor values(?,?)", ((f"background-{i}", document) for i in range(background)))
        db.executemany("insert into scheduled(id,due,prompt,decision,visible) values(?,?,?,0,0)",
                       ((f"future-{i}", 10**9+i, "Synthetic background") for i in range(background)))
        db.commit()

        def prepare(operation):
            def reset(_iteration):
                db.execute("update actor set document=? where id='pc'", (document,))
                return operation
            return reset

        def glaze():
            return run.tx("use_item", lot="wax", target_lot="boots", safe=True)

        def ordinary_heat():
            return run.wear("pc", "hammer", "ordinary_heat", 3)[1]

        metrics = dict(leather_wax=sample(prepare(glaze), repetitions, True),
                       forged_memory=sample(prepare(ordinary_heat), repetitions, True))
        assert db.execute("select count(*) from actor where id like 'background-%' and document=?", (document,)).fetchone()[0] == background
        assert db.execute("select count(*) from scheduled where id like 'future-%' and resolved=0").fetchone()[0] == background
        return dict(unrelated_actors=background, future_events=background, metrics=metrics, runtime=receipt["runtime"],
                    schema=10, build=receipt["build"])
    finally:
        run.doCleanups()


if __name__ == "__main__":
    print(json.dumps(dict(python=platform.python_version(), sqlite=sqlite3.sqlite_version,
                          fixtures=[fixture(n) for n in (20, 10000)]), indent=2))
