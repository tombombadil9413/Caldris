"""Compare native creature sheets with the original archives and replay lifecycle boundaries."""
from collections import Counter
from random import Random
import json
import re

from engine import catalogue_integration, characters, creatures, encounter, host, kernel, scope
from catalogue import sources, write
from fixture import HARM, Session, semantic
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

    rat = identities["creature.rat"]
    terms = dict(op="creature_reward", actor="hero", creature=rat, amount=1, basis="Synthetic resolution")
    s.turn(dict(terms, resolution="defeated"), dm=True, refuse="invalid")
    s.turn(dict(terms, resolution="noncombat"), dm=True)
    request = s.last
    s.snapshot("reward-restored")
    s.turn(retry=request)
    s.turn(dict(terms, resolution="noncombat"), dm=True, refuse="invalid")
    s.turn(dict(terms, actor="seller", amount=authored["creature.rat"]["reward_xp_reference"],
                resolution="noncombat"), dm=True, refuse="invalid")

    bear = identities["creature.bear"]
    candidate = authored["creature.bear"]["harvest_candidates"][0]
    gather = dict(op="harvest", actor="hero", creature=bear, material=dict(id=candidate["material_id"], version=1),
                  quantity=dict(count=1), check=dict(attribute="INT", skill="Survival", dc=10), basis="Synthetic work")
    s.turn(gather, dm=True, refuse="invalid")
    # Fixture setup only. All harvest application, validation and replay use guarded turns.
    remains = s.person(bear)
    remains["life"] = "dead"
    remains["resources"]["hp"] = 0
    encounter.save(s.db, bear, remains)
    s.rng = Faces([1])
    check(not s.turn(gather, dm=True)["harvested"], "failed harvest yields nothing")
    s.snapshot("harvest-restored")
    s.turn(gather, dm=True, refuse="invalid")
    def probe(key, action, faces=(), dm=False):
        before = semantic(s.db)
        request = dict(id=key, guard=scope.guard(s.db), actions=[action], adjudicate=dm)
        reply = host.turn(s.db, request, Faces(faces))
        if not reply["committed"]:
            check(before == semantic(s.db), key + " refusal changed state")
        outcome = reply["receipt"]["outcomes"][0] if reply["committed"] else reply.get("error")
        return reply["committed"], outcome

    accepted, outcome = probe("rotate-harvester", dict(gather, actor="seller"), [20], dm=True)
    lab.emit("R-M8-08 harvest", "rotating harvesters requires materially distinct work",
             "failure" if accepted else "pass", identical_terms=True, observed=outcome)

    golem = identities["creature.iron_golem"]
    construct = s.person(golem)
    construct["resources"]["hp"] -= 10
    encounter.save(s.db, golem, construct)
    accepted, outcome = probe("ordinary-mend", s.cast(target=golem), [3, 3, 3])
    lab.emit("R-M8-08 ordinary Mend", "ordinary Mend cannot restore nonliving HP",
             "failure" if s.person(golem)["resources"]["hp"] > construct["resources"]["hp"] else "pass",
             committed=accepted, observed=outcome)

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
