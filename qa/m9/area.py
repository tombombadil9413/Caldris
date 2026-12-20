"""Compare M8 A1 native area casts at departure, in transit and after arrival."""
from run import check, Blocked, digest
from fixture import Session, action, doc, tick, HARM, semantic
from engine import atlas, scope, host, kernel
from test_m3 import Faces
import random


def run(lab):
    try:
        from engine import catalogue_map as cm
    except ImportError:
        raise Blocked("area handler unavailable")
    if "flame.fireball" not in cm.SPELLS:
        raise Blocked("Fireball mapping unavailable")
    s=Session(lab,events=False,actors=False)
    s.create("hero",doc(level=2,stats=doc()["stats"]|{"INT":3},spells=[],affinities=["Flame"]))
    for name in ("seller","third"):
        s.create(name,doc())
    spell=dict(id="flame.fireball",version=1)
    s.rng=Faces([20])
    s.turn(action("study_spell",spell=spell,method="master",source="test master",seconds=10**7))
    s.rng=random.Random(11)
    a=action("cast",spell=spell,vitality=False,distance_m=0,
             requirements=cm.SPELLS[spell["id"]]["program"]["requirements"],shape="radius",
             exposed=[dict(target=x,basis="Declared at the origin",harm=HARM) for x in ("third","seller")])
    s.turn(dict(op="travel",actor="seller",route="ab",mode="walk",background=True),dm=True)
    s.turn(tick(260))
    pos=atlas.presence(s.db,"seller")
    check(pos["status"]=="moving" and pos["remaining"]==28,"traveller control")
    s.turn(s.cast(target="seller"),refuse="invalid")
    s.turn(dict(a,exposed=a["exposed"][:1]*2),refuse="invalid")
    q=dict(id="traveller",guard=scope.guard(s.db),actions=[a])
    pre=semantic(s.db)
    result=host.turn(s.db,q,s.rng)
    post=semantic(s.db)
    lab.emit("QA-003","whole group refused before dice, travel is not a shared location",
             "pass" if not result["committed"] and pre==post else "failure",args=q,presence=pos,
             sheet=s.person("seller")["place"],before=digest(pre),after=digest(post),receipt=result.get("receipt"),
             error=result.get("error"))
    if result["committed"]:
        check(s.turn(retry=q)==result["receipt"]["outcomes"][0],"duplicate effects")
    s.turn(tick(28))
    check(atlas.presence(s.db,"seller")["place"]=="b","arrival")
    s.turn(a,refuse="invalid")
    s.turn(dict(op="travel",actor="seller",route="ab",mode="walk"),dm=True)
    s.turn(dict(op="rest",actor="hero",safe=True,seconds=28800))
    s.rng=Faces([12,1,1,1,14,1,2,1])
    hit=s.turn(a)
    check([hit["targets"][x]["damage"] for x in ("third","seller")]==[3,4] and hit["payment"]["mp"]==6,
          "local group, separate attacks and damage, one payment")
    s.turn(retry=s.last)
    s.close()
