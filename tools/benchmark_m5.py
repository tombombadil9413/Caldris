"""M5 synthetic local transactions, scoped reads and independent background records."""
import json
import platform
import sqlite3
import subprocess
import sys
from pathlib import Path

from benchmark import sample
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import accounts, author, commerce, encounter, equipment, kernel, liabilities, social

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
from test_m5 import Fixture


def fixture(n):
    case = Fixture()
    try:
        case.setUp()
        case.books(3000)
        db = case.db
        case.dm("persona", id="seller", sheet="npc", profile={"name":"Synthetic merchant"})
        merchant = case.worker("npc")
        material = kernel.lookup(db, "fixture.material")
        material["version"] = 2
        material["data"].update(price_c=3, sale_unit="kg")
        author.author_import(db, [material])
        entry = dict(id="fixture.material", version=2)
        merchant["gear"].append(dict(entry=entry, count=60, lot="bulk"))
        merchant["carried_g"] = equipment.mass(db, merchant)
        encounter.save(db, "npc", merchant)
        case.offer(entry=entry, limit=dict(count=60), account="bank", modifier=109)
        original = kernel.encode(case.worker())
        db.execute("BEGIN")
        for i in range(n):
            actor = f"unrelated-{i}"
            db.execute("INSERT INTO actor VALUES(?,?)", (actor, original))
            db.execute("INSERT INTO persona VALUES(?,?,?,1)", (actor, actor, '{"name":"other"}'))
            db.execute("INSERT INTO account(id,owner,kind,region,policy) VALUES(?,?,'business','remote','fixture')",
                       (actor, actor))
            db.execute("INSERT INTO account_carry VALUES(?,?,?)", (actor, actor, liabilities.SCALE//4))
            liabilities.update_pair(db, actor, actor, 0, liabilities.SCALE//4, True)
            db.execute("INSERT INTO scheduled VALUES(?,?,?,0,0,0)", ("future-"+actor, 10**9+i, "future"))
            db.execute("INSERT INTO offer SELECT ?,?,?,place,version,item,revision,price_version,quality,side,channel,"
                       "availability,conditions,modifier,remaining,reason,appraisal,fee_account,fee FROM offer WHERE id='offer'",
                       (actor, actor, actor))
        db.commit()
        def query(i):
            return case.trade(0, lot="bulk", delivery="buy"+str(i), micros=500000)
        def purchase(i):
            args = query(i)
            price = commerce.market_quote(db, args)["settled_copper"]
            return lambda: case.tx("trade", **args, accepted_copper=price)
        def period(i):
            start = kernel.state(db)["seconds"]
            case.batch(case.contract(id="wages-"+str(i), category="wages", amount=1, due=start+86400,
                                     interval=86400, periods=30))
            return lambda: case.tx("advance", actor=None, public=None, seconds=30*86400)
        context = dict(observer="seller")
        cached = social.dm_context(db, context)["cache"]
        metrics = {
            "merchant_quote": sample(lambda i:commerce.market_quote(db, query(i)), 100),
            "trade_with_commit": sample(purchase, 100, True),
            "thirty_wage_periods": sample(period, 80, True),
            "books": sample(lambda i:accounts.finances(db, "pc", "workshop"), 100),
            "dialogue": sample(lambda i:social.dm_context(db, context), 120),
            "cached_dialogue": sample(lambda i:social.dm_context(db, dict(context, cached=cached)), 120),
            "fresh_cli_finances": sample(lambda i:json.loads(subprocess.check_output(
                [sys.executable,str(ROOT/"caldris.py"),"--db",str(case.root/"db"),"finances","pc","workshop"])), 12)
        }
        assert db.execute("SELECT count(*) FROM posting WHERE category='wages' AND periods=30").fetchone()[0] == 80
        assert accounts.finances(db, "pc", "workshop")["balance"] == 600
        assert db.execute("SELECT count(*) FROM actor WHERE id LIKE 'unrelated-%' AND document=?", (original,)).fetchone()[0] == n
        assert db.execute("SELECT count(*) FROM account WHERE id LIKE 'unrelated-%' AND balance='0'").fetchone()[0] == n
        assert db.execute("SELECT count(*) FROM account_carry WHERE account LIKE 'unrelated-%' AND residual=?",
                          (liabilities.SCALE//4,)).fetchone()[0] == n
        assert db.execute("SELECT count(*) FROM offer WHERE id LIKE 'unrelated-%' AND remaining='60000000'").fetchone()[0] == n
        assert db.execute("SELECT count(*) FROM scheduled WHERE resolved=0 AND id LIKE 'future-%'").fetchone()[0] == n
        assert db.execute("SELECT count(*) FROM persona WHERE id LIKE 'unrelated-%' AND rev=1").fetchone()[0] == n
        plans = {}
        for name, query_text in {
            "market":"SELECT * FROM offer WHERE id='offer'",
            "account":"SELECT * FROM account WHERE id='bank'",
            "credit":"SELECT payable,receivable,credit FROM exposure WHERE kind='actor' AND party='pc'",
            "residual":"SELECT residual FROM account_carry WHERE account='bank' AND customer='pc'",
            "posting":"SELECT category,amount FROM posting WHERE debit='workshop'",
            "memory":"SELECT event FROM memory WHERE observer='seller' ORDER BY at DESC,event LIMIT 5",
            "due":"SELECT * FROM scheduled WHERE resolved=0 AND due<=1000 ORDER BY due,decision,id LIMIT 1"
        }.items():
            plans[name] = [r[3] for r in db.execute("EXPLAIN QUERY PLAN "+query_text)]
            assert all("SCAN " not in text for text in plans[name])
        return dict(each_unrelated_population=n, verified_untouched=True, metrics=metrics, plans=plans)
    finally:
        case.doCleanups()


if __name__ == "__main__":
    print(json.dumps(dict(python=platform.python_version(), sqlite=sqlite3.sqlite_version,
                          platform=platform.platform(), fixtures=[fixture(n) for n in (20,10000)]), indent=2))
