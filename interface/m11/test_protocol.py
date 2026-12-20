"""Integration checks against a real MCP SDK client and a fresh M7.2 synthetic database."""
import sys
import unittest
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[2]
URI = "ui://caldris/folio-v1.html"


def local_server(*args):
    return stdio_client(StdioServerParameters(command=sys.executable, cwd=ROOT,
                        args=["-B", "-m", "interface.m11.server", *args]))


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


    async def test_map_and_pagination_preserve_disclosure(self):
        async with local_server() as (read, write), ClientSession(read, write) as client:
            await client.initialize()

            async def view(panel, **args):
                result = await client.call_tool("caldris_view", dict(panel=panel, **args))
                self.assertFalse(result.isError)
                payload = result.model_dump_json()
                for secret in ("Undiscovered test vault", "hidden-motive", "hidden-secret", "hidden-truth",
                               "hidden-revelation", "private-fact", "Private journal sentinel",
                               "Private relationship sentinel", "Private NPC observation sentinel",
                               "undiscovered-vault"):
                    self.assertNotIn(secret, payload)
                self.assertEqual(result.content[0].text, result.structuredContent["text"])
                self.assertIsNone(result.structuredContent["inventoryTicket"])
                return result.structuredContent

            survey = await view("map")
            revision = survey["revision"]
            self.assertIn("Test a", survey["data"]["svg"])
            self.assertNotIn("Test b", survey["data"]["svg"])
            self.assertEqual(survey["data"]["known"]["routes"], [])
            outskirts = await view("map", area="outskirts")
            self.assertIsNone(outskirts["data"]["svg"])
            self.assertEqual(outskirts["text"], "Place: Test b")
            self.assertEqual(outskirts["data"]["known"]["places"], [dict(name="Test b", position_shown=False)])

            for panel, rows, parameter, sizes in (("journal", "entries", "before", [10, 10, 2]),
                                                 ("relationships", "observations", "offset", [20, 2])):
                observations = []
                cursor = 0
                for size in sizes:
                    page = await view(panel, **{parameter: cursor})
                    self.assertEqual(page["revision"], revision)
                    data = page["data"]
                    self.assertEqual(len(data[rows]), size)
                    observations.extend(row["observed"] for row in data[rows])
                    cursor = data["next"]
                self.assertIsNone(cursor)
                self.assertEqual(len(set(observations)), 22)
                self.assertEqual(set(observations), {f"{panel.rstrip('s').capitalize()} observation {i:02}"
                                                     for i in range(1, 23)})
            for invalid in (dict(panel="map", area="undisclosed"), dict(panel="journal", before=-1),
                            dict(panel="sheet", offset=1), dict(panel="relationships", offset=True)):
                self.assertTrue((await client.call_tool("caldris_view", invalid)).isError)


    async def test_private_host_playtest_only_exposes_read_only_views(self):
        async with local_server("--read-only") as (read, write), ClientSession(read, write) as client:
            await client.initialize()
            tools = (await client.list_tools()).tools
            self.assertEqual([tool.name for tool in tools], ["caldris_view"])
            self.assertTrue(tools[0].annotations.readOnlyHint)
            inventory = await client.call_tool("caldris_view", {"panel": "inventory"})
            self.assertFalse(inventory.isError)
            self.assertTrue(inventory.structuredContent["data"]["lots"])
            self.assertIsNone(inventory.structuredContent["inventoryTicket"])
            self.assertIsNone(inventory.meta["inventoryTicket"])
            refused = await client.call_tool("caldris_move", {})
            self.assertTrue(refused.isError)
            after = await client.call_tool("caldris_view", {"panel": "inventory"})
            self.assertEqual(after.structuredContent, inventory.structuredContent)


if __name__ == "__main__":
    unittest.main()
