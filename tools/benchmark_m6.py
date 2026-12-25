"""Own-history and long-timeline measurements on synthetic, disposable saves."""
import json
import platform
import sqlite3
import sys
import time
from pathlib import Path
from benchmark import sample
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import accounts, atlas, kernel, social, stories, world

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tests"))
from test_m5 import Fixture
from test_m6 import pack


def bench(n):
    fixture = Fixture()
    fixture.setUp()
    try:
        db = fixture.db
        fixture.books(3000)
        fixture.dm("persona",id="observer",profile=dict(name="fixture"))
        msg = kernel.encode(dict(participants=["observer"],fact="synthetic observation",certainty="firsthand",
                                 source="fixture",significance="test",consequences="test",confidential=True))
        unrelated = n//10
        db.execute("BEGIN")
        for i in range(n-1):  # opening deposit already posted
            debit,credit = ("workshop","bank") if i%2==0 else ("bank","workshop")
            accounts.transfer(db,debit,credit,1,"service","fixture")
        db.executemany("INSERT INTO memory VALUES('observer',?,0,?)", ((f"obs{i:06d}",msg) for i in range(n)))
        db.executemany("INSERT INTO persona VALUES(?,NULL,?,1)", ((f"other{i}",'{"name":"fixture"}') for i in range(unrelated)))
        db.executemany("INSERT INTO account(id,owner,region,kind,policy) VALUES(?,'pc','r','business','fixture')",
                       ((f"other{i}",) for i in range(unrelated)))
        db.executemany("INSERT INTO scheduled VALUES(?,?,?,0,0,0)", ((f"deferred{i}",10**11+i,"future") for i in range(n)))
        for i in range(unrelated):
            accounts.new_contract(db,fixture.contract(id="term"+str(i),due=10**11+i))
        db.commit()
        accounts.audit_projections(db)
        x = pack()
        for i in range(unrelated//2):
            x["place"].append(dict(x["place"][0],id=f"p{i}",point=[i%60,i%40]))
            route = dict(x["route"][0],id=f"r{i}",origin=f"p{i}")
            route.pop("geometry")
            x["route"].append(route)
        for i in range(unrelated//10):
            x["npc"].append(dict(x["npc"][0],id=f"npc{i}"))
            x["quest"].append(dict(x["quest"][0],id=f"q{i}"))
        start = time.perf_counter()
        report = world.install(db,x)
        import_ms = round((time.perf_counter()-start)*1000,3)
        fixture.dm("locate_fixture",actor="pc",place="a")
        fixture.dm("deadline",id="q")
        fixture.dm("milestone",id="meeting",basis="fixture")
        def advance(i):
            now = kernel.state(db)["seconds"]
            fixture.batch(fixture.contract(id=f"wage{i}",amount=1,periods=12,due=now+10,interval=2592000))
            return lambda: fixture.tx("advance",actor=None,public=None,seconds=31536000)
        metrics = {
            "books":sample(lambda _:accounts.finances(db,"pc","workshop"),200),
            "statement":sample(lambda _:accounts.finances(db,"pc","workshop",before=0,limit=20),200),
            "npc":sample(lambda _:social.dm_context(db,dict(observer="observer")),200),
            "routes":sample(lambda _:atlas.routes(db,"a"),200),
            "travel_quote":sample(lambda _:atlas.plan(db,"pc","ab","walk"),200),
            "quest":sample(lambda _:stories.context(db,"q"),200),
            "one_year_twelve_wages":sample(advance,30,prepare=True),
        }
        assert stories.arc(db,"q")["ending"] == "late"
        assert db.execute("SELECT count(*) FROM scheduled WHERE id GLOB 'deferred*' AND resolved=0").fetchone()[0]==n
        assert db.execute("SELECT count(*) FROM arc WHERE status='dormant'").fetchone()[0] == unrelated//10
        plans = {}
        for name,query in {
            "books":"SELECT side,category,amount FROM cashflow WHERE book='workshop'",
            "statement":"SELECT seq,at,amount,category,periods FROM posting WHERE debit='workshop' AND seq<1000 ORDER BY seq DESC LIMIT 21",
            "dues":"SELECT * FROM obligation WHERE debit='workshop' AND status IN ('active','default') AND (due,id)>(0,'') ORDER BY due,id LIMIT 21",
            "npc":"SELECT event,at,substr(json_extract(body,'$.fact'),1,160) FROM memory WHERE observer='observer' ORDER BY rowid DESC LIMIT 5",
            "routes":"SELECT * FROM edge WHERE origin='a' AND route>'' ORDER BY route LIMIT 25",
            "queue":"SELECT * FROM scheduled WHERE resolved=0 AND due<=1000000000 ORDER BY due,decision,id LIMIT 1",
            "quest":"SELECT * FROM arc WHERE id='q'",
        }.items():
            plans[name] = [r[3] for r in db.execute("EXPLAIN QUERY PLAN "+query)]
            assert not any("SCAN " in row or "TEMP B-TREE" in row for row in plans[name]),plans[name]
        return dict(own_postings=n,own_memories=n,obligations=unrelated,other_personas_and_accounts_each=unrelated,
                    deferred_untouched=n,years=30,world=report["counts"],import_ms=import_ms,plans=plans,metrics=metrics)
    finally:
        fixture.doCleanups()


if __name__ == "__main__":
    print(json.dumps(dict(python=platform.python_version(),sqlite=sqlite3.sqlite_version,platform=platform.platform(),
                          fixtures=[bench(n) for n in (10000,100000)]),indent=2))
