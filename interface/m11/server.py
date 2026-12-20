"""Local, single-player MCP prototype over the unmodified M7.2 host contract."""
import argparse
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
from engine import author, host, kernel, views

ROOT = Path(__file__).parent
URI = "ui://caldris/folio-v1.html"
PLAYER = "prototype.player"
Panel = Literal["sheet", "inventory", "spellbook", "journal", "relationships", "finances"]
Destination = Literal["carried", "right", "left"]
META = {"ui": {"resourceUri": URI}, "openai/outputTemplate": URI, "openai/widgetAccessible": True}


def seed(path):
    kernel.init(path, synthetic=True)
    with closing(kernel.connect(path)) as db:
        author.author_import(db, content())
        sheet = draft()
        sheet["profile"]["name"] = "Rowan Vale"
        for action in (dict(op="edit_draft", changes=sheet),
                       dict(op="confirm_draft", draft_revision=1, confirm=True)):
            revision = kernel.state(db)["revision"]
            kernel.transact(db, dict(id=f"bootstrap-{revision}", expected_revision=revision,
                                     actions=[dict(action, actor=PLAYER)]))


def message(text, **options):
    return CallToolResult(content=[TextContent(type="text", text=text)], **options)


def build(path, port=3091):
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

    def projection(db, panel, notice=None, refused=False):
        # Read the view and its guard in one SQLite snapshot.
        db.execute("BEGIN")
        try:
            view = views.view(db, dict(view=panel, viewer=PLAYER))
            guard = host.look(db, {})["context"]["guard"]
        finally:
            db.rollback()
        text = view["text"] if notice is None else notice + "\n" + view["text"]
        ticket = remember(guard) if panel == "inventory" else None
        return message(text, isError=refused, structuredContent=dict(view=view["view"], revision=view["revision"],
                       data=view["data"], text=view["text"], notice=notice, inventoryTicket=ticket),
                       _meta={"inventoryTicket": ticket})

    @server.resource(URI, mime_type="text/html;profile=mcp-app",
                     meta={"ui": {"prefersBorder": True, "csp": {"connectDomains": [], "resourceDomains": []}}})
    def folio() -> str:
        return (ROOT/"folio.html").read_text()

    @server.tool(meta=META, structured_output=False, annotations=ToolAnnotations(
        readOnlyHint=True, destructiveHint=False, openWorldHint=False))
    def caldris_view(panel: Panel = "sheet") -> CallToolResult:
        """Open the requested player view of the synthetic Caldris character."""
        with lock, closing(kernel.connect(path)) as db:
            return projection(db, panel)

    @server.tool(meta=META,
                 structured_output=False, annotations=ToolAnnotations(
                     readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=False))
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

    return server


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--transport", choices=("stdio", "streamable-http"), default="stdio")
    parser.add_argument("--port", type=int, default=3091)
    args = parser.parse_args()
    with TemporaryDirectory(prefix="caldris-m11-") as slot:
        path = Path(slot)/"fixture.sqlite"
        seed(path)
        build(path, args.port).run(transport=args.transport)


if __name__ == "__main__":
    main()
