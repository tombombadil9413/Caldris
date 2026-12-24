"""M7 player view contract: structured data plus a mandatory plain-text fallback.

Each view is a read-only player projection of the viewer's own character or of facts disclosed to that
viewer. It reuses the existing projection functions, so disclosure rules stay in one place. The engine
emits data and text; the host decides how to render them. Views are on demand, not per narrative turn.
"""
import json
from . import kernel, characters
from .resolution import fields, identifier, integer, require

CONTRACT = 1


def _sheet(db, viewer, q):
    fields(q, ())
    s = characters.sheet(db, viewer)
    keep = ("id", "profile", "level", "xp", "aptitude", "resources", "maxima", "stats", "effective", "attribute_points",
            "perk_points", "physical_defense", "magical_resistance", "arcane_capacity", "carried_g", "carry_kg",
            "copper", "conditions", "recoverable_hp")
    data = {k: s[k] for k in keep if k in s}
    data["skills"] = {k: dict(rank_range=v["rank_range"]) for k, v in s["skills"].items()}
    data["perks"] = s.get("perks", [])
    actor = characters.load(db, viewer)
    from . import limited
    uses = limited.player_view(db, viewer, actor)
    if uses:   # M8.2: only when the viewer holds a limited-use perk, so existing sheets are unchanged
        data["limited_uses"] = uses
    if "ancestry_selection" in actor:   # M8C: the authored public ancestry text and the confirmed choices only
        from . import ancestry
        data["ancestry"] = ancestry.player_view(db, ancestry.restored(db, actor))
        if use := ancestry.USES.get(actor["ancestry_selection"]["package"]):
            data["ancestry"]["once_per_rest"] = {use: "available" if ancestry.use_ready(db, viewer, actor) else "spent"}
    return data


def _spellbook(db, viewer, q):
    fields(q, ())
    from .encounter import concentration_view
    from .encounter import senses_view
    out = dict(spells=characters.sheet(db, viewer)["spellbook"], maintained=concentration_view(db, viewer))
    senses = senses_view(db, viewer)
    if senses:   # Stream A: only while a sense is active, so existing spellbook views are unchanged
        out["senses"] = senses
    return out


def _inventory(db, viewer, q):
    fields(q, ())
    from .equipment import inventory
    from .professions import item_states
    out = inventory(db, characters.load(db, viewer))
    states = item_states(db, viewer)
    return {**out, "active_items": states} if states else out


def _journal(db, viewer, q):
    fields(q, (), ("before", "limit"))
    from .stories import journal
    return dict(entries=journal(db, viewer, q.get("before", 0), q.get("limit", 20)))


def _relationships(db, viewer, q):
    fields(q, (), ("offset",))
    from .social import relationships
    return relationships(db, viewer, q.get("offset", 0))


def _finances(db, viewer, q):
    fields(q, ())
    from .accounts import finances
    return finances(db, viewer)


def _routes(db, viewer, q):
    fields(q, (), ("after", "limit"))
    from .atlas import presence, route_page
    here = presence(db, viewer)
    require(here["kind"] == "place", "routes are shown from a place")
    return dict(origin=here["place"], **route_page(db, here["place"], viewer, q.get("after"), q.get("limit", 25)))


def _map(db, viewer, q):
    fields(q, ("layer", "items"))
    from .atlas import render
    layer, items = identifier(q["layer"]), q["items"]
    require(isinstance(items, list) and len(items) <= 500, "select at most 500 map items")
    known = _map_facts(db, viewer, items)
    try:
        svg = render(db, layer, items, viewer)
    except ValueError as exc:
        # Nothing drawable is a valid player state (names without positions, or an unknown layer):
        # the disclosed facts and their text still stand. Any other refusal is a real error.
        if str(exc) != "no visible geometry":
            raise
        svg = None
    return dict(svg=svg, known=known)


def _map_facts(db, viewer, items):
    """The disclosed facts behind the map, through the same gates. Never geometry or coordinates."""
    from . import world
    from .atlas import fact, known
    named = lambda key: world.item(db, key).get("name") if known(db, viewer, key) and fact(db, viewer, key, "name") else None
    places, regions, routes = [], [], []
    for key in items:
        if not known(db, viewer, key):
            continue
        kind = db.execute("SELECT kind FROM canon WHERE id=?", (key,)).fetchone()[0]
        if kind == "place":
            places.append(dict(name=named(key), position_shown=fact(db, viewer, key, "point")))
        elif kind == "region":
            regions.append(dict(name=named(key), boundary_shown=fact(db, viewer, key, "geometry")))
        elif kind == "route" and fact(db, viewer, key, "connection"):
            x = world.item(db, key, "route")
            entry = dict(name=named(key), between=[named(x["origin"]), named(x["destination"])],
                         one_way=x["direction"] == "forward")
            if fact(db, viewer, key, "distance"):
                entry["distance_m"] = x["distance_m"]
            routes.append(entry)
    return dict(places=places, regions=regions, routes=routes)


def _calendar(db, viewer, q):
    fields(q, ("calendar",))
    from .atlas import calendar
    return calendar(db, identifier(q["calendar"]))


def _creator(db, viewer, q):
    fields(q, ())
    return characters.draft_view(db, viewer)  # The viewer's own open draft; no confirmed actor needed.


def _perk_tree(db, viewer, q):
    fields(q, (), ("tree",))
    return characters.perk_tree(db, characters.load(db, viewer), q.get("tree"))


def _market(db, viewer, q):
    fields(q, ())
    from .commerce import market_view
    return market_view(db, viewer)


VIEWS = {"market": _market, "perk_tree": _perk_tree, "sheet": _sheet, "spellbook": _spellbook, "inventory": _inventory, "journal": _journal,
         "relationships": _relationships, "finances": _finances, "routes": _routes, "map": _map,
         "calendar": _calendar, "creator": _creator}
# Listed in XVIII.5 without a supported projection yet: perk tree and crafting queues. Reported, not invented.
UNSUPPORTED = {"crafting_queues": "Queued work is visible on the sheet's assigned work only."}


def text(name, data):
    """Plain-text fallback. Deterministic, no markup, no hidden fields beyond the structured data."""
    if name == "market":
        return "\n".join([f"{o['name']} ({o['quality']}) · {o['unit_copper']} copper each · {o['available']['count']} available · "
                          f"{o['seller_name']}" for o in data["offers"]] or ["Nothing is offered for sale here."])
    if name == "sheet":
        lines = [f"{data['profile'].get('name', data['id'])} · Level {data['level']} · {data['aptitude']}",
                 f"{data['xp']} lifetime XP · {data['copper']} copper",
                 "  ".join(f"{k.upper()} {v}/{data['maxima'][k]}" if v is not None else f"{k.upper()} unavailable"
                           for k, v in data["resources"].items()),
                 "  ".join(f"{k} {v:+d} ({data['effective'][k]:+d})" for k, v in data["stats"].items()),
                 f"Defense {data['physical_defense']} · Magical resistance {data['magical_resistance']} · Arcane Capacity {data['arcane_capacity']}",
                 f"Carried {data['carried_g']} g of {data['carry_kg']} kg"]
        lines += [f"{k} · rank {v['rank_range'][0]}" + ("" if v["rank_range"][0] == v["rank_range"][1] else f"–{v['rank_range'][1]}")
                  for k, v in data["skills"].items()]
        lines += [f"Condition · {c['kind']}" for c in data["conditions"]]
        lines += [f"Perk use · {u['perk']['id']} · once per {u['scope']} · {u['state']}" for u in data.get("limited_uses", [])]
        if "ancestry" in data:
            from .ancestry import player_text
            lines += ["Ancestry", player_text(data["ancestry"])]
        return "\n".join(lines)
    if name == "perk_tree":
        lines = [f"Perk points available: {data['perk_points']}"]
        for p in data["perks"]:
            head = f"{p['name']} [{p['tree']}" + (f" tier {p['tier']}" if p["tier"] else "") + f"] · {p['state']} · cost {p['cost']}"
            lines.append(head)
            lines.append("  " + p["effect"])
            if p["prerequisites"]:
                lines.append("  Requires: " + ", ".join(d["name"] + (" (learned)" if d["held"] else "") for d in p["prerequisites"]))
            if p["natural_minima"]:
                lines.append("  Natural minimum: " + ", ".join(f"{k} {v:+d}" for k, v in p["natural_minima"].items()))
            if p["aptitude"] != "Any":
                lines.append("  Aptitude: " + p["aptitude"])
            if p.get("reasons"):
                lines.append("  Locked: " + "; ".join(p["reasons"]))
            if p.get("not_executable"):
                lines.append("  Not yet executable: " + "; ".join(p["not_executable"]))
        return "\n".join(lines)
    if name == "journal":
        return "\n".join(f"[{e['at']}s] {e['observed']}" + (f" (due {e['known_due']}s)" if e.get("known_due") is not None else "")
                         for e in reversed(data["entries"])) or "No journal entries."
    if name == "map":
        k = data["known"]
        unnamed = lambda n: n or "an unnamed place"
        lines = [f"Place: {unnamed(p['name'])}" + (" (marked on the map)" if p["position_shown"] else "") for p in k["places"]]
        lines += [f"Region: {unnamed(r['name'])}" for r in k["regions"]]
        for r in k["routes"]:
            line = (f"Route {r['name']}: " if r["name"] else "Route: ") + f"{unnamed(r['between'][0])} to {unnamed(r['between'][1])}"
            line += " (one way)" if r["one_way"] else ""
            line += f", {r['distance_m']:,} m" if "distance_m" in r else ", distance unknown"
            lines.append(line)
        return "\n".join(lines) or "Nothing on this map is known yet."
    def flat(value, depth=0):
        pad = "  " * depth
        if isinstance(value, dict):
            return "\n".join(f"{pad}{k.replace('_', ' ')}:" + ("\n" + flat(v, depth + 1) if isinstance(v, (dict, list)) and v else f" {v if not isinstance(v, (dict, list)) else 'none'}")
                             for k, v in value.items())
        if isinstance(value, list):
            return "\n".join(f"{pad}-" + ("\n" + flat(v, depth + 1) if isinstance(v, (dict, list)) else f" {v}") for v in value) or f"{pad}none"
        return f"{pad}{value}"
    return flat(data)


def view(db, q):
    fields(q, ("view", "viewer"), ("args",))
    name = q["view"]
    require(name in VIEWS, "unsupported view" + (": " + UNSUPPORTED[name] if name in UNSUPPORTED else ""))
    viewer = identifier(q["viewer"])
    if name != "creator":
        characters.load(db, viewer)
    args = q.get("args", {})
    require(isinstance(args, dict), "invalid view arguments")
    data = VIEWS[name](db, viewer, args)
    return dict(contract=CONTRACT, view=name, audience="player", viewer=viewer, revision=kernel.state(db)["revision"],
                data=data, text=text(name, data))


def catalogue():
    return dict(contract=CONTRACT, views=sorted(VIEWS), unsupported=UNSUPPORTED)
