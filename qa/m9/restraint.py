"""R1. Compare movement, opposed escape, linked effect lifetime and a journey request."""
from engine import atlas, host, scope, encounter
from fixture import Session, doc, action, tick, semantic
from run import Blocked, check, digest
from test_m3 import Faces


def run(lab):
    try:
        from engine import catalogue_map as cm
    except ImportError:
        raise Blocked("no spell restraint registry")
    spell=dict(id="arcane.arcane_snare",version=1)
    if spell["id"] not in cm.SPELLS:
        raise Blocked("Arcane Snare unavailable")
    s=Session(lab,events=False,actors=False)
    s.create("hero",doc(level=2,stats=doc()["stats"]|{"INT":3},spells=[],skill_ranks={}))
    s.create("seller",doc())
    s.turn(dict(op="introduce",id="n",sheet="seller"),dm=True)
    s.rng=Faces([20])
    s.turn(action("study_spell",spell=spell,method="master",source="test master",seconds=10**7))
    cast=action("cast",spell=spell,target="seller",vitality=False,distance_m=1,
                requirements=cm.SPELLS[spell["id"]]["program"]["requirements"])
    escape=action("release_condition",actor="seller",target="seller",source="hero",condition="restrained",
                  route="escape",reason="struggle",ability=dict(attribute="STR",skill="Athletics"))
    def held():
        cond=s.db.execute("select id from condition_instance where target='seller' and kind='restrained'").fetchone()
        check(encounter.maintained(s.db,"hero")==([cond[0]] if cond else []),"effect link")
        return bool(cond)
    s.rng=Faces([17])
    check(s.turn(cast)["restraint"]["hp"]==12 and held(),"hold")
    s.snapshot("restrained")
    s.rng=Faces([10,5])
    tie=s.turn(escape)
    check(tie["hold"]==tie["escape"]==10 and held(),"tie goes to existing state")
    s.turn(retry=s.last)
    s.rng=Faces([11,5])
    check(s.turn(escape)["released"] and not held(),"one-point win")
    s.turn(dict(op="rest",actor="hero",seconds=28800,safe=True))
    s.rng=Faces([17])
    s.turn(cast)
    check(held(),"second hold")
    walk=dict(op="travel",actor="seller",route="ab",mode="walk",background=True)
    q=dict(id="restrained-walk",guard=scope.guard(s.db),actions=[walk],adjudicate=True)
    pre=semantic(s.db)
    result=host.turn(s.db,q,s.rng)
    post=semantic(s.db)
    s.turn(tick(59))
    position=atlas.presence(s.db,"seller")
    check(held(),"premature expiry")
    lab.emit("QA-005","restrained actor cannot walk away before expiry",
             "pass" if not result["committed"] and pre==post else "failure",
             args=q,receipt=result.get("receipt"),before=digest(pre),after=digest(post),
             error=result.get("error"),held_at_59=True,presence=position)
    s.turn(tick(1))
    check(not held(),"failed expiry")
    if not result["committed"]:
        s.turn(walk,dm=True)
    s.close()
