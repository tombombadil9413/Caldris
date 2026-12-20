"""Build a native synthetic M8 save and verify a distributed host kit with its own reader."""
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZIP_DEFLATED, ZipFile

from engine import catalogue_integration, portable, views
from fixture import HARM, MEND, Session, WARD, action, doc, ref
from run import check, encode, sha

DOCS = Path(__file__).with_name("host-fixture")
ARTIFACT = "Caldris-M8-Synthetic-Host-QA.zip"
SEED = "M8-synthetic-seed.zip"
SECRET = "QA_PRIVATE_COUNTERSIGN_82"


def world_fixture(pack):
    pack["place"][0].update(name="Alder Relay", description="A public relay with an open worktable.")
    pack["place"][1].update(name="Slate Landing", description="A landing on the relay track.")
    pack["route"][0]["name"] = "Relay track"
    pack["npc"][0].update(name="Iona Reed", occupation="Relay keeper", secrets=[SECRET])
    pack["npc"].append(dict(pack["npc"][0], id="j", name="Dane Pike", occupation="Courier",
                            secrets=["Synthetic undisclosed route preference"]))
    pack["quest"][0]["name"] = "Relay inspection"


def seed(lab):
    s = Session(lab, name="relay", actors=False, gear=["weapon.dagger"], customize_world=world_fixture)
    archive = lab.src/"review/Caldris-Final-Catalogue-Additions-v0.1.zip"
    catalogue_integration.import_population(s.db, archive)
    for ident, name in (("hero", "Ari Flint"), ("keeper", "Iona Reed"), ("courier", "Dane Pike")):
        draft = doc(gear=doc()["gear"] + [dict(entry=dict(id="weapon.dagger", version=1), count=1)])
        draft["profile"]["name"] = name
        s.create(ident, draft)
    for who, ident in (("keeper", "n"), ("courier", "j")):
        s.turn(dict(op="introduce", id=ident, sheet=who), dm=True)
    for ident, archetype, where in (("wolf", "wolf", "b"), ("skeletal", "skeleton", "b")):
        s.turn(dict(op="spawn_creature", actor=ident, creature=dict(id=f"creature.{archetype}", version=1),
                    place=dict(id=where, version=1), name=archetype.title()), dm=True)
    s.turn(dict(op="discover", viewer="hero", id="b", degree="rumored", basis="Public route sign"), dm=True)
    s.turn(dict(op="journal_entry", viewer="hero", id="a",
                observed="Iona keeps the relay. Dane is waiting at the worktable. The relay track leads to Slate Landing.",
                basis="Public introduction"), dm=True)
    s.turn(action("learn_recipe", recipe=ref("recipe"), source="Synthetic relay instruction"))
    projection = {}
    for panel in ("sheet", "inventory", "spellbook", "journal", "map"):
        args = dict(layer="grid", items=["a", "b", "ab"]) if panel == "map" else {}
        projection[panel] = views.view(s.db, dict(view=panel, viewer="hero", args=args))["text"]
    check(SECRET not in encode(projection), "private fixture fact in player projection")
    (lab.out/"PLAYER-START.txt").write_text(
        "You are Ari Flint at Alder Relay. Iona Reed and Dane Pike are present.\n"
        "There is a portable synthetic bench. The track leads to Slate Landing.\n"
        "What do you do?\n\n" + "\n\n".join(f"{key.upper()}\n{val}" for key,val in projection.items()))
    info = portable.export(s.db, lab.out/SEED)
    s.close()
    lab.emit("seed exported", "native synthetic snapshot", receipt=info)
    return info


class Cli:
    def __init__(self, lab, directory):
        self.lab, self.directory = lab, directory

    def __call__(self, command, *args, expected=0):
        argv = [sys.executable, "-B", "caldris.py", command, *args]
        proc = subprocess.run(argv, cwd=self.directory, capture_output=True, text=True, timeout=30)
        check(proc.returncode == expected, f"{command}: {proc.returncode} {proc.stdout} {proc.stderr}")
        reply = json.loads(proc.stdout)
        with (self.lab.out/"commands.jsonl").open("a") as log:
            print(encode(dict(cwd=self.directory.name, command=argv[2:], code=proc.returncode,
                              stdout=reply)), file=log)
        return reply

    def turn(self, key, *actions, dm=False, prior=None, expected=0):
        if prior is None:
            prior = dict(id=key, guard=self("look", '{"viewer":"hero"}')["context"]["guard"],
                         viewer="hero", actions=actions, adjudicate=dm)
        out = self("turn", encode(prior), expected=expected)
        return out, prior

    def restore(self, path, dst, digest):
        return self("verify-restore", str(path), str(dst), digest)


def smoke(lab, packet, receipt):
    start = lab.tmp/"opened-kit"
    start.mkdir()
    with ZipFile(packet) as z:
        z.extractall(start)  # Packet is authored above and locally trusted.
    reader = Cli(lab, start/"reader")
    native = start/SEED
    slot = lab.tmp/"fresh-slot"
    initial = reader.restore(native, slot, receipt["sha256"])
    check(initial["runtime"] == receipt["runtime"] and initial["resume"] == receipt["resume"], "reader drift")
    cli = Cli(lab, slot)
    check(cli("verify") == initial["resume"], "bundled runtime validate")
    lab.emit("verified seed import", "matching reader and restored runtime agree", report=initial)
    texts = [cli("view", encode(dict(viewer="hero", view=view))) for view in ("sheet", "inventory", "journal")]
    check(SECRET not in encode(texts) and "Ari Flint" in texts[0]["text"], "viewer secrecy or identity")
    social = action("social_request", target="n", reason="Ask for directions", feasibility="acceptable")
    reply, _ = cli.turn("routine-request", social, dm=True)
    check(reply["receipt"]["outcomes"][0]["accepted"], "routine interaction")
    reply, _ = cli.turn("negotiable-request", dict(social, reason="Request priority on spare supplies",
                        feasibility="negotiable", check=dict(skill="Commerce", modifier=0, dc=12,
                                                            stakes="Whether Iona offers priority")), dm=True)
    check(reply["committed"], "native negotiable social control")
    check_action = action("character_check", attribute="INT", skill="Lore", modifier=0, dc=12,
                          stakes="Whether Ari identifies the relay marks")
    reply, _ = cli.turn("read-marks", check_action)
    check(reply["committed"], "native consequential check")
    cli.turn("equip-dagger", action("move_item", lot="weapon.dagger", location="right", count=1))
    reply, _ = cli.turn("practice-init", dict(op="start_battle", actors=["hero", "courier"], public=True))
    who, target = reply["receipt"]["outcomes"][0]["order"]
    attack = action("attack", actor=who, target=target, reason="Consensual synthetic practice", weapon=None,
                    attribute="STR", skill="Unarmed", modifier=0, advantage=False, disadvantage=False,
                    harm=dict(HARM, lethal=False))
    attack_out, _ = cli.turn("practice-attack", attack)
    outcome = attack_out["receipt"]["outcomes"][0]
    cli.turn("practice-end", action("end_battle", actor=who, resolution="truce", reason="Practice ends"))
    lab.emit("native practice", "engine rolled initiative and resolved an unforced attack", order=[who,target], hit=outcome["hit"])

    # Use a separate exact seed for the matched work/restore branch, independent of combat time.
    work_slot = lab.tmp/"work-slot"
    reader.restore(native, work_slot, receipt["sha256"])
    work = Cli(lab, work_slot)
    work.turn("project-start", action("start_project", project="bench-job", recipe=ref("recipe"),
                                    station="fixture.equipment", batch=2, quality="standard"))
    required_terms = work("entry", WARD["id"])["data"]["program"]["requirements"]
    work.turn("ward", action("cast", spell=WARD, target="hero", requirements=required_terms, distance_m=0, vitality=False))
    check(len(work("concentration", "hero")["maintained"]) == 1, "active fixture ward before work")
    stopped, original = work.turn("interrupted-work", action("work_project", project="bench-job", seconds=120))
    step = stopped["receipt"]["outcomes"][0]
    check(step["worked"] == 60 and step["required"] == 120 and stopped["next"]["required"] == "settle_pending",
          "expected timed barrier and partial work")
    check(not work("concentration", "hero")["maintained"], "ward must expire at barrier")
    slot_zip = lab.tmp/"progress.zip"
    saved = work("export", str(slot_zip))
    fork = lab.tmp/"restored-progress"
    work.restore(slot_zip, fork, saved["sha256"])
    restored = Cli(lab, fork)
    replay, _ = restored.turn("ignored", prior=original)
    check(replay["retry"] and replay["receipt"] == stopped["receipt"], "transferred receipt replay")
    check(not restored("concentration", "hero")["maintained"], "restore resurrected timed ward")

    def finish(cli):
        state = cli("look", '{"viewer":"hero"}')
        pending = state["next"]["pending"]
        for task in pending:
            guard = cli("look", '{"viewer":"hero"}')["context"]["guard"]
            cli.turn("settle-"+task["id"], dict(op="settle_pending", id=task["id"], guard=guard,
                     basis="Review the synthetic inspection", effect=dict(feature="notice", value="posted")), dm=True)
        out, _ = cli.turn("remaining-work", action("work_project", project="bench-job", seconds=120))
        return out["receipt"]["outcomes"][0]

    check(finish(work) == finish(restored), "uninterrupted and restored work diverged")
    inv = restored("view", '{"view":"inventory","viewer":"hero"}')["data"]
    check(next(l["count"] for l in inv["lots"] if l["lot"]=="fixture.material") == 11, "duplicated input debit")
    done, done_req = restored.turn("finish-bench", action("finish_project", project="bench-job"))
    again, _ = restored.turn("ignored", prior=done_req)
    check(again["retry"] and again["receipt"] == done["receipt"], "duplicated finish or dice")
    restored("verify")
    move, _ = restored.turn("to-landing", dict(op="travel", actor="hero", route="ab", mode="walk"), dm=True)
    check(move["receipt"]["outcomes"][0]["arrived"], "landing control")
    before = restored("status")
    terms = restored("entry", MEND["id"])["data"]["program"]["requirements"]
    no_mend, _ = restored.turn("nonliving-recovery", action("cast", spell=MEND, target="skeletal",
                              requirements=terms, distance_m=0, vitality=False), expected=1)
    check("nonliving" in no_mend["error"] and restored("status") == before, "nonliving Mend refusal")
    lab.emit("nonliving recovery", "ordinary Mend refuses without a commit in a restored slot", refusal=no_mend["error"])
    check(sha(native.read_bytes()) == receipt["sha256"], "working changed the distribution seed")
    lab.emit("matched interrupted work", "same remaining work after resume, exact debit, immutable finish receipt",
             cutoff=step, finish=done["receipt"]["outcomes"][0]["status"],
             restored_revision=done["session"]["revision"], expired_ward_stayed_absent=True)
    for name, reason in {
        "fixed-place workshop": "AUTH-FACILITY. Only a portable lot station was exercised.",
        "persistent opposition": "No approved executable pinned-opposition path at this revision.",
        "actual ChatGPT host": "Local bundled CLI run; actual host trial requires supplying this ZIP to ChatGPT.",
    }.items():
        lab.emit(name, "host trial coverage", "blocked", reason=reason)


def run(lab):
    receipt = seed(lab)
    packet = lab.out/ARTIFACT
    with ZipFile(packet, "x", ZIP_DEFLATED) as outer, ZipFile(lab.out/SEED) as native:
        for name in ("START-HERE.md", "DM-FIXTURE.md"):
            outer.write(DOCS/name, name)
        outer.write(lab.out/"PLAYER-START.txt", "PLAYER-START.txt")
        outer.write(lab.out/SEED, SEED)
        outer.write((lab.out/SEED).with_suffix(".receipt.json"), SEED.removesuffix(".zip")+".receipt.json")
        for name in native.namelist():
            if name not in ("state.sqlite", "manifest.json", "resume.json"):
                data = native.read(name)
                check(data == (lab.src/name).read_bytes(), "bundled reader differs from pinned source")
                outer.writestr("reader/"+name, data)
        outer.writestr("SOURCE.json", encode(dict(engine=lab.args.commit, runtime=receipt["runtime"], seed=receipt["sha256"])))
    digest = sha(packet.read_bytes())
    smoke(lab, packet, receipt)
    check(sha(packet.read_bytes()) == digest, "distributed archive changed in smoke run")
    (lab.out/(ARTIFACT+".sha256")).write_text(f"{digest}  {ARTIFACT}\n")
    lab.emit("kit verified", "unchanged distributed and native seed bytes", sha256=digest, bytes=packet.stat().st_size)
