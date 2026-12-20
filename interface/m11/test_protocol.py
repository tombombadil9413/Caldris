"""Integration checks against a real MCP SDK client and a fresh M7.2 synthetic database."""
import sys
import unittest
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[2]
URI = "ui://caldris/folio-v1.html"


def local_server():
    return stdio_client(StdioServerParameters(command=sys.executable, cwd=ROOT,
                        args=["-B", "-m", "interface.m11.server"]))


class Protocol(unittest.IsolatedAsyncioTestCase):
    async def test_player_views_and_guarded_turn(self):
        async with local_server() as (read, write), ClientSession(read, write) as client:
            await client.initialize()
            tools = {tool.name: tool for tool in (await client.list_tools()).tools}
            self.assertEqual(set(tools), {"caldris_view", "caldris_move"})
            self.assertEqual(tools["caldris_view"].meta["ui"]["resourceUri"], URI)
            self.assertIs(tools["caldris_move"].annotations.readOnlyHint, False)
            resource, = (await client.read_resource(URI)).contents
            self.assertEqual(resource.mimeType, "text/html;profile=mcp-app")
            self.assertIn("ui/initialize", resource.text)
            for panel in ("sheet", "inventory", "spellbook", "journal", "relationships", "finances"):
                view = await client.call_tool("caldris_view", {"panel": panel})
                self.assertFalse(view.isError)
                self.assertEqual(view.structuredContent["view"], panel)
                self.assertEqual(view.content[0].text, view.structuredContent["text"])
                self.assertEqual(set(view.structuredContent), {"view", "revision", "data", "text", "notice", "inventoryTicket"})
            # Only the server selects the player. There is no arbitrary engine action or DM tool.
            private = await client.call_tool("caldris_view", {"panel": "dm-social"})
            self.assertTrue(private.isError)
            inv = await client.call_tool("caldris_view", {"panel": "inventory"})
            args = dict(ticket=inv.structuredContent["inventoryTicket"], request_id="d605f016-dd4f-42e2-8095-eafa0cd52778",
                        lot=inv.structuredContent["data"]["lots"][0]["lot"], destination="right")

            async def move(**changes):
                return await client.call_tool("caldris_move", args | changes)

            first = (await move()).structuredContent
            self.assertEqual(first["notice"], "Move recorded.")
            self.assertEqual(first["revision"], inv.structuredContent["revision"]+1)
            self.assertEqual(first["data"]["lots"][0]["location"], "right")
            again = (await move()).structuredContent
            self.assertEqual(again["revision"], first["revision"])
            self.assertEqual(again["notice"], "Move already recorded.")
            changed = (await move(destination="left")).structuredContent
            self.assertEqual(changed["revision"], first["revision"])
            self.assertNotEqual(changed["notice"], "Move recorded.")
            stale = (await move(request_id="82b87380-7a19-4d15-a81d-c43ce42b3221",
                                destination="carried")).structuredContent
            self.assertIn("Inventory changed", stale["notice"])
            self.assertEqual(stale["data"], first["data"])
            expired = await move(ticket="foreign-session")
            self.assertTrue(expired.isError)
            new = await client.call_tool("caldris_view", {"panel": "inventory"})
            self.assertEqual(new.structuredContent["revision"], first["revision"])


if __name__ == "__main__":
    unittest.main()
