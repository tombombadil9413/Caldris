"""Player-facing reference data read from the same snapshot as the scene."""
from contextlib import closing
from decimal import Decimal
import sqlite3

from engine import characters, equipment, kernel, quantities, world
from application import language, scene_actions
from application.decision import narration


def compact_number(value):
    return format(Decimal(value).normalize(), "f")


def character(db, scene):
    sheet = characters.sheet(db, "pc")
    gear = []
    for line in sheet["gear"]:
        location = equipment.where(line)
        quantity = compact_number(Decimal(quantities.amount(line)) / quantities.SCALE)
        gear.append((equipment.title(db, line), f"{quantity} · {location}", location in equipment.WORN | equipment.HAND))
    spells = []
    for spell in sheet["spellbook"]:
        entry = kernel.lookup(db, **spell["entry"])
        spells.append((entry["name"], spell["mastery"]))
    destinations = []
    if sheet["place"] and "case" in scene and not scene["blocked"]:
        destinations = list(scene_actions.walking_routes(db, scene))
    elif sheet["place"]:
        for route in scene["roads"].values():
            edge = db.execute("SELECT destination FROM edge WHERE origin=? AND route=?",
                              (sheet["place"]["id"], route)).fetchone()
            if edge:
                destinations.append(world.item(db, edge[0], "place")["name"])
    stats = []
    for key in ("hp", "mp", "sp"):
        value, limit = sheet["resources"][key], sheet["maxima"][key]
        stats.append("—" if value is None else f"{value}/{limit}")
    stats.extend([compact_number(Decimal(sheet["copper"]) / 10000), str(sheet["xp"])])
    return dict(stats=stats, name=sheet["profile"]["name"], level=sheet["level"], aptitude=sheet["aptitude"],
                attributes=sheet["effective"], skills={k: v["rank_range"][0] for k,v in sheet["skills"].items()},
                gear=gear, spells=spells, destinations=destinations,
                conditions=[c["kind"] for c in sheet["conditions"]])


def transcript(journal, campaign, history, observations):
    """Pair only committed receipts with their exact player request."""
    intents = {}
    prose = {}
    if history and journal.exists():
        keys = [entry["id"].removeprefix("cai-") for _, entry in history]
        marks = ",".join("?" for _ in keys)
        with closing(sqlite3.connect(journal.as_uri() + "?mode=ro", uri=True)) as log:
            intents = dict(log.execute(f"SELECT id,intent FROM request WHERE campaign=? AND id IN ({marks})",
                                       (campaign, *keys)))
            if log.execute("SELECT 1 FROM sqlite_schema WHERE name='prose'").fetchone():
                prose = dict(log.execute(f"SELECT id,line FROM prose WHERE campaign=? AND id IN ({marks})",
                                         (campaign, *keys)))
    turns = []
    for title, entry in reversed(history):
        ident = entry["id"]
        intent = intents.get(ident.removeprefix("cai-"), title)
        if "/leg-" in ident and ident.removeprefix("cai-") not in intents:
            intent = "Continue the walk"
        if intent.startswith("name/"):
            intent = "Choose the name " + intent[5:]
        message = narration(entry)[1]
        if ident in observations:
            message = observations[ident] + (" " + message if len(entry["outcomes"]) == 2 and
                                              "met_dc" in entry["outcomes"][1] else "")
        turns.append((intent.removeprefix(language.TEXT_PREFIX), prose.get(ident.removeprefix("cai-"), message), entry))
    return turns
