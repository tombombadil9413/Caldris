"""Cold setup and hot reads on synthetic data. Run from the repository root."""
import json
import platform
import sqlite3
import sys
import time
from pathlib import Path
from benchmark import sample
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import atlas,kernel,scope,social,stories,world

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tests"))
from test_m5 import Fixture
from test_m6 import pack


def read(db,fn):
    sql=[]
    steps=0
    def step():
        nonlocal steps
        steps+=1
        return 0
    before=db.total_changes
    db.set_trace_callback(sql.append)
    db.set_progress_handler(step,1)
    fn()
    db.set_progress_handler(None,0)
    db.set_trace_callback(None)
    result=sample(lambda _:fn(),150)
    assert db.total_changes==before
    return dict(**result,sql_calls=len(sql),vm_steps=steps,mutations=0)


def profile():
    f=Fixture()
    f.setUp()
    try:
        db=f.db
        x=pack()
        x["trade"][0]["routes"]=["r09999"]
        x["route"]=[dict(x["route"][0],id=f"r{i:05}") for i in range(10000)]
        x["place"].extend(dict(x["place"][0],id=f"p{i:05}") for i in range(9998))
        start=time.perf_counter_ns()
        world.install(db,x)
        result=dict(import_ms=(time.perf_counter_ns()-start)/1e6)
        f.dm("locate_fixture",actor="pc",place="a")
        f.dm("introduce",id="n")
        f.dm("attend",id="n",place="a",basis="test")
        f.dm("milestone",id="meeting",basis="test")
        for i in range(9):
            key=f"extra{i}"
            db.execute("INSERT INTO scheduled VALUES(?,?,'fixture',0,0,0)",(key,100+i))
            db.execute("INSERT INTO milestone VALUES(?,'n',?)",(key,kernel.encode(dict(id=key))))
            db.execute("INSERT INTO appointment VALUES('n',?,?)",(100+i,key))
        for key in ("b","r09999"):
            atlas.discover(db,"pc",key,"surveyed")
        query=lambda:atlas.route_page(db,"a","pc")
        for label,prefix,n in (("sparse","",0),("traveled","p",9998),("dense","r",9999)):
            db.execute("BEGIN")
            for i in range(n):
                atlas.discover(db,"pc",f"{prefix}{i:05}","surveyed")
            db.commit()
            found=[r["id"] for r in query()["routes"]]
            assert found==(["r09999"] if label!="dense" else [f"r{i:05}" for i in range(25)])
            result[label]=dict(discoveries=db.execute("SELECT count(*) FROM discovery").fetchone()[0],
                               visible_page=len(found),**read(db,query))
        atlas.audit(db)
        # Direct bulk inserts isolate index behavior from import. These are index loads,
        # not a playable edition or a substitute for the checkpoint tests.
        db.executemany("INSERT INTO chronicle VALUES(NULL,0,'n','milestone','{}')",[()]*10)
        for n in (0,100000):
            db.execute("BEGIN")
            db.executemany("INSERT INTO scheduled VALUES(?,0,'historical',0,0,1)",((f"h{i}",) for i in range(n)))
            db.executemany("INSERT INTO milestone VALUES(?,'n',?)",((f"h{i}",kernel.encode(dict(id=f"h{i}"))) for i in range(n)))
            db.executemany("INSERT INTO chronicle VALUES(NULL,0,'n','milestone','{}')",(() for i in range(n)))
            db.executemany("INSERT INTO persona VALUES(?,NULL,?,1)",((f"other{i}",'{"name":"fixture"}') for i in range(n//10)))
            db.commit()
            assert len(stories.context(db,"n")["scheduled"])==10
            result[f"history_{n}"]=dict(unrelated=n//10,pending=10,
                agenda=read(db,lambda:stories.context(db,"n")),
                npc=read(db,lambda:social.dm_context(db,dict(observer="n"))),
                scene=read(db,lambda:scope.context(db,"pc")))
        for name in ("agenda","npc","scene"):
            assert result["history_100000"][name]["vm_steps"] < result["history_0"][name]["vm_steps"]+300
        assert result["sparse"]["vm_steps"]==result["traveled"]["vm_steps"]
        result["plans"]={}
        for name,sql in dict(
            exits="SELECT e.route,e.destination,c.body FROM exits e CROSS JOIN canon c ON c.id=e.route WHERE e.viewer='pc' AND e.origin='a' AND e.route>'' ORDER BY e.route LIMIT 26",
            people="SELECT person FROM actor_location WHERE place='a' AND person IS NOT NULL LIMIT 9",
            agenda="SELECT s.due,m.data FROM appointment s CROSS JOIN milestone m ON m.event=s.event WHERE s.subject='n' ORDER BY s.due,s.event LIMIT 10",
            cash="SELECT * FROM obligation WHERE status='active' AND due=60 ORDER BY id").items():
            details=[r[3] for r in db.execute("EXPLAIN QUERY PLAN "+sql)]
            assert all("SCAN " not in line and "TEMP B-TREE" not in line for line in details),details
            result["plans"][name]=details
        return result
    finally:
        f.doCleanups()


if __name__=="__main__":
    print(json.dumps(dict(python=platform.python_version(),sqlite=sqlite3.sqlite_version,
                          platform=platform.platform(),results=profile()),indent=2))
