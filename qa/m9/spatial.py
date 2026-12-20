"""M8 group targeting negative control. Authoritative presence overrides a claimed range."""
import random
from engine import atlas, characters, kernel, scope, host
from test_m3 import Faces
from fixture import Session, doc, action, HARM, semantic
from run import Blocked, check, digest


def run(lab):
    try:
        from engine import catalogue_map
    except ImportError:
        raise Blocked("M7.2 has no group mapping")
    spell = dict(id="radiance.dawn_chorus", version=1)
    if spell["id"] not in catalogue_map.SPELLS:
        raise Blocked("Dawn Chorus is unmapped")
    s = Session(lab,events=False,actors=False)
    s.create("hero", doc(level=4,stats=doc()["stats"]|{"INT":3},affinities=["Radiance"]))
    s.create("seller",doc())
    s.turn(dict(op="raise_attribute",actor="hero",attribute="INT",points=2))
    s.rng = Faces([20])  # deterministic learning control only
    s.turn(action("study_spell",spell=spell,method="master",source="test master",seconds=10**6))
    check(spell in s.person()["spells"],"learning failed")
    s.rng = random.Random(7)
    s.turn(action("trauma",target="seller",reason="Hazard",category="traumatic",count=0,sides=4,flat=8,harm=HARM))
    s.turn(dict(op="travel",actor="seller",route="ab",mode="walk"),dm=True)
    positions = [atlas.presence(s.db,k)["place"] for k in ("hero","seller")]
    check(positions==["a","b"],"need separate places")
    refusal = s.turn(s.cast(target="seller"),refuse="invalid")
    check("different locations" in refusal,"single target refused for wrong reason")
    a = action("cast",spell=spell,vitality=False,
               requirements=["verbal","somatic","authored target and limitations satisfied"],
               targets=[dict(target="seller",distance_m=1,willing=True)])
    before = semantic(s.db)
    q = dict(id="remote",guard=scope.guard(s.db),actions=[a],viewer="hero")
    def resources():
        return [s.person()["resources"]["mp"],s.person("seller")["resources"]["hp"]]
    previous = resources()
    result = host.turn(s.db,q,s.rng)
    passed = not result["committed"] and semantic(s.db)==before and "location" in result.get("error","")
    lab.emit("QA-001","reject inconsistent presence before payment, dice or healing",
             "pass" if passed else "failure",args=q, positions=positions, single_target=refusal,
             before_mp_hp=previous,after_mp_hp=resources(),receipt=result.get("receipt"),error=result.get("error"),
             before_state=digest(before),after_state=digest(semantic(s.db)),revision=kernel.state(s.db)["revision"])
    s.close()
