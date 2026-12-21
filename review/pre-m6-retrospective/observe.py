"""Pre-M6 retrospective, first pass. Run from the pinned M6.0 tree.
Read-only analysis of rules on disposable synthetic saves. No production patch.
"""
from contextlib import contextmanager
from fractions import Fraction
from itertools import product
import json
from pathlib import Path
import platform
import sqlite3
import sys

ROOT = Path.cwd()
sys.path[:0] = [str(ROOT), str(ROOT/"tests")]
from engine import accounts, adjudication, characters, commerce, liabilities, kernel, portable, social
from test_m3 import HARM
from test_m5 import Fixture
from test_m41_directive import Capacity

KINDS = ("slashing","piercing","bludgeoning")
FACTORS = {"ordinary":2,"resistant":1,"vulnerable":3,"immune":0}


@contextmanager
def scenario(cls=Fixture):
    case = cls()
    try:
        case.setUp()
        yield case
        portable.validate(case.db)
    finally:
        case.doCleanups()


def packet(amounts, traits):
    return [dict(type=k,raw=x,traits=[] if t=="ordinary" else [t],armor=True)
            for k,x,t in zip(KINDS,amounts,traits,strict=False)]


def dispatch_hit(amounts, traits, dr, reverse=False):
    with scenario() as f:
        f.make("npc")
        terms = dict(actor="pc",target="npc",reason="synthetic",category="traumatic")
        f.tx("trauma",**terms,count=0,sides=4,flat=21,harm=HARM)
        assert f.worker("npc")["resources"]["hp"] == 3
        parts = packet(amounts,traits)
        if reverse:
            parts.reverse()
        for part in parts:
            part.update(count=0,sides=4,flat=part.pop("raw"))
        out = f.tx("trauma",**terms,components=parts,harm=dict(HARM,dr=dr))
        f.restore()
        sheet = characters.sheet(f.db,"npc")
        return dict(dr=dr, reverse=reverse, loss=out["damage"], restored_hp=sheet["resources"]["hp"],
                    restored_life=sheet.get("life","alive"), survival_events=f.db.execute("SELECT count(*) FROM survival").fetchone()[0])


def damage():
    result = {}
    for n,cap in ((2,12),(3,6)):
        component_changes = component_rises = 0
        cases = comparisons = sensitive = rises = reference_rises = differs = 0
        for amounts in product(range(1,cap+1),repeat=n):
            total = sum(amounts)
            for traits in product(("ordinary","resistant","vulnerable"),repeat=n):
                hits = packet(amounts,traits)
                scaled = sum(x*FACTORS[t] for x,t in zip(amounts,traits))
                prev = ref_prev = parts_prev = None
                for dr in range(total+1):
                    # Analytical counterfactual only. One exact shared proportional reduction,
                    # then floor once at HP settlement. No effect on the engine under test.
                    reference = scaled*(total-dr)//(2*total)
                    parts = sum(x*FACTORS[t]*(total-dr)//(2*total) for x,t in zip(amounts,traits))
                    loss = sum(adjudication.mitigation(hits,dr,0))
                    backwards = sum(adjudication.mitigation(hits[::-1],dr,0))
                    sensitive += loss != backwards
                    differs += loss != reference
                    component_changes += loss != parts
                    cases += 1
                    if prev is not None:
                        comparisons += 1
                        rises += loss > prev
                        reference_rises += reference > ref_prev
                        component_rises += parts > parts_prev
                    prev,ref_prev,parts_prev = loss,reference,parts
        result[f"{n}_parts"] = dict(max_part=cap,ordered_cases=cases,affected_by_reversal=sensitive,
            adjacent_dr_comparisons=comparisons,damage_increased=rises,
            changed_by_exact_component_floors=component_changes,exact_component_floor_increases=component_rises,
            changed_by_exact_single_floor=differs,exact_single_floor_increases=reference_rises)
    a = ((2,2),("resistant","vulnerable"))
    b = ((1,4,4),("ordinary","resistant","resistant"))
    result["order"] = [dispatch_hit(*a,1,rev) for rev in (False,True)]
    result["more_armor"] = [dispatch_hit(*b,dr) for dr in (3,4)]
    result["strict_remainders"] = [
        dict(dr=dr,remainder_numerators=[x*dr%15 for x in (1,5,9)],
             loss_by_type=adjudication.mitigation(packet((1,5,9),b[1]),dr,0))
        for dr in (7,8)]
    assert [sum(row["loss_by_type"]) for row in result["strict_remainders"]]==[3,4]
    assert [r["loss"] for r in result["order"]] == [3,2]
    assert [r["restored_life"] for r in result["more_armor"]] == ["alive","dying"]
    result["zero_dr_two_resisted_ones"] = dict(current=sum(adjudication.mitigation(
        packet((1,1),("resistant","resistant")),0,0)),single_floor=1)
    result["immune_share_probe"] = dict(without_immune=adjudication.mitigation(
        packet((4,),("ordinary",)),2,0),with_immune=adjudication.mitigation(
        packet((4,4),("ordinary","immune")),2,0))
    return result


def settlement_action(f, key, method="nearest"):
    return dict(op="final_settlement",preview=accounts.preview_settlement(f.db,key,"account","bank",method),
                customer_consent=True,counterparty_consent=True,agreement="synthetic consent")


def blocked(f,*actions):
    before = list(f.db.iterdump())
    try:
        f.batch(*actions)
    except ValueError as e:
        assert before == list(f.db.iterdump())
        assert "after reserving liabilities" in str(e)
        return str(e)
    raise AssertionError("expected settlement refusal")


def finances(f):
    fields = ["balance","payable_copper","reserved_copper","spendable_copper"]
    books = accounts.finances(f.db,"npc","bank")
    return {k:books[k] for k in fields}


def wallet_sum(f):
    return sum(f.worker(w)["copper"] for w in ("pc","npc","third")) + sum(
        int(row[0]) for row in f.db.execute("SELECT balance FROM account"))


def settlement():
    outcomes = {}
    for option in ("separate","agreed_adjustment","funded"):
        with scenario() as f:
            f.books()
            f.make("third")
            cash = wallet_sum(f)
            f.offer(account="bank",modifier=100,conditions=75,limit=dict(count=2))
            for who in ("pc","third"):
                query = dict(f.trade(),actor=who,buyer=who)
                quote = commerce.market_quote(f.db,query)
                assert quote["exact_copper"]=="1.5" and quote["settled_copper"]==2
                f.tx("trade",accepted_copper=2,**query)
            f.tx("withdraw",actor="npc",public=None,account="bank",amount=3)
            assert wallet_sum(f)==cash
            f.restore()
            data = dict(restored=finances(f))
            first = settlement_action(f,"pc")
            second = settlement_action(f,"third")
            assert all(row['preview']['residual']*2==-liabilities.SCALE for row in (first,second))
            data["customer_signed_quotes"] = [row["preview"]["coins"] for row in (first,second)]
            if option=="separate":
                data["first_blocked"] = blocked(f,first)
                data["second_blocked"] = blocked(f,second)
                data["both_rolled_back"] = True
            else:
                if option=="agreed_adjustment":
                    second = settlement_action(f,"third","forgive")
                    data["pay_then_forgive"] = blocked(f,first,second)
                else:
                    f.tx("deposit",actor="npc",public=None,account="bank",amount=1)
                req = dict(id="terminal",expected_revision=kernel.state(f.db)["revision"],actions=[second,first])
                receipt = kernel.transact(f.db,req,dm=True)
                assert receipt==kernel.transact(f.db,req,dm=True)
                data["legs"] = [dict(customer=r[0],signed_coins=r[1],signed_adjustment_c=str(Fraction(r[2],liabilities.SCALE)))
                                for r in f.db.execute("SELECT customer,coins,adjustment FROM reconciliation ORDER BY seq")]
                f.dm("close_account",id="bank",owner="npc",reason="fixture completed")
                data["closed"] = True
                data["retry_identical"] = True
            assert wallet_sum(f)==cash
            data["coins_conserved"] = True
            outcomes[option]=data
    return outcomes


def pct(p):
    return round(float(100*p),5)


def balance():
    overload = []
    for bonus,dc in product((0,5,10,13),(16,20)):
        success = Fraction(sum(face+bonus>=dc for face in range(1,21)),20)
        overload.append(dict(bonus=bonus,dc=dc,entry_failure_pct=pct(1-success),
                             by_minute_50_pct=pct(1-success**6),by_minute_60_pct=pct(1-success**7)))
    with scenario(Capacity) as f:
        f.setup_bands()
        f.equip(2,[20])
        f.tx("advance",actor=None,public=None,seconds=3600,faces=[20]*6)
        successes = [r[0] for r in f.db.execute("SELECT at FROM overload_history ORDER BY at")]
        assert successes==list(range(0,3601,600))
    with scenario(Capacity) as f:
        f.setup_bands()
        f.equip(2,[1,3,4])
        f.tx("advance",actor=None,public=None,seconds=3600)
        after = dict(hp=f.worker()["resources"]["hp"],load=characters.sheet(f.db,"pc")["arcane_load"],
                     checks=f.db.execute("SELECT count(*) FROM overload_history").fetchone()[0])
        assert after==dict(hp=17,load=12,checks=1)
    concentration = []
    for hits,n in product((1,3),(1,2,3)):
        p = Fraction(4,5)**hits
        concentration.append(dict(hits=hits,initial=n,all_pct=pct(p**n),any_pct=pct(1-(1-p)**n),
                                  expected_effects=float(p*n),priority_pct=pct(p)))
    control = []
    for dc,extra in ((12,1),(16,2),(20,4)):
        for affinity in (False,True):
            # Illustrative base 4 MP, INT +3, proficiency +2, no other discounts.
            bonus = 5 + 2*int(affinity)
            cost = 4+extra-int(affinity)
            p = Fraction(sum(face+bonus>=dc for face in range(1,21)),20)
            control.append(dict(dc=dc,affinity=affinity,cost=cost,control_success_pct=pct(p),
                         expected_mp_per_control_success=str(cost/p),success_in_12mp_pct=pct(1-(1-p)**(12//cost))))
    return dict(overload=overload,successful_check_seconds=successes,one_suppression_at_entry=after,
                concentration=concentration,modification=control,
                cheaper_full_reset_through_level={str(n):max(level for level in range(1,31)
                     if 25*level**2<5000*n) for n in range(1,6)})


def ward_comparison():
    from tempfile import TemporaryDirectory
    from engine import author, encounter, spells
    from test_m3 import M3, WARD, fixture_records

    class WardFixture(M3):
        def setUp(self):
            tmp = TemporaryDirectory()
            self.addCleanup(tmp.cleanup)
            path = Path(tmp.name)/"fixture.sqlite"
            kernel.init(path,True)
            self.db = kernel.connect(path)
            self.addCleanup(self.db.close)
            spells.import_dm(self.db,ROOT/"dm/Caldris-v0.2.zip")
            pack = fixture_records()
            ward = next(row for row in pack if row["id"]==WARD["id"])
            ward["data"]["program"]["effect"] = spells.program_effect("ward",flat=3,seconds=60,channel="physical")
            author.author_import(self.db,pack)
            self.make()
            self.make("npc")

    results = {}
    for active in (False,True):
        outcomes = []
        for typed in (False,True):
            with scenario(WardFixture) as f:
                if active:
                    f.cast(WARD,target="npc")
                shield = encounter.protection(f.db,"npc","ward:physical")
                assert shield==3*active
                raw = dict(count=0,sides=4,flat=5)
                if typed:
                    raw = dict(components=[dict(**raw,type="physical",armor=True,traits=[])])
                hit = f.op(dict(op="trauma",actor="pc",target="npc",reason="synthetic",category="traumatic",
                                harm=HARM,public=True,**raw))
                outcomes.append(dict(typed=typed,ward=shield,damage=hit["damage"],hp=f.actor("npc")["resources"]["hp"]))
        results["active" if active else "absent"] = outcomes
    return results


def sizes(query, reply):
    return dict(request_bytes=len(kernel.encode(query).encode()),response_bytes=len(kernel.encode(reply).encode()))


def usability():
    from test_m5 import Society
    results = {}
    with scenario(Society) as f:
        def submit(key,*actions):
            req = dict(id=key,expected_revision=kernel.state(f.db)["revision"],actions=list(actions))
            receipt = kernel.transact(f.db,req,dm=True)
            assert receipt["outcomes"]==[{"concealed":True}]*len(actions)
            results[key] = sizes(req,receipt)

        def context(key,**terms):
            query = dict(observer="witness",**terms)
            reply = social.dm_context(f.db,query)
            results[key] = sizes(query,reply)
            return reply

        fact = ("The witness signed the receipt for the test parcel after the clerk verified its seal, "
                "checked the reference against the duplicate invoice and recorded the time of arrival. "
                "The parcel was empty.")
        submit("record",f.memory(fact=fact),f.change())
        recent = context("recent")
        assert context("unchanged",cached=recent["cache"])["unchanged"]
        excerpt = recent["recent"][0]["fact"]
        results["lengths"] = dict(fact=len(fact),excerpt=len(excerpt))

        def report(source):
            return f.memory(event="b",observer="other",fact="The parcel arrived empty.",certainty="reported",
                            source="witness",from_observer="witness",from_event="a",
                            transmission=dict(mode="faithful_paraphrase",opportunity="meeting",source_fact=source))
        before = list(f.db.iterdump())
        try:
            submit("transmit",report(excerpt))
        except ValueError as e:
            assert "unrelated source fact" in str(e) and before==list(f.db.iterdump())
            results["excerpt_rejection"] = str(e)
        else:
            raise AssertionError("expected an incomplete source to be rejected")
        source = context("full",event="a")["memory"]["fact"]
        assert source==fact
        submit("transmit",report(source))
        f.restore()
        assert social.dm_context(f.db,dict(observer="other",event="b"))["memory"]["transmission"]["source_fact"]==fact
        assert not social.relationships(f.db,"pc")["observations"]
        results["player_relationship_observations"] = 0
    with scenario() as f:
        f.make("npc")
        f.offer(modifier=100)
        query = f.trade()
        quote = commerce.market_quote(f.db,query)
        results["trade_quote"] = sizes(query,quote)
        req = dict(id="trade",expected_revision=kernel.state(f.db)["revision"],
                   actions=[dict(op="trade",**query,accepted_copper=quote["settled_copper"],public=True)])
        results["trade_accept"] = sizes(req,kernel.transact(f.db,req))
    return results


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    results = dict(python=platform.python_version(),sqlite=sqlite3.sqlite_version,
                   damage=damage(),ward=ward_comparison(),settlement=settlement(),balance=balance(),usability=usability())
    print(json.dumps(results,sort_keys=True,indent=2))
