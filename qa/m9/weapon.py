"""Check whether the declared skill can replace a pinned weapon's proficiency and reach."""
from engine import scope, host, kernel
from fixture import doc, Session, action, semantic, HARM
from run import check, digest
from test_m3 import Faces


def run(lab):
    blade=dict(id="weapon.longsword",version=1)
    s=Session(lab,events=False,actors=False,gear=[blade["id"]])
    s.create("hero",doc(gear=[dict(entry=blade,count=1)],skill_ranks={"Archery":3}))
    s.create("seller",doc())
    s.turn(dict(op="introduce",id="n",sheet="seller"),dm=True)
    s.turn(action("move_item",lot=blade["id"],location="right",count=1))
    profile=kernel.lookup(s.db,**blade)["data"]["profile"]
    check(profile["skill"]=="bladed" and profile["effective_range_m"] is None,"blade profile")
    legal=action("attack",weapon=blade,attribute="STR",skill="Bladed Weapons",target="seller",
                 reason="exercise",modifier=0,advantage=False,disadvantage=False,harm=dict(HARM,lethal=False))
    s.rng=Faces([8])
    check(not s.turn(legal)["hit"],"untrained bladed control")
    fake=dict(legal,attribute="AGI",skill="Archery",distance_m=100,effective_range_m=100)
    q=dict(id="illegal-range",guard=scope.guard(s.db),actions=[fake])
    pre=semantic(s.db)
    result=host.turn(s.db,q,Faces([8,4]))
    post=semantic(s.db)
    lab.emit("QA-004","reject mismatched skill and range before rolling",
             "pass" if not result["committed"] and pre==post else "failure",args=q,
             before=digest(pre),after=digest(post),receipt=result.get("receipt"),error=result.get("error"))
    s.close()
