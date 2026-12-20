"""Local, single-player MCP prototype over the unmodified M7.2 host contract."""
import argparse
import json
from collections import OrderedDict
from contextlib import closing
from pathlib import Path
from secrets import token_urlsafe
from tempfile import TemporaryDirectory
from threading import RLock
from typing import Annotated, Literal
from uuid import UUID

from mcp.server.fastmcp import FastMCP
from mcp.types import CallToolResult, TextContent, ToolAnnotations
from pydantic import Field

from authoring.character_example import content, draft
from engine import author, host, kernel, scope, views, world

ROOT = Path(__file__).parent
URI = "ui://caldris/folio-v1.html"
PLAYER = "prototype.player"
CREATOR = "prototype.creator"
Panel = Literal["sheet", "inventory", "spellbook", "journal", "relationships", "finances", "map", "creator"]
MapArea = Literal["survey", "outskirts"]
MAP_ITEMS = {"survey": ["a", "b", "ab", "undiscovered-vault"], "outskirts": ["b", "undiscovered-vault"]}
PAGE_SIZE = 10
Cursor = Annotated[int, Field(strict=True, ge=0, le=2**53-1)]
Destination = Literal["carried", "right", "left"]
META = {"ui": {"resourceUri": URI}, "openai/outputTemplate": URI, "openai/widgetAccessible": True}


def seed(path):
    kernel.init(path, synthetic=True)
    with closing(kernel.connect(path)) as db:
        author.author_import(db, content())
        pack = json.loads((ROOT.parents[1]/"authoring/m6/synthetic.json").read_text())
        pack["place"].append(dict(pack["place"][1], id="undiscovered-vault", name="Undiscovered test vault", point=[90, 60]))
        world.install(db, pack)

        def commit(*actions, dm=False):
            revision = kernel.state(db)["revision"]
            kernel.transact(db, dict(id=f"bootstrap-{revision}", expected_revision=revision,
                                     actions=list(actions)), dm=dm)

        for actor, name in ((PLAYER, "Rowan Vale"), ("prototype.other", "Other viewer")):
            sheet = draft()
            sheet["profile"]["name"] = name
            commit(dict(op="edit_draft", actor=actor, changes=sheet))
            commit(dict(op="confirm_draft", actor=actor, confirm=True, draft_revision=kernel.state(db)["revision"]))
        preview = draft()
        preview["profile"]["name"] = "Mira Vale"
        commit(dict(op="edit_draft", actor=CREATOR, changes=preview))
        commit(dict(op="edit_draft", actor="prototype.other-draft",
                    changes={"profile": dict(preview["profile"], name="Private draft sentinel")}))
        commit(*(dict(op="discover", viewer=PLAYER, id=key, degree=degree, basis="Synthetic survey")
                 for key, degree in (("grid", "surveyed"), ("a", "surveyed"), ("b", "rumored"))),
               dict(op="discover", viewer="prototype.other", id="undiscovered-vault", degree="surveyed", basis="Synthetic survey"),
               dm=True)
        commit(*(dict(op="journal_entry", viewer=PLAYER, id="q", observed=f"Journal observation {i:02}",
                      basis="Synthetic observation") for i in range(1, 23)),
               *(dict(op="social_observation", viewer=PLAYER, id=f"observation.{i:02}",
                      kind="relationship", display="Acquaintance", observed=f"Relationship observation {i:02}")
                 for i in range(1, 23)),
               dict(op="journal_entry", viewer="prototype.other", id="q", observed="Private journal sentinel",
                    basis="Synthetic observation"),
               dict(op="social_observation", viewer="prototype.other", id="private", kind="relationship",
                    display="Private relationship sentinel", observed="Private NPC observation sentinel"),
               dm=True)


def message(text, **options):
    return CallToolResult(content=[TextContent(type="text", text=text)], **options)


def build(path, port=3091, *, read_only=False):
    server = FastMCP("Caldris prototype", host="127.0.0.1", port=port,
                     stateless_http=True, json_response=True)
    guards = OrderedDict()
    lock = RLock()

    def remember(guard):
        for token, prior in guards.items():
            if guard == prior:
                return token
        token = token_urlsafe(24)
        guards[token] = guard
        if len(guards) > 64:
            guards.popitem(last=False)
        return token

    def projection(db, panel, notice=None, refused=False, *, before=0, offset=0, area="survey"):
        # Read the view and its guard in one SQLite snapshot.
        db.execute("BEGIN")
        try:
            args = {"journal": dict(before=before, limit=PAGE_SIZE+1), "relationships": dict(offset=offset),
                    "map": dict(layer="grid", items=MAP_ITEMS[area])}.get(panel, {})
            view = views.view(db, dict(view=panel, viewer=CREATOR if panel == "creator" else PLAYER, args=args))
            data = view["data"]
            if panel == "journal":
                entries = data["entries"]
                data["entries"] = entries[:PAGE_SIZE]
                data["next"] = entries[PAGE_SIZE-1]["seq"] if len(entries) > PAGE_SIZE else None
                view["text"] = views.text(panel, data)
            elif panel == "map":
                data["area"] = area
            guard = scope.guard(db) if panel == "inventory" and not read_only else None
        finally:
            db.rollback()
        text = view["text"] if notice is None else notice + "\n" + view["text"]
        ticket = remember(guard) if guard is not None else None
        return message(text, isError=refused, structuredContent=dict(view=view["view"], revision=view["revision"],
                       data=view["data"], text=view["text"], notice=notice, inventoryTicket=ticket),
                       _meta={"inventoryTicket": ticket})

    @server.resource(URI, mime_type="text/html;profile=mcp-app",
                     meta={"ui": {"prefersBorder": True, "csp": {"connectDomains": [], "resourceDomains": []}}})
    def folio() -> str:
        return (ROOT/"folio.html").read_text()

    @server.tool(meta=META, structured_output=False, annotations=ToolAnnotations(
        readOnlyHint=True, destructiveHint=False, openWorldHint=False))
    def caldris_view(panel: Panel = "sheet", before: Cursor | None = None, offset: Cursor | None = None,
                     area: MapArea | None = None) -> CallToolResult:
        """Open a player view. Use the journal next cursor as before, relationship next as offset, or select a map area."""
        if ((before is not None and panel != "journal") or (offset is not None and panel != "relationships")
                or (area is not None and panel != "map")):
            return message("That paging or map argument does not apply to this view.", isError=True)
        with lock, closing(kernel.connect(path)) as db:
            return projection(db, panel, before=before or 0, offset=offset or 0, area=area or "survey")

    def caldris_move(ticket: str, request_id: UUID, lot: Annotated[str, Field(min_length=1, max_length=120)],
                     destination: Destination) -> CallToolResult:
        """Move one item only on explicit player intent. Use the latest inventory ticket and one new UUID per intent. Retry identical arguments after lost delivery."""
        with lock, closing(kernel.connect(path)) as db:
            if ticket not in guards:
                return message("Inventory view expired. Refresh and review the current inventory.", isError=True)
            result = host.turn(db, dict(id=str(request_id), guard=guards[ticket], actions=[
                dict(op="move_item", actor=PLAYER, public=True, lot=lot, location=destination, count=1)]))
            if not result["committed"]:
                notice = ("Inventory changed. Review the refreshed inventory before choosing again."
                          if result["rejected"] == "stale" else "The engine declined that move.")
            else:
                notice = "Move already recorded." if result["retry"] else "Move recorded."
            try:
                return projection(db, "inventory", notice, refused=not result["committed"])
            except Exception:
                # Never turn a committed intention into a new one when a follow-up read fails.
                return message(notice + " Refresh inventory to read the current state.")

    if not read_only:
        server.tool(meta=META, structured_output=False, annotations=ToolAnnotations(
            readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=False))(caldris_move)
    return server


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--transport", choices=("stdio", "streamable-http"), default="stdio")
    parser.add_argument("--port", type=int, default=3091)
    parser.add_argument("--read-only", action="store_true", help="Expose player views only for a private host test")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="caldris-m11-") as slot:
        path = Path(slot)/"fixture.sqlite"
        seed(path)
        build(path, args.port, read_only=args.read_only).run(transport=args.transport)


if __name__ == "__main__":
    main()
