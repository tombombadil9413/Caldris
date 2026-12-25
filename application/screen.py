"""Render the single-player playtest screen from engine projections."""
from html import escape
import json
from pathlib import Path
from string import Template
from uuid import uuid4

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
    for entry in history:
        outcome = entry["outcomes"][0]
        data = escape(json.dumps(entry, indent=2))
        rows.append(f'<details><summary><span>Wait one minute</span>'
                    f'<small>+{outcome["seconds"]}s · Rev {entry["revision"]}</small></summary>'
                    f'<pre aria-label="Engine receipt">{data}</pre></details>')
    hours, remainder = divmod(state["seconds"], 3600)
    minutes, seconds = divmod(remainder, 60)
    return LAYOUT.substitute(clock=f"{hours:02}:{minutes:02}:{seconds:02}",
                             revision=state["revision"], key=uuid4(), feedback=feedback,
                             history="".join(rows) or '<p class="empty">Your first turn will appear here.</p>',
                             mode=escape(state["mode"].capitalize()))
