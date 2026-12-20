"""Compare native creature sheets with the original archives and replay lifecycle boundaries."""
from collections import Counter
from random import Random
import json
import re

from engine import catalogue_integration, characters, creatures, encounter, host, kernel, scope
from catalogue import sources, write
from fixture import HARM, Session, action, doc, semantic
from run import check
from test_m3 import Faces


def run(lab):
    raw, _, _ = sources(lab)
    authored = {k: v for k, v in raw.items() if k.startswith("creature.")}
    check(len(authored) == 100, "100 source archetypes")
    ledger = {r["id"]: r for r in json.loads((lab.src/"review/m8/ledger.json").read_text()) if r["head"]}
    s = Session(lab, "creatures", events=False, gear=("weapon.dagger",))
    catalogue_integration.import_population(s.db, lab.src/"review/Caldris-Final-Catalogue-Additions-v0.1.zip")
    rows, clauses, identities = [], Counter(), {}
    for index, (key, src) in enumerate(sorted(authored.items())):
        ident = f"archetype.{index}"
        identities[key] = ident
        ref = dict(id=key, version=1)
        s.turn(dict(op="spawn_creature", actor=ident, creature=ref, place=dict(id="a", version=1), name=key), dm=True)
        actor = s.person(ident)
        native = creatures.terms(s.db, actor)
        view = characters.derived(s.db, actor)
        resources = src["resources"]
        check(actor["stats"] == src["attributes"], key + " attributes")
        check(actor["resources"] == dict(hp=resources["hp_max"], sp=resources["sp_max"],
                                         mp=resources["mp_max"] or None), key + " pools")
        for field in ("physical_defense", "magical_resistance"):
            check(view[field] == src[field], key + " " + field)
        for field in ("movement_m", "natural_dr", "living", "attack"):
            check(native[field] == src[field], key + " " + field)
        check(native["reward_xp"] == src["reward_xp_reference"], key + " reward")
        expected_ranks = dict(src["skill_ranks"])
        for part in src["special_abilities_text"].split(";"):
            rank = re.fullmatch(r"(Stealth|Perception|Athletics|Survival|Acrobatics|Unarmed) rank ([0-6])\.?", part.strip())
            if rank:
                expected_ranks[rank[1]] = max(int(rank[2]), expected_ranks.get(rank[1], 0))
        for skill, rank in expected_ranks.items():
            check(encounter.rank(actor, skill) == rank, key + " " + skill)
        mapping = creatures.abilities(creatures.PROGRAMS[key[9:]][0])
        check(sum(n for _, n in mapping) == len(src["special_abilities_text"].split(";")), key + " clauses")
        counts = Counter()
        for code, n in mapping:
            counts[code] += n
        clauses.update(counts)
        rows.append(dict(id=key, ledger=ledger[key]["status"], source_clauses=sum(counts.values()),
                         notes=counts["NOTE"], mapped=sum(n for code, n in counts.items() if code in creatures.MAPPED),
                         blocked=" | ".join(f"{text}: {code}" for text, code in native["blocked"].items()),
                         natural_magic=src["attack"]["resolution"] == "magical_attack"))
    write(lab, "creatures.csv", rows)
    lab.emit("creature coverage", "100 source-backed sheets and each clause accounted for",
             clauses=dict(clauses), ledger=dict(Counter(r["ledger"] for r in rows)),
             natural_magic=sum(r["natural_magic"] for r in rows))
    s.snapshot("creatures-restored")

    declared_work = hasattr(creatures, "HARVEST_TERMS")
    rat = identities["creature.rat"]
    terms = dict(op="creature_reward", actor="hero", creature=rat, amount=1, basis="Synthetic resolution")
    if declared_work:
        terms["challenge"] = "Synthetic cellar encounter"
    s.turn(dict(terms, resolution="defeated"), dm=True, refuse="invalid")
    s.turn(dict(terms, resolution="noncombat"), dm=True)
    request = s.last
    s.snapshot("reward-restored")
    s.turn(retry=request)
    s.turn(dict(terms, resolution="noncombat"), dm=True, refuse="invalid")
    s.turn(dict(terms, actor="seller", amount=authored["creature.rat"]["reward_xp_reference"],
                resolution="noncombat"), dm=True, refuse="invalid")

    if declared_work:
        s.turn(dict(terms, actor="seller", resolution="noncombat", challenge="Same challenge renamed"),
               dm=True, refuse="invalid")
        remainder = authored["creature.rat"]["reward_xp_reference"] - 1
        check(s.turn(dict(terms, actor="seller", amount=remainder, resolution="noncombat"),
                     dm=True)["remaining_ceiling"] == 0, "distribute one shared resolution")

    bear = identities["creature.bear"]
    candidate = authored["creature.bear"]["harvest_candidates"][0]
    gather = dict(op="harvest", actor="hero", creature=bear, material=dict(id=candidate["material_id"], version=1),
                  quantity=dict(count=1), check=dict(attribute="INT", skill="Survival", dc=10), basis="Synthetic work")
    if declared_work:
        gather.update(seconds=60, safe=True, tools=[], feasibility="Intact synthetic hide", risk="None known")
    s.turn(gather, dm=True, refuse="invalid")
    # Fixture setup only. All harvest application, validation and replay use guarded turns.
    remains = s.person(bear)
    remains["life"] = "dead"
    remains["resources"]["hp"] = 0
    encounter.save(s.db, bear, remains)
    s.rng = Faces([1])
    start = kernel.state(s.db)["seconds"]
    first_terms = dict(gather, spoilage=dict(count=1)) if declared_work else gather
    initial = s.turn(first_terms, dm=True)
    check(not initial["harvested"], "failed harvest yields nothing")
    if declared_work:
        check(kernel.state(s.db)["seconds"]-start == 60 and initial["spoiled"] == 1_000_000,
              "declared work elapsed and one unit spoiled")
    failed_attempt = s.last
    s.snapshot("harvest-restored")
    s.turn(retry=failed_attempt)
    s.turn(gather, dm=True, refuse="invalid")
    s.turn(dict(op="travel", actor="seller", route="ab", mode="walk"), dm=True)
    away = s.turn(dict(gather, actor="seller"), dm=True, refuse="invalid")
    check("location" in away, "harvest must reject absence before dice")
    s.turn(dict(op="travel", actor="seller", route="ab", mode="walk"), dm=True)
    too_much = dict(gather, actor="seller", quantity=dict(count=int(candidate["quantity"])+1))
    if declared_work:
        too_much["retry"] = "Separate unworked portion"
    check("ceiling" in s.turn(too_much, dm=True, refuse="invalid"), "source harvest quantity ceiling")
    def probe(key, action, faces=(), dm=False):
        before = semantic(s.db)
        request = dict(id=key, guard=scope.guard(s.db), actions=[action], adjudicate=dm)
        reply = host.turn(s.db, request, Faces(faces))
        if not reply["committed"]:
            check(before == semantic(s.db), key + " refusal changed state")
        outcome = reply["receipt"]["outcomes"][0] if reply["committed"] else reply.get("error")
        return reply["committed"], outcome, request

    accepted, outcome, request = probe("rotate-harvester", dict(first_terms, actor="seller"), [20], dm=True)
    lab.emit("QA-008", "rotating harvesters requires materially distinct work",
             "pass" if not accepted and isinstance(outcome, str) and "already attempted" in outcome else "failure",
             identical_terms=True, observed=outcome, args=request)
    if declared_work:
        valid = dict(gather, actor="seller", retry="Separate unworked portion of the hide")
        now = kernel.state(s.db)["seconds"]
        # Fixture-only deterministic interruption, through the engine's ordinary waiting-decision path.
        s.db.execute("INSERT INTO scheduled VALUES('harvest-alarm',?, 'Synthetic interruption',1,1,0)", (now+15,))
        s.rng = Faces([])
        pending = s.turn(valid, dm=True)
        check(pending["harvested"] is None and pending["remaining_seconds"] == 45, "only 15 seconds worked")
        request = s.last
        s.snapshot("partial-harvest-restored")
        s.turn(retry=request)
        s.turn(dict(op="answer", id="harvest-alarm", choice="Continue the test"))
        s.turn(dict(valid, actor="hero"), dm=True, refuse="invalid")
        s.rng = Faces([20])
        completed = s.turn(valid, dm=True)
        check(completed["harvested"] and completed["elapsed_seconds"] == 45, "resume exact remaining work")
        s.turn(valid, dm=True, refuse="invalid")
        lab.emit("harvest lifecycle", "declared spoilage, feasible changed portion, native interruption and restore",
                 elapsed=completed["elapsed_seconds"], lot=completed["lot"])

    golem = identities["creature.iron_golem"]
    construct = s.person(golem)
    construct["resources"]["hp"] -= 10
    encounter.save(s.db, golem, construct)
    accepted, outcome, request = probe("ordinary-mend", s.cast(target=golem), [3, 3, 3])
    lab.emit("QA-009", "ordinary Mend cannot restore nonliving HP",
             "failure" if s.person(golem)["resources"]["hp"] > construct["resources"]["hp"] else "pass",
             committed=accepted, observed=outcome, args=request)

    def deficit(ident):
        actor = s.person(ident)
        actor["resources"]["hp"] -= 8
        encounter.save(s.db, ident, actor)
        return actor["resources"]["hp"]

    seller_hp = deficit("seller")
    living, outcome, request = probe("living-mend", s.cast(target="seller"), [3])
    lab.emit("living Mend control", "living character regains 3 HP",
             "pass" if living and s.person("seller")["resources"]["hp"] == seller_hp + 3 else "failure",
             observed=outcome, args=request)

    spell = dict(id="radiance.dawn_chorus", version=1)
    s.create("healer", doc(level=4, stats=doc()["stats"] | {"INT": 3}, affinities=["Radiance"]))
    s.turn(dict(op="raise_attribute", actor="healer", attribute="INT", points=2))
    s.rng = Faces([20])
    s.turn(action("study_spell", actor="healer", spell=spell, method="master", source="Synthetic master", seconds=10**6))
    mixed_hp = [deficit(who) for who in (golem, "seller")]
    group = action("cast", actor="healer", spell=spell, vitality=False,
                   requirements=["verbal", "somatic", "authored target and limitations satisfied"],
                   targets=[dict(target=who, distance_m=1, willing=True) for who in (golem, "seller")])
    accepted, outcome, request = probe("mixed-group-recovery", group, [3, 3, 3, 3])
    after = [s.person(who)["resources"]["hp"] for who in (golem, "seller")]
    lab.emit("mixed group recovery", "reject ineligible nonliving recipient without payment or dice",
             "pass" if not accepted and after == mixed_hp else "failure",
             observed=outcome, before_hp=mixed_hp, after_hp=after, args=request)
    s.turn(dict(op="rest", actor="healer", safe=True, seconds=28800))
    group["targets"] = group["targets"][1:]
    living, outcome, request = probe("living-group-recovery", group, [3, 3])
    lab.emit("living group recovery", "living-only group can be healed",
             "pass" if living and s.person("seller")["resources"]["hp"] > after[1] else "failure",
             observed=outcome, args=request)
    rest_before = s.person(golem)["resources"]["hp"]
    accepted, outcome, request = probe("construct-safe-rest", dict(op="rest", actor=golem, safe=True, seconds=28800))
    lab.emit("construct safe rest", "safe rest does not restore nonliving HP",
             "pass" if rest_before == s.person(golem)["resources"]["hp"] else "failure",
             before_hp=rest_before, after_hp=s.person(golem)["resources"]["hp"], observed=outcome, args=request)
    trauma = action("trauma", target=golem, reason="Synthetic impact", category="traumatic",
                    count=0, sides=4, flat=10, harm=dict(HARM, wound="structural", lethal=False))
    before_hp = s.person(golem)["resources"]["hp"]
    accepted, outcome, request = probe("construct-structural", trauma, [20, 20])
    lab.emit("structural damage control", "nonliving target can lose HP to legal physical damage",
             "pass" if accepted and s.person(golem)["resources"]["hp"] < before_hp else "failure",
             observed=outcome, args=request)
    trauma["harm"] = dict(trauma["harm"], wound="hemorrhage")
    accepted, outcome, request = probe("construct-bleeding", trauma, [20, 20])
    lab.emit("anatomy control", "construct cannot acquire biological hemorrhage",
             "pass" if not any(i["type"] == "hemorrhage" for i in s.person(golem).get("injuries", [])) else "failure",
             committed=accepted, observed=outcome, args=request)
    if declared_work:
        eagle = identities["creature.eagle"]
        s.rng = Faces([20, 1])
        s.turn(dict(op="start_battle", actors=[eagle,"hero"], tie_order=[eagle,"hero"], public=True))
        s.turn(action("move", actor=eagle, meters=5, mode="ground"), refuse="invalid")
        s.turn(action("move", actor=eagle, meters=19, mode="flight"), refuse="invalid")
        s.turn(action("move", actor=eagle, meters=9, mode="flight"))
        s.turn(action("move", actor=eagle, meters=3, mode="ground"), refuse="invalid")
        check(s.turn(action("move", actor=eagle, meters=2, mode="ground"))["moved_m"] == 2, "mode conversion")
        s.turn(action("end_battle", actor=eagle, resolution="truce", reason="End movement fixture"))
        lab.emit("creature modes", "authored 18 m flight and 4 m ground, no extra movement from switching")
    blocked = {
        "work opportunity and portions": "No work-opportunity identity or portion selector",
        "harvest collaboration and spoilage": "No declared collaboration or spoilage terms on native harvest",
        "harvest elapsed work and interruption": "Native harvest settles immediately; no work lifecycle",
        "distinct authored challenge": "Reward records no authored challenge identity or declared contribution",
        "mode-specific movement": "Creature battle move accepts distance, without a typed creature mode/speed pair",
        "Shade state": "C-STATE stays blocked; no source-backed transition or default",
        "compatible nonliving repair": "No reviewed iron-golem HP repair program at this pin",
        "native mixed-source event": "No guarded entry point for a single mixed supernatural and mundane event in this fixture",
    }
    if declared_work:
        for name in ("work opportunity and portions", "harvest elapsed work and interruption", "mode-specific movement"):
            blocked.pop(name)
        blocked["harvest collaboration and spoilage"] = "Declared spoilage passes; no general assistance contract"
        blocked["distinct authored challenge"] = "Single recorded identity passes; no separately authored repeat challenge"
    for name, reason in blocked.items():
        lab.emit(name, "approved native acceptance", "blocked", reason=reason)

    wraith = identities["creature.wraith"]
    raw = [dict(type="slashing", raw=8, armor=True, traits=[]), dict(type="fire", raw=5, armor=False, traits=[])]
    before = semantic(s.db)
    s.db.execute("BEGIN")
    try:
        actual = encounter.damage(s.db, wraith, s.person(wraith), raw, "slashing", dict(HARM, wound="structural"),
                                  encounter.Rolls(Random(7)), supernatural=[False, True])
    finally:
        s.db.rollback()
    check(before == semantic(s.db), "component control rolled back")
    lab.emit("mixed source D08", "mundane 8 resists to 4, supernatural fire 5 stays 5",
             "pass" if actual == 9 else "failure", observed=actual, expected_hp_loss=9)
    s.close()
