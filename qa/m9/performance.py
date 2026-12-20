"""Instrument actual engine calls. No local number measures chat latency."""
import sqlite3
import random
import time
from engine import host, kernel, scope
from fixture import Session, contract, tick, semantic, test_check
from run import stats, check, digest


def measure(db,fn,q,trace):
    sql=steps=0
    def statement(_):
        nonlocal sql
        sql+=1
    def progress():
        nonlocal steps
        steps+=1
        return 0
    if trace:
        db.set_trace_callback(statement)
        db.set_progress_handler(progress,1)
    try:
        start=time.perf_counter_ns()
        result=fn(db,q)
        us=(time.perf_counter_ns()-start)/1000
    finally:
        if trace:
            db.set_trace_callback(None)
            db.set_progress_handler(None,0)
    return result,dict(us=us,request_bytes=len(kernel.encode(q).encode()),response_bytes=len(kernel.encode(result).encode()),
                       sql=sql if trace else None,vm=steps if trace else None)


def collect(lab,key,samples,control,**details):
    lab.emit(key,"equivalent result and separate trace sample",calls=(len(samples)+1)*details.get("calls_per_sample",1),
             timed={f:stats([m[f] for m in samples]) for f in ("us","request_bytes","response_bytes")},
             traced=dict(sql=control["sql"],vm_steps=control["vm"]),**details)


def warm(lab):
    s=Session(lab,"warm",events=False)
    n=lab.args.size
    initial=semantic(s.db)
    first=host.look(s.db,dict(viewer="hero"))
    guard=first["context"]["guard"]
    lab.emit("prime","one setup read",calls=1,request_bytes=len(kernel.encode(dict(viewer="hero")).encode()),
             response_bytes=len(kernel.encode(first).encode()))
    for cache in (False,True):
        q=dict(viewer="hero")
        if cache:
            q.update(cached=first["context"]["cache"])
        samples=[]
        for i in range(n+1):
            result,m=measure(s.db,host.look,q,i==n)
            check((result["context"].get("unchanged") and result["context"]["guard"]==guard) if cache else result==first,
                  "projection mismatch")
            samples.append(m)
        collect(lab,"unchanged" if cache else "full",samples[:-1],samples[-1],request=q)
    check(initial==semantic(s.db),"look mutated state")
    for stale in (False,True):
        samples=[]
        before=semantic(s.db)
        for i in range(n+1):
            q=dict(id=f"turn-{stale}-{i}",guard=guard if stale else scope.guard(s.db),
                   viewer="hero",actions=[test_check()])
            result,m=measure(s.db,lambda db,r:host.turn(db,r,s.rng),q,i==n)
            check(result.get("rejected")=="stale" if stale else result["committed"] and not result["retry"],"guard")
            samples.append(m)
            lab.emit(q["id"],"stale" if stale else "one skill check","refused" if stale else "commit",
                     args=q,revision=kernel.state(s.db)["revision"],draws=result.get("receipt",{}).get("outcomes"),
                     **m)
        if stale:
            check(before==semantic(s.db),"stale mutated state")
        collect(lab,"stale" if stale else "check",samples[:-1],samples[-1])
    s.snapshot("bench")
    s.close()


def projection(db):
    def rows(table):
        return sorted(tuple(r) for r in db.execute("select * from "+table))
    ledger=[tuple(r) for r in db.execute("""select payer,payee,debit,credit,category,source,
            sum(cast(amount as integer)),sum(periods) from posting
            group by payer,payee,debit,credit,category,source order by source""")]
    return dict(seconds=kernel.state(db)["seconds"],accounts=rows("account"),actors=rows("actor"),
                obligations=rows("obligation"),ledger=ledger,
                pending=rows("pending"),active=[tuple(r) for r in db.execute("select * from scheduled where resolved=0")])


def jump(lab,busy):
    label="busy" if busy else "quiet"
    s=Session(lab,label,events=False)
    s.accounts()
    if busy:
        s.turn(contract(periods=30,interval=86400),dm=True)
    n=lab.args.size
    original=semantic(s.db)
    target=None
    for parts in (1,30):
        samples=[]
        for repeat in range(n+1):
            path=lab.tmp/f"{label}-{parts}-{repeat}"
            dest=sqlite3.connect(path)
            s.db.backup(dest)
            dest.close()
            db=kernel.connect(path)
            rng=random.Random(lab.seed)
            costs=[]
            try:
                guard=scope.guard(db)
                for j in range(parts):
                    q=dict(id=f"advance-{j}",guard=guard,actions=[tick(30*86400//parts)],viewer="hero")
                    result,m=measure(db,lambda db,r:host.turn(db,r,rng),q,repeat==n)
                    check(result["committed"] and not result["retry"],"jump")
                    guard=result["context"]["guard"]
                    costs.append(m)
                final=projection(db)
                check(final["seconds"]==30*86400 and not final["pending"] and not final["active"],"unfinished jump")
                if busy:
                    charge,=final["obligations"]
                    check("paid" in charge and final["ledger"][-1][-2:]==(60,30),"wrong settlement")
                if target is None:
                    target=final
                check(final==target,"partitioned time changed domain outcome")
                samples.append({k:sum(x[k] or 0 for x in costs) for k in costs[0]})
                if repeat==0:
                    lab.emit(label+" partition","same actor, money, commitments and time",
                             seconds_per_step=30*86400//parts,steps=parts,
                             final_revision=guard["revision"],projection=digest(final),ledger=final["ledger"],
                             postings=db.execute("select count(*) from posting").fetchone()[0])
            finally:
                db.close()
                path.unlink()
        collect(lab,label+" "+str(parts),samples[:-1],samples[-1],calls_per_sample=parts,
                total_turn_calls=(n+1)*parts,projection=digest(target))
    check(original==semantic(s.db),"seed mutated by clone")
    s.close()


def run(lab):
    db=lab.checkpoint()
    try:
        check(db.execute("select count(*) from head").fetchone()[0]==1420,"catalogue size")
        q=dict(id="arcane.force_dart",version=1)
        samples=[]
        for i in range(lab.args.size+1):
            r,m=measure(db,lambda db,q:kernel.lookup(db,**q),q,i==lab.args.size)
            check(r["id"]==q["id"] and r["version"]==1,"lookup")
            samples.append(m)
        collect(lab,"pinned lookup",samples[:-1],samples[-1],request=q)
    finally:
        db.close()
    warm(lab)
    jump(lab,False)
    jump(lab,True)
