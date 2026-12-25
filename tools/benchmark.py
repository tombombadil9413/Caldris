"""Run using python3 benchmark.py; all records and actions are synthetic."""
import json
import math
import platform
import secrets
import sqlite3
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import kernel as k,portable,resolution
def benchmark_check():
    return {"op":"check","kind":"skill","attribute":"INT","attribute_modifier":2,"proficiency":3,"modifier":0,"dc":15,"stakes":"Classify a synthetic sample","public":True}


ROOT=Path(__file__).resolve().parents[1]

def sample(fn,n,prepare=False):
    samples=[];sizes=[]
    for i in range(n):
        run=fn(i) if prepare else lambda: fn(i)
        start=time.perf_counter_ns();result=run()
        samples.append((time.perf_counter_ns()-start)/1e6)
        sizes.append(len(k.encode(result).encode()))
    samples.sort()
    return {"n":n,"median_ms":round(statistics.median(samples),3),"p95_ms":round(samples[math.ceil(.95*n)-1],3),"max_ms":round(samples[-1],3),"max_result_bytes":max(sizes)}

def bench(directory,n):
    path=directory/f"fixture-{n}.db"
    k.init(path,True)
    db=k.connect(path)
    try:
        db.execute("begin")
        db.executemany("insert into scheduled values(?,?,?,0,0,0)",((f"hidden-{i}",10**8+i,"unrelated") for i in range(n)))
        db.executemany("insert into observation values(?,?,?,?,?,?,?)",((f"o{i}",f"scope-{i%250}","Synthetic background record","fixture","firsthand",1,i) for i in range(n)))
        db.commit()
        query={"scope":"active"}
        rev=0
        def tx(actions):
            nonlocal rev
            key=f"b-{rev}"
            result=k.transact(db,{"id":key,"expected_revision":rev,"actions":actions})
            rev+=1
            return result
        tx([dict(op="observe",id="anchor",scope="active",body="A promise was made.",source="fixture conversation",certainty="firsthand",public=True)])
        history=500 if n>1000 else 10
        for i in range(history):
            tx([{"op":"observe","id":f"past-{i}","scope":f"history-{i%50}","body":"Synthetic encounter outcome","source":f"fixture event {i}","certainty":"firsthand","public":True}])
        packet=k.context(db,query)
        def cli(cmd,arg):
            p=subprocess.run([sys.executable,str(ROOT/"caldris.py"),"--db",str(path),cmd,k.encode(arg)],capture_output=True,check=True,timeout=10)
            return json.loads(p.stdout)
        def clicheck(i):
            nonlocal rev
            result=cli("transact",{"id":f"cli-{i}","expected_revision":rev,"actions":[benchmark_check()]})
            rev+=1
            return result
        before=k.state(db)
        generator=secrets.SystemRandom()
        roll_terms=benchmark_check()
        metrics={"skill_check_compute_only":sample(lambda _:resolution.check(roll_terms,generator),120),
                 "context":sample(lambda _:k.context(db,query),120),
                 "cache_hit":sample(lambda _:k.context(db,{**query,"cached":packet["cache"]}),120),
                 "check_including_sqlite_commit":sample(lambda _:tx([benchmark_check()]),120),
                 "six_days":sample(lambda _:tx([{"op":"advance","seconds":518400}]),60),
                 "json_packet_encode_decode":sample(lambda _:json.loads(k.encode(packet)),120),
                 "cold_cli_context":sample(lambda _:cli("context",query),24),
                 "cold_cli_check":sample(clicheck,24)}
        # Prepare each due-event fixture outside its measured interval.
        def scheduled_advance(i):
            now=k.state(db)["seconds"]
            tx([dict(op="schedule", id=f"due-{i}-{offset}", due=now+offset,notice="Synthetic deadline",decision=False,public=True) for offset in (100,200,300)])
            return lambda: tx([{"op":"advance","seconds":518400}])
        metrics["six_days_three_due_notices"]=sample(scheduled_advance,30,prepare=True)
        saved=directory/f"bench-{n}.zip"
        metrics["export_including_verify"]=sample(lambda _:portable.export(db,saved),1)
        metrics["fresh_restore"]=sample(lambda i:portable.restore(saved,directory/f"fresh-{n}-{i}"),3)
        plans={}
        for name,sql,params in [
            ("scheduler","select * from scheduled where resolved=0 and due<=? order by due,id limit 64",(999,)),
            ("context","select id,body,source,certainty from observation where scope=? and visible=1 order by rev desc,id limit 5 offset 0",("active",))]:
            plans[name]=[r[3] for r in db.execute("explain query plan "+sql,params)]
        require_count=db.execute("select count(*) from scheduled where id like 'hidden-%' and resolved!=0").fetchone()[0]
        assert require_count==0 and before["seconds"]==0
        return {"unrelated_observations":n,"unrelated_future_events":n,"prior_history_batches":history,"metrics":metrics,"query_plans":plans,
                "unchanged_future_events":n,"committed_batches":rev,"roundtrips":{"cached_pure_dialogue":0,"context_only":1,"context_and_transaction":2}}
    finally: db.close()

if __name__=="__main__":
    with tempfile.TemporaryDirectory() as d:
        print(json.dumps({"python":platform.python_version(),"sqlite":sqlite3.sqlite_version,"platform":platform.platform(),"fixture_sizes":[bench(Path(d),n) for n in (32,25000)]},indent=2))
