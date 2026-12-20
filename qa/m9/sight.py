"""O1 capability probe. Check expiry across export with one second remaining."""
from fixture import Session, action, doc, tick
from run import Blocked, check
from test_m3 import Faces


def run(lab):
    try:
        from engine import catalogue_map as cm
    except ImportError:
        raise Blocked("no sight hold registry")
    spell=dict(id="umbra.blindfold",version=1)
    if spell["id"] not in cm.SPELLS:
        raise Blocked("Blindfold unavailable")
    s=Session(lab,events=False,actors=False)
    s.create("hero",doc(level=2,stats=doc()["stats"]|{"INT":3},spells=[],affinities=["Umbra"]))
    s.create("seller",doc())
    s.turn(dict(op="introduce",id="n",sheet="seller"),dm=True)
    s.rng=Faces([20])
    s.turn(action("study_spell",spell=spell,method="master",source="test master",seconds=10**7))
    cast=action("cast",spell=spell,target="seller",vitality=False,distance_m=1,
                requirements=cm.SPELLS[spell["id"]]["program"]["requirements"])
    s.rng=Faces([18])
    check(s.turn(cast)["restraint"]["condition"]=="unseeing","sight hold")
    request=s.last
    s.turn(tick(5))
    s.snapshot("sight")
    s.turn(retry=request)
    see=action("character_check",actor="seller",attribute="AGI",skill="Survival",modifier=0,dc=10,
               stakes="Identify distant marker",sight="other")
    check("cannot see" in s.turn(see,refuse="invalid",dm=True),"refusal unrelated to hold")
    s.turn(tick(1))
    s.rng=Faces([12])
    check(s.turn(see,dm=True)["selected"]==12,"unseeing after expiry")
    lab.emit("blindfold","one round lasts six seconds across restore and exact replay")
    s.close()
