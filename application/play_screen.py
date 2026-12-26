"""Mobile chat layout for Hollow Throne campaigns."""
from html import escape
import json
from pathlib import Path
from string import Template
from uuid import uuid4

ROOT = Path(__file__).parent
LAYOUT = Template((ROOT / "play.html").read_text())
STYLE = (ROOT / "play.css").read_text()
SCRIPT = (ROOT / "play.js").read_text()
SCENE_ART = {
    "place.varrow": "/art/varrow.webp",
    "place.varrow.square": "/art/square.webp",
    "place.varrow.guildhall": "/art/guildhall.webp",
    "place.varrow.oriel": "/art/oriel.webp",
}

TABS = (
    ("character", "Character Sheet", "Character", "M9 7a3 3 0 1 0 6 0 3 3 0 1 0-6 0 M5 21v-2a7 7 0 0 1 14 0v2z"),
    ("gear", "Equipped Gear", "Gear", "M12 3l8 3v6q0 6-8 10-8-4-8-10V6z M12 7v10"),
    ("inventory", "Inventory", "Inventory", "M6 9h12l2 12H4z M9 9V6a3 3 0 0 1 6 0v3 M8 15h8"),
    ("spells", "Spellbook", "Spells", "M2 5q5-2 10 1 5-3 10-1v14q-5-2-10 1-5-3-10-1z M12 6v14"),
    ("journal", "Journal (Quests)", "Journal", "M6 3h13v18H6z M4 7h4 M4 12h4 M4 17h4 M10 8h6 M10 12h5"),
    ("maps", "Maps", "Maps", "M2 6l7-3 6 3 7-3v15l-7 3-6-3-7 3z M9 3v15 M15 6v15"),
)


def pairs(entries, empty):
    if not entries:
        return f"<p>{empty}</p>"
    return '<dl class="entries">' + "".join(
        f"<div><dt>{escape(str(k))}</dt><dd>{escape(str(v))}</dd></div>" for k,v in entries) + "</dl>"


def panels(state, backup):
    scene = state["opening"]
    sheet = state.get("character_view")
    contents = {}
    if sheet:
        contents["character"] = (f'<h3>{escape(sheet["name"])}</h3><p>Level {sheet["level"]} · {escape(sheet["aptitude"])}</p>'
                                 + pairs(sheet["attributes"].items(), "") + "<h3>Skills</h3>"
                                 + pairs(sheet["skills"].items(), "No recorded skills.")
                                 + "<h3>Conditions</h3><p>" + escape(", ".join(sheet["conditions"]) or "None recorded.") + "</p>")
        contents["gear"] = pairs([(k,v) for k,v,worn in sheet["gear"] if worn], "Nothing equipped.")
        contents["inventory"] = pairs([(k,v) for k,v,_ in sheet["gear"]], "Your inventory is empty.")
        contents["spells"] = pairs(sheet["spells"], "No spells learned.")
        paths = "".join(f'<p>↳ {escape(place)}</p>' for place in sheet["destinations"])
        contents["maps"] = (f'<p class="eyebrow">Current location</p><h3>{escape(scene["place"])}</h3>'
                            f'<p>{escape(scene["description"])}</p>'
                            + (f'<div class="routes">{paths}</div>' if paths else '<p>No available routes here.</p>'))
    case = scene.get("case")
    journal = "<p>No quests recorded.</p>"
    if case:
        journal = f'<h3>{escape(case["name"])}</h3><p>{escape(case["lead"])}</p><h3>Case notes</h3>'
        journal += ("<ol>" + "".join(f"<li>{escape(n)}</li>" for n in case["notes"]) + "</ol>"
                    if case["notes"] else "<p>No notes recorded yet.</p>")
    minutes, seconds = divmod(state["seconds"], 60)
    hours, minutes = divmod(minutes, 60)
    journal += "<h3>Campaign record</h3>" + pairs([
        ("Campaign time", f"{hours:02}:{minutes:02}:{seconds:02}"),
        ("Revision", state["revision"]), ("Save mode", state["mode"].capitalize()),
    ], "")
    resident = state.get("resident")
    if resident:
        journal = (f'<img class="resident-portrait" alt="Portrait of {escape(resident["name"])}" '
                   f'src="/portrait/{resident["portrait"]}.png"><h3>{escape(resident["name"])}</h3>'
                   + pairs([("Trade", resident["occupation"]), ("Age", resident["age"]), ("Health", resident["health"]),
                            ("Purse", f'{resident["purse"]} copper')], "")
                   + f'<p>{escape(resident["work"])}</p>' + "".join(f'<p>{escape(m)}</p>' for m in resident["memories"])
                   + journal)
    contents["journal"] = journal + backup
    buttons, drawers = [], []
    for key,title,short,path in TABS:
        buttons.append(f'<button type="button" data-tab="{key}" aria-label="{title}" aria-controls="panel-{key}" '
                       f'aria-expanded="false"><svg aria-hidden="true" viewBox="0 0 24 24"><path d="{path}"/></svg>'
                       f'<span class="full">{title}</span><span class="short">{short}</span></button>')
        body = contents.get(key, "<p>Available after character confirmation.</p>")
        drawers.append(f'<section class="drawer" id="panel-{key}" aria-labelledby="title-{key}" hidden>'
                       f'<header><h2 id="title-{key}">{title}</h2><button aria-label="Close panel" type="button">×</button>'
                       f'</header>{body}</section>')
    return "".join(buttons), "".join(drawers)


def render(state, result, heading, prompt, controls, secondary, recovery, backup):
    scene = state["opening"]
    tabs, drawers = panels(state, backup)
    chat = []
    for action, message, receipt in state.get("chat", []):
        if (result and not result.get("receipts") and result.get("receipt") == receipt
                and result.get("narration") and not receipt["outcomes"][0].get("concealed")):
            message = result["narration"]
        chat.append(f'<article class="exchange"><div class="player"><b>You</b><p>{escape(action)}</p></div>'
                    f'<div class="reply"><b>Caldris</b><p>{escape(message)}</p><details><summary>Turn receipt · '
                    f'{receipt["revision"]}</summary><pre>{escape(json.dumps(receipt, indent=2))}</pre></details></div></article>')
    if not chat or scene["stage"] != "play":
        chat.append(f'<p>{escape(prompt)}</p>')
    if result and (result["status"] != "committed" or not any(r == result.get("receipt") for _,_,r in state.get("chat", []))):
        title = {"committed":"Turn recorded", "clarify":"Choose an action"}.get(result["status"], "Action declined")
        chat.append(f'<aside role="status"><b>{title}</b><p>{escape(result.get("error") or result.get("narration") or result["narration_error"])}</p></aside>')
    form = (f'<form method="post" action="/"><input type="hidden" name="id" value="{uuid4()}">'
            f'<input type="hidden" name="revision" value="{state["revision"]}">{controls}</form>')
    if scene.get("language") and scene["stage"] == "play" and secondary:
        secondary = '<details class="actions"><summary>Available actions</summary>' + secondary + '</details>'
    if scene["stage"] != "play":
        chat.append(form + secondary)
        form = secondary = ""
    values = state.get("character_view", {}).get("stats", ["—"]*5)
    stats = "".join(f'<div><dt>{label}</dt><dd>{value}</dd></div>' for label,value in
                    zip(("Health","Mana","Stamina","Gold","Exp"), values))
    art = SCENE_ART.get(scene.get("place_id"))
    backdrop = f'style="--scene-art:url({art})"' if art else ""
    resident = state.get("resident")
    portrait = (f'<button type="button" class="resident-link" aria-label="View {escape(resident["name"])} in journal">'
                f'<img alt="" src="/portrait/{resident["portrait"]}.png"></button>') if resident else ""
    return LAYOUT.substitute(portrait=portrait, backdrop=backdrop, style=STYLE, script=SCRIPT, heading=escape(heading), tabs=tabs, panels=drawers,
                             chat="".join(chat), form=form,
                             secondary=secondary, stats=stats, recovery=recovery)
