"""Independent arithmetic oracles and state transitions. No state writes outside native commands."""
import copy
import itertools
from fractions import Fraction
from engine import adjudication, characters, equipment, liabilities, quantities, bindings, encounter
from fixture import contract, Session, action, tick, doc, ref, WARD, HARM
from test_m3 import Faces
from run import check, digest


def damage(lab):
    options = [[],["immune"],["resistant"],["vulnerable"],["vulnerable","resistant"],["immune","resistant"]]
    n=0
    for x,y,shield,pen in itertools.product(options,options,range(8),range(4)):
        parts=[dict(type=k,raw=raw,armor=armor,traits=traits)
               for k,raw,armor,traits in [("first",3,True,x),("second",4,True,y),("third",1,False,["resistant"])]]
        total=sum(t["raw"] for t in parts if t["armor"] and "immune" not in t["traits"])
        remaining=max(0,total-max(0,shield-pen))
        exact=[]
        for t in parts:
            traits=t["traits"]
            multiplier=0 if "immune" in traits else Fraction(2+("vulnerable" in traits)-("resistant" in traits),2)
            exact.append(t["raw"]*multiplier*(Fraction(remaining,total or 1) if t["armor"] else 1))
        check(adjudication.mitigation(parts,shield,pen)==exact,"D08 fractions")
        check(adjudication.mitigation(parts[::-1],shield,pen)==exact[::-1],"D08 permutation")
        n+=2
    lab.emit("D08","exact contribution oracle and reversed order",cases=n)


def economy(lab):
    def divisible(pack):
        next(r for r in pack if r["kind"]=="material")["data"].update(sale_unit="kg",price_c=1)
    s=Session(lab,"stock",events=False,customize=divisible)
    s.turn(dict(op="open_account",id="bank",owner="hero",kind="business",region="port",policy="QA"),dm=True)
    initial=s.person()["copper"]
    total=0
    for i,n in enumerate([1,499999,1,499999,499999,500001,999999,1,333333,333333,333334]):
        paid=(total+500000)//1000000
        total+=n
        due=(total+500000)//1000000
        buy=action("purchase_materials",seller="seller",accepted_copper=due-paid,
                   lines=[dict(lot="fixture.material",new_lot="buy"+str(i),count=0,micros=n)])
        s.turn(buy)
        s.turn(retry=s.last)
        check(initial-s.person()["copper"]==s.person("seller")["copper"]-initial==due,"cash conservation")
        check(quantities.amount(equipment.lot(s.person("seller"),"fixture.material"))==15000000-total,"stock")
        residual=total-due*1000000
        expected=(max(0,residual)*liabilities.FACTOR,max(0,-residual)*liabilities.FACTOR,0)
        check(liabilities.totals(s.db,"actor","hero")==expected,"signed debt")
        if residual>0:
            s.turn(dict(op="deposit",actor="hero",amount=s.person()["copper"],account="bank"),refuse="invalid")
    check(total==4000000,"unexpected total")
    s.snapshot("stock-restored")
    s.close()


def life(lab):
    s=Session(lab,"life",events=False)
    s.turn(dict(op="spend_resource",actor="hero",pool="mp",amount=12,reason="drain"))
    s.turn(s.cast(),refuse="invalid")
    for i in range(1,4):
        r=s.turn(s.cast(vitality=True))
        check(r["payment"]==dict(hp=4,mp=0) and r["healed"]==0 and
              s.person()["resources"]["hp"]==24-4*i,"vitality recursion")
    s.turn(dict(op="rest",actor="hero",seconds=28799,safe=True))
    check(s.person()["vitality"]==12,"premature recovery")
    s.snapshot("rest")
    s.turn(dict(op="rest",actor="hero",seconds=1,safe=True))
    check(s.person()["vitality"]==0 and s.person()["resources"]["hp"]==24,"rest failed")
    s.turn(s.cast(WARD))
    s.turn(s.cast(WARD),refuse="invalid")
    s.turn(tick(59))
    check(len(encounter.maintained(s.db,"hero"))==1,"expired early")
    s.turn(tick(1))
    check(not encounter.maintained(s.db,"hero"),"expired late")
    def wound(n):
        return action("trauma",target="seller",category="traumatic",reason="deadline test",harm=HARM,count=0,sides=4,flat=n)
    s.turn(wound(24))
    check(s.person("seller")["life"]=="dying","deadline missing")
    s.turn(dict(op="rest",actor="seller",seconds=18,safe=True),refuse="invalid")
    s.turn(tick(11))
    s.turn(wound(1))
    check(s.person("seller")["life"]=="dying","deadline shortened too far")
    s.turn(tick(1))
    check(s.person("seller")["life"]=="dead","deadline skipped")
    s.turn(s.cast(target="seller"),refuse="invalid")
    s.turn(dict(op="rest",actor="seller",seconds=28800,safe=True),refuse="invalid")
    s.snapshot("terminal")
    s.close()


def cascade(lab):
    def perks(pack):
        prev=next(r for r in pack if r["kind"]=="perk")
        for suffix in ("child","grandchild"):
            row=copy.deepcopy(prev)
            row["id"]=ref(suffix)["id"]
            row["data"]["prerequisites"]=[dict(id=prev["id"],version=1)]
            pack.append(row)
            prev=row
    s=Session(lab,"cascade",events=False,actors=False,customize=perks)
    owned=list(map(ref,["perk","child","grandchild"]))
    s.create("hero",doc(gear=[],perks=owned))
    plan=dict(mode="individual",remove=owned[:1])
    quote=characters.respec_plan(s.db,s.person(),plan,"hero")
    check(quote["price_c"]==5000 and quote["refunded_points"]==3 and quote["removed"]==owned
          and quote["cheaper_full_perk_reset_c"]==25,"D13 closure")
    a=dict(op="respec",actor="hero",plan=plan,accept_price_c=5000)
    s.turn(a,refuse="invalid")
    s.turn(dict(a,confirmed_quote=quote))
    check(not s.person()["perks"] and s.person()["copper"]==0,"respec")
    s.close()


def capacity(lab):
    def binding(pack):
        base=next(r for r in pack if r["kind"]=="enchantment")
        for i in range(3):
            b=copy.deepcopy(base)
            b["id"]="qa.band"+str(i)
            b["data"].update(tier=3,item_capacity=6,wearer_load=6,
                binding=dict(scope="wearer",group="same",attribute="CHA",bonus=i+1,toggle=True))
            pack.append(b)
        base["data"]["binding"].update(toggle=True,energy=dict(type="charges",requires_personal_mp=False,
            max_charges=3,cost_per_activation=1,initial_charges=0,recharge_method="natural",
            hours_per_charge=1,recharge_sequential=True,recharge_while_intact_and_inactive=True))
    s=Session(lab,"energy",events=False,customize=binding,actors=False)
    s.create("hero",doc(skill_ranks={"Enchanting":1}))
    # Derived projection of detached synthetic terms only. These lines never enter a save.
    actor=s.person()
    actor["gear"]=[dict(lot=f"lot{i}",entry=ref("equipment"),count=1,location="neck",
                       enchants=[dict(id="qa.band"+str(i),version=1)]) for i in range(3)]
    view=characters.derived(s.db,actor)
    check((view["arcane_load"],view["effective"]["CHA"],view["arcane_status"])==(18,3,"overloaded"),"D09")
    for n in range(0,82):
        thresholds=[100,125,150,200]
        check(equipment.load_band(n,40,thresholds,range(5))==sum(n*100>40*t for t in thresholds),"D09 bands")
    lab.emit("D09","derived-only duplicate projection, 82 exact load cases")
    s.turn(action("learn_recipe",recipe=ref("enchant"),source="training"))
    s.turn(action("start_project",project="bind",recipe=ref("enchant"),station="fixture.equipment",
                  vessel="fixture.weapon",quality="standard",batch=1))
    s.turn(action("work_project",project="bind",seconds=7200))
    s.rng=Faces([20])
    s.turn(action("finish_project",project="bind"))
    s.turn(action("move_item",lot="fixture.weapon",location="both",count=1))
    use=action("activate_binding",lot="fixture.weapon",binding=ref("enchantment"))
    def charges():
        return bindings.energy_at(s.db,equipment.lot(s.person(),"fixture.weapon"),ref("enchantment"))["charges"]
    check(charges()==0,"starts charged")
    s.turn(use,refuse="invalid")
    s.turn(tick(5400))
    check(charges()==1,"early recharge")
    s.turn(use)
    s.turn(retry=s.last)
    s.turn(tick(7200))
    check(charges()==0,"active recharge")
    s.turn(action("set_binding",lot="fixture.weapon",binding=ref("enchantment"),enabled=False))
    s.snapshot("charged")
    s.turn(tick(1800))
    check(charges()==1,"partial charge missing")
    s.turn(tick(10**6))
    check(charges()==3,"overcharge")
    s.close()


def hazard(lab):
    def plans(pack):
        b=next(x for x in pack if x["kind"]=="enchantment")["data"]
        b.update(tier=2,item_capacity=4,wearer_load=4)
        b["binding"].update(attribute="CHA",toggle=True)
        recipe=next(x for x in pack if x["id"]=="fixture.enchant")["data"]
        recipe.update(work_seconds=21600)
        recipe["production"].update(tier=2,base_dc=14)
    s=Session(lab,"risk",events=False,customize=plans,actors=False)
    s.create("hero",doc(skill_ranks={"Enchanting":2}))
    s.turn(action("learn_recipe",recipe=ref("enchant"),source="training"))
    s.turn(action("start_project",project="test",recipe=ref("enchant"),station="fixture.equipment",
                  vessel="fixture.weapon",quality="standard",batch=1))
    s.turn(action("work_project",project="test",seconds=21600))
    s.rng=Faces([20])
    s.turn(action("finish_project",project="test"))
    s.turn(action("move_item",lot="fixture.weapon",location="both",count=1))
    plan=dict(mode="attributes",stats=s.person()["stats"]|{"SPI":-3})
    change=dict(op="respec",actor="hero",plan=plan,accept_price_c=50)
    check("onfirm" in s.turn(change,refuse="invalid"),"hazard warning")
    s.turn(dict(op="award_skill",actor="hero",skill="Spiritual Attunement",source="lesson",
                reason="practice",difficulty="routine"))
    s.rng=Faces([19])
    s.turn(dict(change,accept_hazard=True))
    check(characters.derived(s.db,s.person())["arcane_status"]=="overloaded","exact 200%")
    s.snapshot("overload")
    s.turn(tick(599))
    start=s.person()["resources"]["hp"]
    s.rng=Faces([18,3,4])
    s.turn(tick(1))
    s.turn(retry=s.last)
    check(s.person()["resources"]["hp"]==start-7 and
          characters.derived(s.db,s.person())["arcane_load"]==0 and
          not s.db.execute("select * from overload").fetchone(),"D09 damage or disable")
    s.turn(tick(600))
    check(s.person()["resources"]["hp"]==start-7,"unexpected reactivation")
    s.close()


def renewal(lab):
    s=Session(lab,"renew",events=False)
    s.turn(s.cast(WARD))
    mp=s.person()["resources"]["mp"]
    s.turn(action("activity",safe=True,seconds=3659))
    check(s.person()["resources"]["mp"]==mp and s.person()["mana_seconds"]==3599,"focus time leaked")
    s.turn(action("activity",safe=True,seconds=1))
    s.turn(retry=s.last)
    check(s.person()["resources"]["mp"]==min(12,mp+2) and s.person()["mana_seconds"]==0,"regeneration")
    s.close()


def competition(lab):
    s=Session(lab,"funds",events=False)
    s.accounts()
    s.create("staff",doc())
    s.turn(dict(op="open_account",id="payroll",owner="staff",kind="personal",region="port",policy="QA"),dm=True)
    s.turn(contract("aa",amount=90),contract("zz",amount=80,credit="payroll"),dm=True)
    out=s.turn(tick(120))
    check(out["seconds"]==60 and "payroll" not in str(out),"unresolved priority")
    s.snapshot("choice")
    s.pending(order=["zz","aa"])
    s.turn(retry=s.last)
    check(dict(s.db.execute("select id,balance from account"))==dict(cash="20",payroll="80",till="0"),"double pay")
    s.close()


def reactions(lab):
    s=Session(lab,"reaction",events=False)
    s.create("third",doc())
    x,y,z=s.turn(dict(op="start_battle",actors=["hero","seller","third"],public=True))["order"]
    def attack(who):
        return action("attack",actor=who,target=z,weapon=None,reason="exercise",skill="Unarmed",attribute="STR",
                      modifier=0,advantage=False,disadvantage=False,harm=HARM,reaction="parry")
    s.rng=Faces([2,2,2])
    s.turn(attack(x))
    s.turn(action("end_turn",actor=x))
    s.turn(attack(y),refuse="invalid")
    for who in (y,z):
        s.turn(action("end_turn",actor=who))
    s.turn(attack(x))
    check(s.person(z)["resources"]["sp"]==8,"two reactions across two rounds")
    s.close()


def run(lab):
    for fn in (damage,economy,life,cascade,capacity,competition,reactions,renewal,hazard):
        fn(lab)
        lab.emit(fn.__name__,"all assertions reached")
    lab.emit("antimagic","suspend without pausing duration","blocked",reason="no reviewed suppression cast fixture")
    lab.emit("harvest","finite authored harvest","blocked",reason="no executable harvest action on this snapshot")
