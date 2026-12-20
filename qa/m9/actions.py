"""Matched one-turn probes on clones, with a separate SQL trace after the timed repetitions."""
import random
import sqlite3
from engine import host, scope, kernel, commerce
from fixture import Session, DART, HARM, action, ref, tick, semantic
from performance import measure, collect
from run import check, digest


def run(lab):
    s=Session(lab,"actions")
    s.turn(dict(op="open_offer",id="stock",merchant="seller",entry=ref("material"),side="ask",
                quality="standard",channel="retail",availability=100,conditions=100,
                modifier=100,limit=dict(count=3),reason="finite"),dm=True)
    terms=dict(actor="hero",buyer="hero",seller="seller",
               lines=[dict(lot="fixture.material",new_lot="delivery",count=3,offer="stock")])
    trade=dict(op="trade",public=True,**terms,accepted_copper=commerce.market_quote(s.db,terms)["settled_copper"])
    strike=action("attack",target="seller",weapon=None,attribute="STR",skill="Unarmed",reason="practice",
                  modifier=0,advantage=False,disadvantage=False,harm=HARM)
    for label,a in [("trade",trade),("strike",strike),("dart",s.cast(DART,target="seller",harm=HARM)),
                    ("interrupted",tick(86400))]:
        seed=semantic(s.db)
        q=dict(id=label,guard=scope.guard(s.db),viewer="hero",actions=[a])
        samples=[]
        n=lab.args.size
        for i in range(n+1):
            path=lab.tmp/f"subject-{label}-{i}"
            dest=sqlite3.connect(path)
            s.db.backup(dest)
            dest.close()
            db=kernel.connect(path)
            try:
                rng=random.Random(lab.seed)
                result,m=measure(db,lambda db,q:host.turn(db,q,rng),q,i==n)
                check(result["committed"] and not result["retry"],label)
                outcome=result["receipt"]["outcomes"][0]
                if label=="interrupted":
                    check(result["next"]["required"]=="settle_pending" and kernel.state(db)["seconds"]==60,"barrier")
                # Match the domain even when pending event IDs differ.
                projection=[tuple(row) for row in db.execute("select * from actor order by 1")]
                projection.append(kernel.state(db)["seconds"])
                projection.extend(tuple(row) for row in db.execute("select at,kind from pending order by at,kind"))
                if i==0:
                    expected=digest(projection)
                check(expected==digest(projection),"inconsistent actors or event boundary")
                samples.append(m)
            finally:
                db.close()
                path.unlink()
        check(seed==semantic(s.db),"benchmark source changed")
        collect(lab,label,samples[:-1],samples[-1],args=q,outcome=outcome,projection=expected,seed_used=lab.seed)
    s.close()
