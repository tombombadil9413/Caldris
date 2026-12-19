"""Retrospective only. Run from the unchanged M6 archive. No game patches."""
from fractions import Fraction
from itertools import product
from collections import Counter
import json

from turns import (Fixture, MarketLab, atlas, author, characters, encounter,
                   kernel, lab, pack, portable, ref, request, rev, rows, world)
from scale import time_read
from engine import accounts, stories


def tick(f, seconds):
    return f.tx("advance", actor=None, public=None, seconds=seconds)


def refused(f, callback):
    db = f.db
    before = rows(db)
    try:
        callback()
    except ValueError as e:
        assert rows(db) == before
        return str(e)
    raise AssertionError("expected refusal")


def hubs():
    with lab(Fixture) as f:
        data = pack()
        data["trade"][0]["routes"] = ["r09999"]
        data["route"] = [dict(data["route"][0],id=f"r{i:05}") for i in range(10000)]
        data["place"].extend(dict(data["place"][0],id=f"p{i:05}") for i in range(9998))
        db = f.db
        world.install(db,data)
        f.dm("locate_fixture",actor="pc",place="a")
        for key in ("a","b","r09999"):
            f.dm("discover",viewer="pc",id=key,degree="surveyed",basis="test")
        def known_first():
            return [r[0] for r in db.execute("""SELECT e.route FROM discovery d CROSS JOIN edge e
                JOIN discovery v ON v.viewer=d.viewer AND v.item=e.destination
                WHERE d.viewer='pc' AND e.origin='a' AND e.route=d.item ORDER BY d.item LIMIT 25""")]
        def visible():
            return [r[0] for r in db.execute("""SELECT route FROM permitted WHERE viewer='pc'
                AND origin='a' ORDER BY route LIMIT 25""")]
        outcomes = {}
        for label,prefix,n in (("sparse","",0),("traveled","p",9998),("dense","r",9999)):
            db.execute("BEGIN")
            for i in range(n):
                atlas.discover(db,"pc",f"{prefix}{i:05}","surveyed")
            db.commit()
            db.execute("""CREATE TEMP TABLE permitted(viewer,origin,route,
                PRIMARY KEY(viewer,origin,route)) WITHOUT ROWID""")
            db.execute("""INSERT INTO permitted SELECT 'pc',e.origin,e.route FROM edge e
                CROSS JOIN discovery d ON d.viewer='pc' AND d.item=e.route
                CROSS JOIN discovery v ON v.viewer='pc' AND v.item=e.destination
                CROSS JOIN discovery o ON o.viewer='pc' AND o.item=e.origin""")
            expected = ["r09999"] if label!="dense" else [f"r{i:05}" for i in range(25)]
            assert visible()==known_first()==expected
            actual = [r["id"] for r in atlas.routes(db,"a","pc")]
            outcomes[label] = dict(discoveries=db.execute("SELECT count(*) FROM discovery WHERE viewer='pc'").fetchone()[0],
                                   returned=len(actual),expected=len(expected),correct=actual==expected,
                                   known_first=time_read(db,known_first),per_origin=time_read(db,visible))
            if label=="traveled":
                db.execute("BEGIN")
                atlas.discover(db,"pc","r09998","surveyed")
                assert known_first()==["r09998","r09999"] and visible()==["r09999"]
                db.execute("INSERT INTO permitted VALUES('pc','a','r09998')")
                assert known_first()==visible()
                db.rollback()
                assert known_first()==visible()==["r09999"]
                outcomes[label]["stale_until_maintained_and_rollback_verified"]=True
            db.execute("DROP TABLE permitted")
        portable.validate(db)
        return outcomes


def payments():
    results = {}
    for label,key,order,offset in (("original","rent",False,0),("registration_reversed","rent",True,0),
                                   ("renamed","wages",False,0),("earlier_income","wages",False,-1)):
        with lab(Fixture) as f:
            f.books(100)
            f.make("employee")
            f.dm("open_account",id="staff",owner="employee",kind="personal",region="port",policy="Fixture")
            income = f.contract(id="income",amount=100,category="service",periods=1,due=60+offset)
            outgoing = f.contract(id=key,amount=100,category="wages",periods=1,due=60,
                                  debit="bank",credit="staff",notice="Review wages")
            legs = [income,outgoing]
            f.batch(*(legs[::-1] if order else legs))
            f.restore()
            q = request(rev(f),dict(op="advance",seconds=61))
            out = kernel.transact(f.db,q)
            assert kernel.transact(f.db,q)==out
            status = f.db.execute("SELECT status FROM obligation WHERE id=?",(key,)).fetchone()[0]
            results[label] = dict(employee=int(f.db.execute("SELECT balance FROM account WHERE id='staff'").fetchone()[0]),
                                  outgoing_status=status,stopped=out["outcomes"][0]["decision_required"],
                                  at=kernel.state(f.db)["seconds"],
                                  bank=int(f.db.execute("SELECT balance FROM account WHERE id='bank'").fetchone()[0]))
            portable.validate(f.db)
    assert [r["outgoing_status"] for r in results.values()]==["paid","paid","default","paid"]
    return results


def cancellation():
    result = {}
    for early in (True,False):
        with lab() as f:
            f.dm("deadline",id="q")
            f.dm("milestone",id="meeting",basis="test",prompt="Review")
            tick(f,59)
            resolve = dict(op="story",id="q",transition="resolve",basis="test",ending="end")
            if early:
                f.batch(resolve)
            f.restore()
            out = tick(f,10)
            assert out["seconds"]==60 and out["decision_required"]
            assert stories.arc(f.db,"q")["ending"]==("end" if early else "late")
            f.tx("answer",actor=None,public=None,id=kernel.state(f.db)["waiting"],choice="acknowledge")
            error = refused(f,lambda:f.batch(resolve))
            tick(f,60)
            count = f.db.execute("SELECT count(*) FROM chronicle WHERE kind='resolved'").fetchone()[0]
            assert count==1
            result["early_close" if early else "due"] = dict(ending=stories.arc(f.db,"q")["ending"],
                    resolutions=count,second_close=error)
            portable.validate(f.db)
    return result


def jobs():
    result = {}
    for mode in ("station","vessel","partial","pause"):
        with lab() as f:
            f.tx("learn_recipe",recipe=ref("enchant"),source="test")
            f.tx("start_project",project="p",recipe=ref("enchant"),batch=1,quality="standard",
                 station="fixture.equipment",vessel="fixture.weapon")
            f.tx("queue_project",project="p",seconds=600)
            f.batch(f.contract(id="pay",category="wages",amount=80,periods=1,due=600))
            tick(f,120)
            if mode=="pause":
                f.tx("pause_project",project="p")
                f.tx("queue_project",project="p",seconds=600)
            else:
                f.dm("damage_item",owner="pc",lot="fixture.weapon" if mode=="vessel" else "fixture.equipment",
                     points=1 if mode=="partial" else 100,event="deliberate")
            f.restore()
            tick(f,480)
            worker=f.worker()
            paid = int(f.db.execute("SELECT balance FROM account WHERE id='bank'").fetchone()[0])
            assert paid==80
            first=worker["projects"]["p"]["worked"]
            tick(f,120)
            finish=f.worker()["projects"]["p"]["worked"]
            assert finish==dict(pause=720,partial=600,station=120,vessel=120)[mode]
            result[mode]=dict(posted_work_at_600=first,posted_work_at_720=finish,
                              active_at_600="assigned_work" in worker,unconditional_wage=paid)
            portable.validate(f.db)
    return result


def credit():
    with lab(MarketLab) as f:
        f.make("two")
        for who,conditions in (("pc",88),("two",113)):
            f.offer(account="bank",id=who,modifier=100,conditions=conditions)
            q=dict(f.trade(offer=who),actor=who,buyer=who)
            f.tx("trade",accepted_copper=2,**q)
        def plan(who):
            return dict(op="final_settlement",preview=accounts.preview_settlement(f.db,who,"account","bank"),
                        customer_consent=True,counterparty_consent=True,agreement="test")
        a,b=plan("pc"),plan("two")
        f.tx("withdraw",actor="npc",public=None,account="bank",amount=3)
        def view():
            v=accounts.finances(f.db,"npc","bank")
            return {k:v[k] for k in ("payable_copper","receivable_copper","reserved_copper","balance")}
        results=dict(mixed=view())
        assert results["mixed"]["reserved_copper"]==1
        results["aggregate_refusals"]=[
            refused(f,lambda:f.batch(b,dict(a,customer_consent=False))),
            refused(f,lambda:f.batch(a,dict(b,counterparty_consent=False)))]
        def permission(amount):
            return f.dm("authorize_credit",kind="account",party="bank",limit_copper=amount,authority="test")
        permission(1)
        f.tx("withdraw",actor="npc",public=None,account="bank",amount=1)
        results["authorized"]=view()
        results["unsupported_revocation"]=refused(f,lambda:permission(0))
        f.tx("deposit",actor="npc",public=None,account="bank",amount=1)
        permission(0)
        # Another authentic sale changes the terms without removing the claim.
        f.tx("trade",accepted_copper=2,**f.trade(offer="pc",delivery="later"))
        results["stale_second_leg"]=refused(f,lambda:f.batch(b,a))
        results["after_new_sale"]=view()
        f.restore()
        q=request(rev(f),b,plan("pc"),key="agreed")
        receipt=kernel.transact(f.db,q,dm=True)
        before=rows(f.db)
        assert receipt==kernel.transact(f.db,q,dm=True) and before==rows(f.db)
        results["final"]=view()
        assert results["final"]["payable_copper"]==results["final"]["receivable_copper"]=="0"
        portable.validate(f.db)
        return results


def critical_control():
    from test_m41_directive import Capacity
    results = {}
    for name,treated in (("unassisted",False),("stabilized",True)):
        with lab(Capacity) as f:
            f.make("helper")
            f.setup_bands()
            f.equip(2,[20])
            f.equip(3,[1,6,6,6,6,1])
            assert f.worker()["life"]=="dying"
            f.restore()
            if treated:
                f.tx("stabilize",actor="helper",target="pc",dc=10,binary="threshold",faces=[20])
            tick(f,18)
            results[name]=f.worker()["life"]
            portable.validate(f.db)
    return results


def percent(p):
    return round(100*float(p),6)


def chance(bonus,dc):
    return Fraction(sum(x+bonus>=dc for x in range(1,21)),20)


def builds():
    configs = [
        # Level, SPI, VIT, INT, attunement, concentration, current, Arcane affinity.
        (1,0,0,2,0,0,0,True),
        (4,2,2,1,1,2,1,False),
        (10,4,-1,5,3,3,4,True),
        (20,5,4,5,4,5,4,False),
        (30,7,3,7,6,6,6,True)]
    results=[]
    with lab() as f:
        for key in ("dependent","independent"):
            row=kernel.lookup(f.db,"fixture.perk")
            row["id"]=ref(key)["id"]
            row["data"]["bonuses"]={}
            if key=="dependent":
                row["data"]["prerequisites"]=[ref("perk")]
            author.author_import(f.db,[row])
        for level,spi,vit,intel,att,conc,arc,aff in configs:
            actor=f.worker()
            actor["stats"].update(SPI=spi,VIT=vit,INT=intel)
            actor.update(xp=250*level*(level-1),perks=[ref(k) for k in ("perk","dependent","independent")],
                         affinities=["Arcane" if aff else "Frost"])
            actor["skills"]={key:dict(allocated=0,earned_units=characters.SKILL_THRESHOLDS[n]*3600)
                             for key,n in zip(("Spiritual Attunement","Concentration","Arcane"),(att,conc,arc))}
            info=characters.derived(f.db,actor)
            actor["resources"]=dict(info["maxima"])
            hp=actor["resources"]["hp"]
            encounter.save(f.db,"pc",actor)
            portable.validate(f.db)
            quote=encounter.cast_quote(f.db,dict(actor="pc",distance_m=1,spell=ref("spell"),
                                                  requirements=[],modification="test"))
            control=chance(intel+encounter.rank(actor,"Arcane")+2*aff,quote["control_dc"])
            concentration=chance(spi+encounter.rank(actor,"Concentration"),10)
            risks=[]
            for dc,dice in ((16,2),(20,4)):
                p=chance(spi+encounter.rank(actor,"Spiritual Attunement"),dc)
                damage=Counter(map(sum,product(range(1,7),repeat=dice)))
                for start_hp in (hp,8):
                    injury_check=Fraction(sum(n for d,n in damage.items() if d*2>=hp or d>=start_hp),6**dice)
                    zero=Fraction(sum(n for d,n in damage.items() if d>=start_hp),6**dice)
                    risks.append(dict(dc=dc,hp=start_hp,entry_failure=percent(1-p),
                        failure_by_60_min=percent(1-p**7),entry_injury=percent((1-p)*injury_check*(1-chance(vit,15))),
                        entry_dying=percent((1-p)*zero)))
            options=[]
            for purse in (actor["copper"],5000,25000):
                sample=dict(actor,copper=purse)
                selected=characters.respec_plan(f.db,sample,dict(mode="individual",remove=[ref("perk")]),"pc")
                reset=characters.respec_plan(f.db,sample,dict(mode="perks"),"pc")
                assert len(selected["removed"])==2 and len(reset["removed"])==3
                options.append(dict(purse=purse,partial=selected["price_c"],full=reset["price_c"],
                                    partial_affordable=selected["affordable"],full_affordable=reset["affordable"]))
            results.append(dict(level=level,spi=spi,vit=vit,intelligence=intel,affinity=aff,attunement=att,
                                concentration=conc,arcane=arc,hp=hp,mp=actor["resources"]["mp"],
                                modification_cost=quote["price_mp"],success=percent(control),
                                unstable_success=percent(control**2),stable_retained_after_three=percent(concentration**3),
                                strained_retained_after_three=percent(chance(spi+conc-2,10)**3),
                                overload=risks,respec=options))
    return results


def exact(parts,armor,ward,penetration,count_immune):
    # Analytical candidate restricted to one common protection eligibility group.
    eligible = [e and (count_immune or factor>0) for n,factor,e in parts]
    total = sum(n for (n,_,_),ok in zip(parts,eligible) if ok)
    left = max(0,total-max(0,armor+ward-penetration))
    shares = [Fraction(n*factor,2)*(Fraction(left,total) if ok and total else 1)
              for (n,factor,_),ok in zip(parts,eligible)]
    return int(sum(shares)),shares


def candidate():
    cases = 0
    changes = 0
    for a,b,t,u,eligible in product(range(1,6),range(1,6),range(4),range(4),(True,False)):
        parts=[(a,t,True),(b,u,eligible)]
        for dr,ward,pen in product(range(5),range(3),range(3)):
            both=[]
            for immune in (True,False):
                def loss(seq=parts,d=dr,w=ward,p=pen):
                    return exact(seq,d,w,p,immune)[0]
                value,shares=exact(parts,dr,ward,pen,immune)
                assert value==loss(parts[::-1]) and loss(d=dr+1)<=value and loss(w=ward+1)<=value
                assert value<=loss(p=pen+1)
                if a>1:
                    split=[(1,t,True),(a-1,t,True),parts[1]]
                    split_value,split_shares=exact(split,dr,ward,pen,immune)
                    assert split_value==value and sum(split_shares[:2])==shares[0]
                both.append(value)
            changes+=both[0]!=both[1]
            cases+=1
    tiny=[(1,1,True)]
    return dict(cases_per_policy=cases,immune_policy_changes=changes,violations=0,
                simultaneous=exact(tiny+tiny,0,0,0,True)[0],separate=2*exact(tiny,0,0,0,True)[0])


if __name__=="__main__":
    print(json.dumps(dict(hubs=hubs(),payments=payments(),cancellation=cancellation(),jobs=jobs(),
                          mixed_credit=credit(),critical_control=critical_control(),builds=builds(),candidate=candidate()),indent=2))
