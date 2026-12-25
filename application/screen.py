"""Render the single-player playtest screen from engine projections."""
from html import escape
import json
from pathlib import Path
from string import Template
from uuid import uuid4

from application import opening
from application.decision import CHECKPOINT, END, CONTINUE

LAYOUT = Template(Path(__file__).with_name("screen.html").read_text())


def button(intent, label=None):
    return f'<button class="choice" name="intent" value="{escape(intent)}">{escape(label or intent)}</button>'


def name_control(value=""):
    return (f'<label for="pc-name">Character name</label><input id="pc-name" name="name" '
            f'maxlength="40" required value="{escape(value)}"><button>Review character</button>')


def opening_panel(scene, revision):
    stage = scene["stage"]
    if stage == "activate":
        controls = (f'<p class="statement">{escape(scene["statement"])}</p>'
                    + button(scene["consent"], "Activate this playtest save"))
        return "Begin in Varrow", "Start a separate campaign as a dock porter in the royal capital on the Elm.", controls, ""
    if stage == "name":
        return ("Name your character", "Play the Varrow dock porter. You’ll review the starting character before entering town.",
                name_control(), "")
    if stage == "review":
        doc = scene["character"]
        summary = [doc["profile"]["appearance"], "Human · " + doc["aptitude"] + " · " + " and ".join(doc["affinities"]),
                   doc["profile"]["upbringing"] + ". " + doc["profile"]["circumstances"] + ".",
                   "Skills: " + ", ".join(f"{skill} {rank}" for skill, rank in doc["skill_ranks"].items()),
                   "Attributes: " + ", ".join(f"{attr} {val:+d}" for attr, val in doc["stats"].items()),
                   "Starting kit: no gear",
                   "Starting spells: " + ", ".join(spell["id"] for spell in doc["spells"])]
        controls = '<ul class="draft">' + "".join(f"<li>{escape(line)}</li>" for line in summary) + "</ul>"
        controls += button(opening.CONFIRM) if scene["confirmable"] else "<p>The engine refused this build.</p>"
        rename = (f'<details><summary>Change name</summary><form method="post" action="/">'
                  f'<input type=hidden name=id value="{uuid4()}"><input type=hidden name=revision value="{revision}">'
                  + name_control(scene["name"]) + '</form></details>')
        return scene["name"], "Level 1 dock porter from Varrow", controls, rename
    choices = [*scene.get("case", {}).get("choices", []), *scene["roads"]]
    controls = "".join(button(choice) for choice in choices)
    if scene["blocked"]:
        controls = "<p>Your journey is paused at an engine decision outside this opening.</p>"
    elif not controls:
        controls = "<p>This is the end of the opening playtest. Your location is saved.</p>"
    heading = scene["place"]
    prompt = f'{scene["name"]} · {scene["occupation"]}. {scene["description"]}'
    if scene.get("language") and choices:
        quick = controls
        controls = ('<label for="instruction">What do you do?</label>'
                    '<input id="instruction" name="instruction" placeholder="Describe your next action" '
                    'maxlength="480" required><button>Send action</button>')
        if scene.get("hosted_model"):
            controls += f'<small>{escape(scene["hosted_model"])}</small>'
        secondary = (f'<form method="post" action="/"><p class="alternatives">Or choose an action</p>'
                     f'<input type=hidden name=id value="{uuid4()}">'
                     f'<input type=hidden name=revision value="{revision}">{quick}</form>')
        return heading, prompt, controls, secondary
    return heading, prompt, controls, ""


def render(state, history, result, *, recovery_panel="", backup_link=""):
    feedback = ""
    if result:
        if result["status"] == "committed":
            message = result.get("narration") or result["narration_error"]
            title = "Turn recorded"
        elif result["status"] == "clarify":
            title, message = "Choose an action", result["error"]
        else:
            title, message = "Action declined", result["error"]
        feedback = f'<aside role="status"><b>{title}</b> · {escape(message)}</aside>'
    rows = []
    for title, entry in history:
        clock = entry["outcomes"][-1].get("seconds")
        time_label = f"Clock {clock}s · " if clock is not None else ""
        data = escape(json.dumps(entry, indent=2))
        rows.append(f'<details><summary><span>{escape(title)}</span>'
                    f'<small>{time_label}Rev {entry["revision"]}</small></summary>'
                    f'<pre aria-label="Engine receipt">{data}</pre></details>')
    hours, remainder = divmod(state["seconds"], 3600)
    minutes, seconds = divmod(remainder, 60)
    heading = "Your turn"
    prompt = "Take a turn to wait one minute."
    controls = ('<label for="intent">Action</label><input id="intent" name="intent" '
                'value="Wait one minute" required maxlength="500"><button>Take turn &nbsp;→</button>')
    if state["waiting"]:
        heading = "Your decision"
        prompt = state["next"].get("prompt", "A decision is pending.")
        controls = '<p>This decision is outside this playtest.</p>'
        if state["next"]["required"] == "answer" and state["waiting"] == CHECKPOINT:
            controls = "".join(f'<button name="intent" value="{choice}">{choice}</button>'
                               for choice in (END, CONTINUE))
    journal_title, secondary = "Campaign journal", ""
    if "opening" in state:
        journal_title = "The Hollow Throne"
        heading, prompt, controls, secondary = opening_panel(state["opening"], state["revision"])
    chapter, notes = "", ""
    case = state.get("opening", {}).get("case")
    if case:
        recent = case["notes"][-1:]
        last = "".join(f'<blockquote>{escape(note)}</blockquote>' for note in recent)
        chapter = f'<section class="case"><h3>{escape(case["name"])}</h3>{last}<p>{escape(case["lead"])}</p></section>'
        if case["notes"]:
            items = "".join(f"<li>{escape(note)}</li>" for note in case["notes"])
            notes = f'<details class="case-notes"><summary>Case notes ({len(case["notes"])})</summary><ol>{items}</ol></details>'
    return LAYOUT.substitute(recovery_panel=recovery_panel, backup_link=backup_link, chapter=chapter, notes=notes, journal_title=journal_title, secondary=secondary, heading=escape(heading), prompt=escape(prompt), controls=controls, clock=f"{hours:02}:{minutes:02}:{seconds:02}",
                             revision=state["revision"], key=uuid4(), feedback=feedback,
                             history="".join(rows) or '<p class="empty">Your first turn will appear here.</p>',
                             mode=escape(state["mode"].capitalize()))
