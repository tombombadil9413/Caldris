"""M3 benchmark: time only engine operations; setup, healing and refill are outside each sample."""
import json
import platform
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from benchmark import sample
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import author,characters as c,kernel as k,spells,perk_review

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tests"))
from test_m3 import fixture_records, draft, MEND, DART, HARM


def fixture(directory,n):
    path=directory/f"m3-{n}.sqlite"
    k.init(path,True)
    db=k.connect(path)
    try:
        tick=time.perf_counter()
        imported=spells.import_dm(db,ROOT/"dm/Caldris-v0.2.zip")
        import_ms=(time.perf_counter()-tick)*1000
        perk_review.import_review(db,ROOT/"review/Caldris-Perks-v0.1.zip")
        author.author_import(db,fixture_records())
        rev=0
        def tx(action):
            nonlocal rev
            out=k.transact(db,dict(id=f"b-{rev}",expected_revision=rev,actions=[action]))
            rev+=1
            return out
        for name in ("pc","npc"):
            tx(dict(op="edit_draft",actor=name,changes={**draft(),"spells":[MEND,DART]}))
            tx(dict(op="confirm_draft",actor=name,draft_revision=rev,confirm=True))
        original=c.load(db,"pc")
        encoded=k.encode(original)
        db.execute("begin")
        db.executemany("insert into actor values(?,?)",((f"inactive-{i}",encoded) for i in range(n)))
        db.executemany("insert into scheduled(id,due,prompt,decision,visible) values(?,?,?,0,0)",((f"later-{i}",10**8+i,"private fixture") for i in range(n)))
        db.commit()
        def prepared(action):
            def prepare(index):
                # Keep the same HP/MP baseline, including for misses and criticals.
                db.execute("update actor set document=? where id in ('pc','npc')",(encoded,))
                return lambda:tx(action)
            return prepare
        attack=dict(op="attack",actor="pc",target="npc",weapon=None,skill="Unarmed",attribute="STR",modifier=0,advantage=False,disadvantage=False,reason="Synthetic attack",harm=HARM,public=True)
        def cast(ref):
            return dict(op="cast",actor="pc",target="npc",spell=ref,distance_m=0,requirements=c.record(db,ref,{"spell"})["program"]["requirements"],vitality=False,public=True)
        metrics={"standard_attack":sample(prepared(attack),150,prepare=True),
                 "learned_mend":sample(prepared(cast(MEND)),150,prepare=True),
                 "spell_attack":sample(prepared({**cast(DART),"harm":HARM}),150,prepare=True)}
        def cold_prepare(i):
            nonlocal rev
            db.execute("update actor set document=? where id in ('pc','npc')",(encoded,))
            q=dict(id=f"cold-{i}",expected_revision=rev,actions=[cast(MEND)])
            rev+=1
            return lambda:json.loads(subprocess.check_output([sys.executable,str(ROOT/"caldris.py"),"--db",str(path),"transact",k.encode(q)]))
        metrics["fresh_cli_mend"]=sample(cold_prepare,24,prepare=True)
        plans={}
        for key,sql,args in [("actor","select document from actor where id=?",("pc",)),
                              ("active_concentration","select id from effect where caster=? and concentration=1",("pc",)),
                              ("typed_protection","select max(power) from effect where target=? and channel=? group by spell",("npc","defense")),
                              ("due","select * from scheduled where resolved=0 and due<=? order by due,decision,id limit 64",(60,))]:
            plans[key]=[r[3] for r in db.execute("explain query plan "+sql,args)]
        assert db.execute("select count(*) from actor where id like 'inactive-%' and document=?",(encoded,)).fetchone()[0]==n
        assert db.execute("select count(*) from scheduled where resolved=0 and id like 'later-%'").fetchone()[0]==n
        return dict(unrelated_actors=n,unrelated_future_events=n,unchanged_actors=n,untouched_future_events=n,
                    imported=imported,import_ms=round(import_ms,3),metrics=metrics,plans=plans,committed_transactions=rev)
    finally: db.close()


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as t:
        print(json.dumps(dict(python=platform.python_version(),sqlite=sqlite3.sqlite_version,platform=platform.platform(),
                              fixtures=[fixture(Path(t),n) for n in (20,10000)]),indent=2))
