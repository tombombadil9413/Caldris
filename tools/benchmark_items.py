"""Compare local M4 transactions on identical workers with small and large background populations."""
import json
import platform
import sqlite3
import sys
from pathlib import Path
from benchmark import sample
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import author,encounter,equipment,kernel as k
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tests"))
from test_m4 import M4,ref


def fixture(n):
    f=M4()
    try:
        f.setUp();db=f.db
        f.begin("alchemy",batch=3)
        original=k.encode(f.worker())
        db.execute("begin")
        db.executemany("insert into actor values(?,?)",((f"background-{i}",original) for i in range(n)))
        db.executemany("insert into scheduled(id,due,prompt,visible,decision) values(?,?,?,0,0)",
                       ((f"later-{i}",10**9+i,"unrelated") for i in range(n)))
        db.commit()
        def prepare(op,**params):
            def setup(i):
                db.execute("update actor set document=? where id='pc'",(original,))
                return lambda:f.tx(op,**params)
            return setup
        metrics={"inventory_move":sample(prepare("move_item",lot="fixture.weapon",location="both",count=1),100,True),
                 "start_batch":sample(prepare("start_project",recipe=ref("alchemy"),batch=2,project="b",quality="standard",station="fixture.equipment"),100,True),
                 "work_batch":sample(prepare("work_project",project="a",seconds=1980),100,True)}
        def scheduled(i):
            db.execute("update actor set document=? where id='pc'",(original,))
            f.tx("queue_project",project="a",seconds=1980)
            return lambda:f.tx("advance",actor=None,public=None,seconds=86400)
        metrics["day_with_one_due_worker"]=sample(scheduled,100,True)
        f.make("seller")
        mat=k.lookup(db,"fixture.material");mat["version"]=2;mat["data"]["sale_unit"]="kg"
        author.author_import(db,[mat])
        seller=f.worker("seller");seller["gear"].append(dict(lot="bulk",entry=dict(id=mat["id"],version=2),count=5))
        seller["carried_g"]=equipment.mass(db,seller);encounter.save(db,"seller",seller)
        seller_doc=k.encode(seller)
        def invoice(i):
            db.execute("update actor set document=? where id='seller'",(seller_doc,))
            db.execute("update actor set document=? where id='pc'",(original,))
            return lambda:f.tx("purchase_materials",seller="seller",lines=[dict(lot="bulk",count=0,micros=500000,new_lot="delivery")],accepted_copper=1)
        metrics["fractional_purchase"]=sample(invoice,100,True)
        assert db.execute("select count(*) from actor where id like 'background-%' and document=?",(original,)).fetchone()[0]==n
        assert db.execute("select count(*) from scheduled where id like 'later-%' and resolved=0").fetchone()[0]==n
        plans={}
        for name,query in {"settle":"select microcopper from settlement_remainder where low_id='pc' and high_id='seller'",
                           "due":"select id from scheduled where resolved=0 and due<=1000 order by due,decision,id limit 64",
                           "condition_loss":"select id from condition_instance where source='pc' and cause='grapple'",
                           "load_worker":"select document from actor where id='pc'"}.items():
            plans[name]=[r[3] for r in db.execute("explain query plan "+query)]
        return dict(unrelated_actors=n,unrelated_future_events=n,verified_untouched=True,metrics=metrics,plans=plans)
    finally: f.doCleanups()


if __name__=="__main__":
    print(json.dumps(dict(python=platform.python_version(),sqlite=sqlite3.sqlite_version,platform=platform.platform(),
                          fixtures=[fixture(n) for n in (20,10000)]),indent=2))
