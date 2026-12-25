"""Render the single-player playtest screen from engine projections."""
from html import escape
import json
from pathlib import Path
from string import Template
from uuid import uuid4

from application.decision import CHECKPOINT, END, CONTINUE

LAYOUT = Template(Path(__file__).with_name("screen.html").read_text())


def render(state, history, result):
    feedback = ""
    if result:
        if result["status"] == "committed":
            message = result.get("narration") or result["narration_error"]
            title = "Turn recorded"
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
    return LAYOUT.substitute(heading=heading, prompt=escape(prompt), controls=controls, clock=f"{hours:02}:{minutes:02}:{seconds:02}",
                             revision=state["revision"], key=uuid4(), feedback=feedback,
                             history="".join(rows) or '<p class="empty">Your first turn will appear here.</p>',
                             mode=escape(state["mode"].capitalize()))
