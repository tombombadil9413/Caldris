"""The CAI-03 opening, using the frozen private launch kit and existing routes."""
from contextlib import closing
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from engine import atlas, characters, host, kernel, portable, scope, world

KIT = Path(__file__).resolve().parents[1] / "handover/playable-kit/Caldris-Beta-0.1-Private-Launch.zip"
KIT_SHA = "87541997705668958d84da8f21561f0ec4467b752ce5870737daeb4068b7ac65"
CONFIRM = "Confirm character"
ROADS = {
    "place.varrow": {"Walk into the market square": "route.varrow.approach"},
    "place.varrow.square": {
        "Visit the Guild Hall": "route.varrow.square--guildhall",
        "Visit Oriel’s Scroll Shop": "route.varrow.square--oriel",
    },
}


def kit():
    data = KIT.read_bytes()
    if sha256(data).hexdigest() != KIT_SHA:
        raise ValueError("Launch kit does not match its handover digest")
    return ZipFile(BytesIO(data))


@lru_cache(maxsize=1)
def launch():
    with kit() as archive:
        return json.loads(archive.read(KIT.stem + "/world/launch-edition-1.json"))


def initialize(save):
    with TemporaryDirectory(dir=Path(save).resolve().parent) as tmp, kit() as archive:
        folder = Path(tmp)
        baseline = folder / "baseline.zip"
        baseline.write_bytes(archive.read(KIT.stem + "/world/staging-edition-1.zip"))
        receipt = json.loads(archive.read(KIT.stem + "/world/staging-edition-1.receipt.json"))
        portable.verified_restore(baseline, folder / "restored", receipt)
        with closing(kernel.connect(folder / "restored/state.sqlite")) as db:
            world.branch(db, save)


def porter(name):
    def ref(ident):
        return dict(id=ident, version=1)

    return dict(profile=dict(name=name, age=25, gender="unspecified", appearance="Lean, short dark hair",
                             culture="Varrow", upbringing="Raised near the docks", status="Commoner",
                             background="Dock worker", education="Basic letters", occupation="Porter",
                             history="Has always lived in town", ambitions="See more of the world",
                             circumstances="Looking for work"),
                origin=ref("origin.varrow-town"), place=ref("place.varrow"), ancestry=ref("ancestry.human"),
                ancestry_choices={"attribute": "AGI", "skill": "Stealth"}, relationships=[], level=1,
                stats=dict(STR=0, AGI=2, VIT=1, INT=1, SPI=0, CHA=-2), aptitude="Kindled",
                affinities=["Storm", "Umbra"], skill_ranks={"Stealth": 2, "Bladed Weapons": 2,
                "Athletics": 1, "Persuasion": 1}, spells=[ref("storm.spark"), ref("umbra.veil")],
                perks=[], gear=[])


def project(db, language=False, evening=False):
    if not kernel.active(db):
        statement = scope.activation_statement(db, launch())["statement"]
        return dict(stage="activate", statement=statement,
                    consent="activate/" + sha256(statement.encode()).hexdigest())
    if db.execute("SELECT 1 FROM actor WHERE id='pc'").fetchone():
        pc = characters.load(db, "pc")
        place = world.item(db, pc["place"]["id"], "place")
        blocked = host.next_step(db)["required"] is not None or atlas.presence(db, "pc")["kind"] != "place"
        roads = ROADS.get(place["id"], {})
        if language and place["id"] in ("place.varrow.guildhall", "place.varrow.oriel"):
            from application.language import SQUARE
            road = "route.varrow.square--" + place["id"].rsplit(".", 1)[1]
            roads = {SQUARE: road}
        if language and evening and not blocked:
            roads = dict(roads)
            for route, dest in db.execute("""SELECT route, destination FROM exits WHERE viewer='pc'
                                             AND origin=? AND route GLOB 'route.explore.*'""", (place["id"],)):
                if atlas.accessible(db, route) and atlas.accessible(db, dest) and atlas.fact(db, "pc", dest, "name"):
                    title = world.item(db, dest, "place")["name"]
                    roads["Walk to " + title] = route
        scene = dict(stage="play", language=language, name=pc["profile"]["name"], occupation=pc["profile"]["occupation"], place=place["name"], place_id=place["id"],
                    description=place["description"], blocked=blocked,
                    roads={} if blocked else roads)
        if evening:
            from application.evening import project as case
            scene["case"] = case(db, place["id"], blocked)
        return scene
    if db.execute("SELECT 1 FROM creator_draft WHERE id='pc'").fetchone():
        draft = characters.draft_view(db, "pc")
        return dict(stage="review", name=draft["document"]["profile"]["name"],
                    confirmable=draft["confirmable"], draft_revision=draft["draft_revision"],
                    character=draft["document"])
    return dict(stage="name")


def actions(intent, state):
    stage = state["stage"]
    if stage in ("name", "review") and intent.startswith("name/"):
        name = intent[5:].strip()
        if name.isprintable() and 0 < len(name) <= 40:
            return [dict(op="edit_draft", actor="pc", changes=porter(name))]
    if stage == "review" and state["confirmable"] and intent == CONFIRM:
        return [dict(op="confirm_draft", actor="pc", draft_revision=state["draft_revision"], confirm=True)]
    if stage == "play" and intent in state["roads"]:
        return [dict(op="travel", actor="pc", route=state["roads"][intent], mode="walk")]
    return []


def activation_envelope(intent, state, guard):
    opening = state["opening"]
    if opening["stage"] == "activate" and intent == opening["consent"]:
        action = dict(op="activate_campaign", edition=launch()["edition"], launch=launch(),
                      save_uid=state["save_uid"], authorization=dict(by="player", statement=opening["statement"]))
        return dict(id=kernel.ACTIVATION, guard=guard, actions=[action], adjudicate=True)


def action_title(action):
    if action["op"] == "extend_site":
        return "Explore toward " + action["place"]["name"]
    if action["op"] == "journal_entry":
        return action["basis"]
    if action["op"] == "edit_draft":
        return "Drafted " + action["changes"]["profile"]["name"]
    if action["op"] == "confirm_draft":
        return "Confirmed character"
    for roads in ROADS.values():
        for title, route in roads.items():
            if action.get("route") == route:
                return title
    return action.get("choice", "Wait one minute")
