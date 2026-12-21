"""Additional tests of the untouched M6.0 snapshot. See SECOND-PASS.md."""
from turns import (ATTACK,CAST,CHECK,DAY,FACT,HARM,MEM,TRAVEL,WEEK,Faces,Fixture,Lab,MarketLab,
                   atlas,author,characters,changes,encode,encounter,equipment,json,kernel,lab,
                   pack,paths,perf_counter,portable,ref,request,rev,rows,stats,stories,world)
from engine import commerce, social


def rewinds():
    with lab() as f:
        portable.export(f.db,f.root/"base.zip")
        tokens = []
        for index,claim in enumerate(("Accepted","Refused")):
            if index:
                portable.restore(f.root/"base.zip",f.root/"again")
                f.db = kernel.connect(f.root/"again/state.sqlite")
                f.addCleanup(f.db.close)
            f.batch(dict(op="remember",observer="witness",event="later",memory=dict(MEM,fact=claim)),
                    dict(op="observe",scope="a",id="mark",body=claim,source="test",certainty="firsthand",public=True),
                    dm=True)
            actual = social.dm_context(f.db,dict(observer="witness"))
            public = kernel.context(f.db,dict(scope="a"))
            assert actual["recent"][0]["fact"]==public["observations"][0]["body"]==claim
            tokens.append((actual["cache"],public["cache"]))
            portable.validate(f.db)
        assert tokens[0]==tokens[1]
        return dict(claims=["Accepted","Refused"],equal_tokens=True,
                    stale_social_accepted=social.dm_context(f.db,dict(observer="witness",cached=tokens[0][0]))["unchanged"],
                    stale_player_accepted=kernel.context(f.db,dict(scope="a",cached=tokens[0][1]))["unchanged"])


def protection():
    damage = {}
    for rating in (0,3):
        for declared in (0,3):
            for key in ("single","typed","attack","spell"):
                with lab() as f:
                    if rating:
                        armor = kernel.lookup(f.db,"fixture.armor")
                        armor["version"] = 2
                        armor["data"].update(min_str=0,dr=rating)
                        author.author_import(f.db,[armor])
                        actor = f.worker("npc")
                        actor["gear"].append(dict(entry=dict(id="fixture.armor",version=2),count=1,location="torso"))
                        actor["carried_g"] = equipment.mass(f.db,actor)
                        encounter.save(f.db,"npc",actor)
                    assert equipment.primary_armor(f.db,f.worker("npc"))[1]==rating
                    raw = dict(count=0,sides=4,flat=4)
                    base = dict(op="trauma",actor="pc",target="npc",reason="synthetic",category="traumatic",public=True)
                    a = dict(single=dict(base,**raw),typed=dict(base,components=[
                        dict(raw,type="bludgeoning",armor=True,traits=[])]),attack=ATTACK,spell=CAST)[key]
                    result = f.batch(dict(a,harm=dict(HARM,dr=declared)),dm=False,faces=[15,4])[0]
                    portable.validate(f.db)
                    damage.setdefault(f"equipped_{rating}_declared_{declared}",{})[key]=result["damage"]
    return damage


def boundary():
    with lab() as f:
        f.dm("milestone",id="meeting",basis="test")
        travel = f.batch(TRAVEL)[0]
        assert travel["arrived"] and travel["seconds"]==288
        assert stories.context(f.db,"n")["history"][0]["at"]==60
        assert not stories.context(f.db,"a")["features"]
    with lab() as f:
        f.dm("milestone",id="meeting",basis="test",prompt="TEST MARKER")
        out = f.tx("advance",actor=None,public=None,seconds=DAY)
        assert out["notices"][0]["notice"]=="TEST MARKER"
        f.restore()
        assert kernel.state(f.db)["waiting"]==out["notices"][0]["id"]
    with lab() as f:
        f.tx("learn_recipe",recipe=ref("alchemy"),source="fixture")
        f.tx("start_project",project="p",recipe=ref("alchemy"),batch=1,quality="standard",station="fixture.equipment")
        f.batch(f.contract(due=100,interval=100,amount=5,periods=3))
        f.batch(dict(TRAVEL,background=True))
        f.tx("queue_project",project="p",seconds=200)
        f.tx("advance",actor=None,public=None,seconds=150)
        f.restore()
        assert f.db.execute("SELECT count(*) FROM journey").fetchone()[0]==1
        resume = request(rev(f),dict(op="advance",seconds=150),key="continue")
        receipt = kernel.transact(f.db,resume)
        assert receipt==kernel.transact(f.db,resume)
        actor = f.worker()
        result = dict(location=actor["place"]["id"],worked=actor["projects"]["p"]["worked"],
                      material=equipment.lot(actor,"fixture.material")["count"],
                      bank=int(f.db.execute("SELECT balance FROM account WHERE id='bank'").fetchone()[0]),
                      paid_periods=f.db.execute("SELECT sum(periods) FROM posting WHERE category='rent'").fetchone()[0],
                      time=kernel.state(f.db)["seconds"])
        assert result==dict(location="b",worked=200,material=13,bank=15,paid_periods=3,time=300)
        portable.validate(f.db)
    with lab() as f:
        before = rows(f.db)
        try:
            f.tx("trade",accepted_copper=2,**f.trade())
        except ValueError as exc:
            assert not changes(before,rows(f.db))
            error = str(exc)
        else:
            raise AssertionError("expected legacy place mismatch")
    return dict(unprompted=travel,public_prompt=out["notices"][0]["notice"],restored_waiting=True,
                journey_with_production=result,same_canon_place_legacy_offer=error)


def partitions():
    results = {}
    for count in (2,3,4,5,8):
        with lab(MarketLab) as f:
            buyers = ["pc"] + [f"b{i}" for i in range(1,count)]
            for buyer in buyers[1:]:
                f.make(buyer)
            f.offer(account="bank",id="half",modifier=100,conditions=75,limit=dict(count=count))
            for who in buyers:
                q = dict(f.trade(offer="half"),actor=who,buyer=who)
                f.tx("trade",accepted_copper=2,**q)
            reserve = (count+1)//2
            f.tx("withdraw",actor="npc",public=None,account="bank",amount=2*count-reserve)
            f.restore()
            from engine import accounts
            actions = []
            for i,who in enumerate(buyers):
                method = "nearest" if i<reserve else "forgive"
                preview = accounts.preview_settlement(f.db,who,"account","bank",method)
                actions.append(dict(op="final_settlement",preview=preview,customer_consent=True,
                                    counterparty_consent=True,agreement="synthetic"))
            before = rows(f.db)
            try:
                f.batch(*actions)
            except ValueError as exc:
                assert "after reserving liabilities" in str(exc)
                assert not changes(before,rows(f.db))
            else:
                raise AssertionError("expected payment-first rejection")
            commit = request(rev(f),*reversed(actions),key="settle")
            receipt = kernel.transact(f.db,commit,dm=True)
            assert f.db.execute("SELECT count(*) FROM reconciliation").fetchone()[0]==count
            assert int(f.db.execute("SELECT balance FROM account WHERE id='bank'").fetchone()[0])==0
            portable.export(f.db,f.root/"after.zip")
            portable.restore(f.root/"after.zip",f.root/"again")
            db = kernel.connect(f.root/"again/state.sqlite")
            try:
                assert kernel.transact(db,commit,dm=True)==receipt and rows(db)==rows(f.db)
            finally:
                db.close()
            results[count]=dict(available=reserve,explicit_waivers=count-reserve,pay_first_rollback=True,
                                waive_first_closes_claims=True,restored_retry_unchanged=True)
    return results


if __name__=="__main__":
    print(json.dumps(dict(rewind=rewinds(),damage=protection(),integration=boundary(),settlements=partitions()),indent=2))
