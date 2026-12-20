"""One synthetic timeline. Structured commitments first, then legal seeded exploration."""
from engine import atlas, commerce, encounter, equipment, kernel, social, stories, views
from test_m3 import HYBRID, fixture_records
from fixture import Session, action, contract, tick, test_check, ref, HARM, WARD, DART
from run import check, encode, digest
from collections import Counter


def extend(pack):
    pack.extend(r for r in fixture_records() if r["id"]==HYBRID["id"])


def market(s):
    s.turn(dict(op="open_offer",id="stock",merchant="seller",entry=ref("material"),side="ask",
                quality="standard",channel="retail",availability=100,conditions=100,
                modifier=100,limit=dict(count=3),reason="Finite inventory"),dm=True)
    def sale(n,delivery):
        return dict(actor="hero",buyer="hero",seller="seller",
                    lines=[dict(lot="fixture.material",new_lot=delivery,count=n,offer="stock")])
    q=sale(3,"delivery")
    price=commerce.market_quote(s.db,q)["settled_copper"]
    prior=[s.person(k)["copper"] for k in ("hero","seller")]
    trade=dict(op="trade",public=True,**q,accepted_copper=price)
    s.turn(trade,dict(op="spend_resource",actor="hero",pool="sp",amount=500,reason="rollback"),refuse="invalid")
    s.turn(trade)
    s.turn(retry=s.last)
    check([s.person(k)["copper"] for k in ("hero","seller")]==[prior[0]-6,prior[1]+6],"cash")
    check(equipment.lot(s.person(),"delivery")["count"]==3 and
          equipment.lot(s.person("seller"),"fixture.material")["count"]==12,"stock")
    s.turn(dict(op="trade",public=True,**sale(1,"extra"),accepted_copper=2),refuse="invalid")


def commitments(s):
    s.accounts()
    s.turn(contract(periods=30,interval=86400),dm=True)
    s.turn(action("social_request",target="n",reason="ask directions",feasibility="acceptable"),dm=True)
    s.turn(dict(op="persona",id="hero",sheet="hero",profile=dict(name="Test")),dm=True)
    mem=dict(participants=["n","hero"],fact="synthetic private marker",certainty="firsthand",source="conversation",
             significance="request",consequences="none",confidential=True)
    s.turn(dict(op="remember",observer="n",event="directions",memory=mem),dm=True)
    s.turn(dict(op="story",id="q",transition="discover",basis="request"),dm=True)
    s.turn(dict(op="story",id="q",transition="accept",participates=True,basis="explicit opt-in"),dm=True)
    s.turn(s.cast(WARD))
    s.turn(s.cast(WARD),refuse="invalid")
    movement=dict(op="travel",actor="hero",route="ab",mode="walk")
    stop=s.turn(movement,dm=True,viewer="hero")
    check(stop["seconds"]==60 and not stop["arrived"],"barrier crossed")
    check("hidden-development" not in encode(s.result["receipt"]),"private event leak")
    check(stories.arc(s.db,"q")["ending"]=="late","independent deadline")
    check(not encounter.maintained(s.db,"hero"),"expiry")
    s.turn(tick(1),refuse="invalid")
    s.snapshot("pending")
    s.pending(effect=dict(feature="notice",value="posted"))
    s.turn(retry=s.last)
    s.turn(dict(op="resume_travel",actor="hero",generation=1,returning=False,basis="continue"),dm=True)
    s.turn(tick(228))
    check(atlas.presence(s.db,"hero")["place"]=="b","wrong arrival")
    s.turn(action("social_request",target="n",reason="remote",feasibility="acceptable"),dm=True,refuse="invalid")
    s.turn(movement,dm=True)
    check(social.dm_context(s.db,dict(observer="n",event="directions"))["memory"]==mem,"lost NPC memory")
    s.turn(dict(op="journal_entry",viewer="hero",id="a",observed="Returned",basis="arrival"),dm=True)
    check("synthetic private marker" not in encode(stories.journal(s.db,"hero")),"private journal leak")


def craft(s):
    s.turn(action("learn_recipe",recipe=ref("recipe"),source="test"))
    s.turn(action("start_project",project="job",recipe=ref("recipe"),station="fixture.equipment",batch=2,quality="standard"))
    check(equipment.lot(s.person(),"fixture.material")["count"]==11,"batch cost")
    s.turn(action("work_project",project="job",seconds=1000))
    s.turn(action("finish_project",project="job"))
    if s.person()["projects"]["job"]["status"]=="choice":
        s.turn(action("resolve_project",project="job",choice="lower",quality="poor"))
    s.turn(action("finish_project",project="job"),refuse="invalid")


def training(s):
    s.turn(dict(op="award_xp",actor="hero",amount=500,source="lesson",reason="training"))
    s.turn(action("practice_spell",spell=DART,source="lesson2",reason="study",seconds=1800))
    for stage in ("concept","theory","experiment","refinement","register"):
        a=action("research",project="research",stage=stage,seconds=21600 if stage=="refinement" else 0,reason="test")
        if stage=="concept":
            a["spell"]=HYBRID
        if stage in ("theory","experiment"):
            a.update(dc=10,binary="threshold")
        for _ in range(100):
            if s.turn(a)["advanced"]:
                break
        else:
            raise AssertionError("research did not converge")
    check(HYBRID in s.person()["spells"],"research registration")


def duel(s):
    s.turn(action("trauma",actor="seller",target="hero",reason="synthetic fall",category="traumatic",
                  count=0,sides=4,flat=3,harm=HARM))
    s.turn(s.cast())
    check(not s.person().get("wounds"),"acute injury persisted")
    combat=s.turn(dict(op="start_battle",actors=["hero","seller"],public=True))
    who,target=combat["order"]
    attack=action("attack",actor=who,target=target,reason="practice",weapon=None,skill="Unarmed",
                  attribute="STR",modifier=0,advantage=False,disadvantage=False,harm=dict(HARM,lethal=False),reaction="parry")
    s.turn(attack)
    s.turn(attack,refuse="invalid")
    s.turn(action("end_battle",actor=who,resolution="truce",reason="practice completed"))
    s.turn(action("move_item",lot="fixture.weapon",location="both",count=1))
    s.turn(action("move_item",lot="fixture.shield",location="left",count=1),refuse="invalid")


def explore(s):
    lab=s.lab
    distribution=Counter()
    n={"smoke":12,"mixed":300,"stress":1050}[lab.args.mode]
    for i in range(n):
        pc=s.person()
        choices=[tick(lab.rng.choice([10,60,86400])),test_check(),action("activity",seconds=600,safe=True),
                 dict(op="travel",actor="hero",route="ab",mode="walk"),
                 dict(op="rest",actor="hero",seconds=600,safe=True)]
        if pc["resources"]["sp"]>0:
            choices.append(dict(op="spend_resource",actor="hero",pool="sp",amount=1,reason="exercise"))
        if pc["resources"]["mp"]>=2:
            choices.append(s.cast(WARD))
        a=lab.rng.choice(choices)
        s.turn(a,dm=a["op"]=="travel",viewer="hero")
        distribution[a["op"]]+=1
        if a["op"]=="cast":
            s.turn(tick(60))
        s.bounds()
        if (i+1)%100==0:
            s.snapshot(f"periodic{i+1}")
            s.turn(retry=s.last)
    return distribution


def run(lab):
    s=Session(lab,customize=extend)
    market(s)
    commitments(s)
    craft(s)
    training(s)
    duel(s)
    s.turn(tick(31*86400))
    def wages():
        rows=[tuple(r) for r in s.db.execute("SELECT at,amount,periods FROM posting WHERE source='pay' ORDER BY at")]
        check(sum(int(amount) for _,amount,_ in rows)==60 and sum(n for _,_,n in rows)==30,"wage count")
        check([int(r[0]) for r in s.db.execute("SELECT balance FROM account ORDER BY id")]==[40,60],"balance")
        return rows
    paid=wages()
    prefix=s.actions
    counts=explore(s)
    s.snapshot("finish")
    check(wages()==paid,"callbacks repeated")
    lab.save("timeline.json",dict(committed_actions=s.actions,structured_actions=prefix,choices=counts,
                                  wages=paid,ending=stories.arc(s.db,"q")["ending"],state=s.bounds(),
                                  receipt_chain=digest([tuple(r) for r in s.db.execute("SELECT * FROM transaction_log ORDER BY revision")])))
    lab.emit("mixed","resource bounds, exact payments, recovery and deadlines",actions=s.actions)
    s.close()
