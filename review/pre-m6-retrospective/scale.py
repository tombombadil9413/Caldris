"""Independent scaling axes. Bulk rows are measurement fixtures, never game saves."""
from turns import (Fixture,MEM,WEEK,atlas,encode,json,kernel,lab,pack,perf_counter,request,rev,
                   sqlite3,stats,stories,world)
from engine import social


def time_read(db,fn):
    first = fn()
    samples = []
    for _ in range(30):
        t = perf_counter()
        result = fn()
        samples.append((perf_counter()-t)*1000)
        assert result==first
    blocks = 0
    def count():
        nonlocal blocks
        blocks += 1
        return 0
    db.set_progress_handler(count,10)
    try:
        fn()
    finally:
        db.set_progress_handler(None,0)
    return dict(stats(samples),approx_vm_steps=blocks*10,result_bytes=len(encode(first).encode()))


def agenda(done=0,pending=10,population=0,history=0):
    with lab(Fixture) as f:
        db = f.db
        world.install(db,pack())
        f.dm("persona",id="witness",profile=dict(name="Test"))
        f.dm("persona",id="hero",profile=dict(name="Test"))
        db.execute("BEGIN")
        db.executemany("INSERT INTO persona VALUES (?,NULL,?,1)",
                       ((f"extra{i}",'{"name":"Test"}') for i in range(population)))
        body = encode(MEM)
        db.executemany("INSERT INTO memory VALUES ('witness',?,0,?)",
                       ((f"memory{i}",body) for i in range(history)))
        db.executemany("INSERT INTO chronicle VALUES(NULL,0,'n','change','{}')",(() for i in range(history)))
        # Synthetic index load only. Distinct synthetic event and reference keys, no imported parent records. No claim of
        # 100,000 distinct authored milestones, which exceeds the schema 7 edition limit.
        total = done + pending
        db.executemany("INSERT INTO scheduled VALUES(?,?,'Development',0,0,?)",
                       ((f"world/{i:07}",0 if i<done else 100+total-i,int(i<done)) for i in range(total)))
        def body(i):
            return encode(dict(op="milestone",id=f"meeting{i:07}",basis="test"))
        db.executemany("INSERT INTO milestone VALUES(?,'n',?)",((f"world/{i:07}",body(i)) for i in range(total)))
        db.commit()
        read = lambda: stories.context(db,"n")
        baseline = time_read(db,read)
        # A disposable query experiment. Lookup and calendar order use the same index.
        db.execute("CREATE TEMP TABLE upcoming(item TEXT,due INTEGER,event TEXT,PRIMARY KEY(item,due,event)) WITHOUT ROWID")
        db.execute("INSERT INTO upcoming SELECT m.item,s.due,m.event FROM milestone m JOIN scheduled s ON s.id=m.event WHERE s.resolved=0")
        def projected():
            return [dict(r) for r in db.execute("SELECT u.due,m.data FROM upcoming u JOIN milestone m ON m.event=u.event "
                                                "WHERE u.item='n' ORDER BY u.due,u.event LIMIT 10")]
        assert projected()==read()["scheduled"]
        def existing():
            return [dict(r) for r in db.execute("SELECT s.due,m.data FROM milestone m JOIN scheduled s ON m.event=s.id "
                                                "WHERE m.item='n' AND s.resolved=0 ORDER BY s.due LIMIT 10")]
        return dict(resolved=done,pending=pending,unrelated_people=population,history_each=history,
                    dm_world=baseline,dm_social=time_read(db,lambda:social.dm_context(db,dict(observer="witness"))),
                    agenda_only=time_read(db,existing),projected_agenda_only=time_read(db,projected))


def hub(n):
    with lab(Fixture) as f:
        db = f.db
        x = pack()
        last = f"r{n-1:05}"
        x["trade"][0]["routes"]=[last]
        x["route"]=[dict(x["route"][0],id=f"r{i:05}") for i in range(n)]
        world.install(db,x)
        f.dm("locate_fixture",actor="pc",place="a")
        for key in ("a","b",last):
            f.dm("discover",viewer="pc",id=key,degree="surveyed",basis="test")
        visible = lambda: atlas.routes(db,"a","pc")
        reference = atlas.routes(db,"a","pc",after=f"r{n-2:05}")
        assert len(reference)==1 and reference[0]["id"]==last
        # Candidate query only, under existing disclosure semantics. No new access grant.
        def indexed():
            query = """SELECT e.route,e.destination FROM discovery d CROSS JOIN edge e
                       JOIN discovery v ON v.viewer=d.viewer AND v.item=e.destination
                       WHERE d.viewer='pc' AND e.origin='a' AND e.route=d.item ORDER BY d.item LIMIT 25"""
            result = []
            for key,dest in db.execute(query):
                route = world.item(db,key)
                result.append({k:route[k] for k in ("id","name","modes","distance_m","terrain")}|dict(destination=dest))
            return result
        assert indexed()==reference
        return dict(exits=n,visible_at_end=1,returned=len(visible()),current=time_read(db,visible),
                    known_first_sparse=time_read(db,indexed),known_first_count=len(indexed()))


def week(due,future):
    with lab(Fixture) as f:
        db = f.db
        db.execute("BEGIN")
        db.executemany("INSERT INTO scheduled VALUES(?,?,'Test',0,0,0)",
                       ((f"future{i}",WEEK+1+i) for i in range(future)))
        db.executemany("INSERT INTO scheduled VALUES(?,?,'Test',0,0,0)",
                       ((f"due{i}",i+1) for i in range(due)))
        db.commit()
        samples=[]
        for _ in range(20):
            copy = sqlite3.connect(":memory:",isolation_level=None)
            copy.row_factory=sqlite3.Row
            db.backup(copy)
            copy.execute("PRAGMA foreign_keys=ON")
            req = request(rev(f),dict(op="advance",seconds=WEEK))
            t = perf_counter()
            result = kernel.transact(copy,req)
            samples.append((perf_counter()-t)*1000)
            assert result["outcomes"][0]["seconds"]==WEEK
            assert copy.execute("SELECT count(*) FROM scheduled WHERE resolved=0").fetchone()[0]==future
            assert copy.execute("SELECT count(*) FROM scheduled WHERE resolved=1").fetchone()[0]==due
            copy.close()
        return dict(due=due,future=future,advance=stats(samples))


if __name__=="__main__":
    print(json.dumps(dict(hubs=[hub(n) for n in (25,10000)],
                          context=[agenda(),agenda(population=10000),agenda(history=100000),
                                   agenda(pending=10000),agenda(done=1000),agenda(done=100000)],
                          week=[week(0,0),week(0,100000),week(10,0),week(1000,0)]),indent=2))
