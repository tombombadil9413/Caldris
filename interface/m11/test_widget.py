"""Headless host simulator: real iframe messages and real MCP tools, no ChatGPT session."""
import json
import os
import shutil
from pathlib import Path
import unittest

from mcp import ClientSession
from playwright.async_api import async_playwright, expect

from .test_protocol import URI, local_server

HOST = """<title>Local MCP app host</title><iframe title="Folio" sandbox="allow-scripts"
style="border:0;width:100%;height:800px" src="/frame"></iframe>
<style>body{margin:0}</style>
<script>
const frame=document.querySelector("iframe");
window.addEventListener("message",async e=>{
  if(e.source!==frame.contentWindow)return;
  const m=e.data, send=body=>e.source.postMessage({jsonrpc:"2.0",...body},"*");
  if(m.method==="ui/initialize"){
    send({id:m.id,result:{protocolVersion:"2026-01-26",hostInfo:{name:"test",version:"1"},
                          hostCapabilities:{serverTools:{}},hostContext:{}}});
  }else if(m.method==="ui/notifications/initialized"){
    send({method:"ui/notifications/tool-input",params:{arguments:{panel:"sheet"}}});
    send({method:"ui/notifications/tool-result",params:await tool("caldris_view",{panel:"sheet"})});
  }else if(m.method==="tools/call"){
    send({id:m.id,result:await tool(m.params.name,m.params.arguments)});
  }
});
</script>"""


class Widget(unittest.IsolatedAsyncioTestCase):
    async def test_desktop_and_narrow_layout_and_actions(self):
        async with local_server() as (read, write), ClientSession(read, write) as client, async_playwright() as pw:
            await client.initialize()
            html = (await client.read_resource(URI)).contents[0].text
            browser = await pw.chromium.launch(executable_path=os.getenv("CHROMIUM") or shutil.which("chromium"),
                                               args=["--no-sandbox"])

            async def tool(name, arguments):
                result = await client.call_tool(name, arguments)
                return json.loads(result.model_dump_json(by_alias=True))

            try:
                for width in (390, 1024):
                    with self.subTest(width=width):
                        page = await browser.new_page(viewport={"width": width, "height": 850})
                        try:
                            await page.expose_function("tool", tool)
                            await page.route("https://fixture.test/**", lambda route: route.fulfill(
                                content_type="text/html", body=html if route.request.url.endswith("/frame") else HOST))
                            await page.goto("https://fixture.test/")
                            frame = page.frame_locator("iframe")
                            await expect(frame.get_by_role("heading", name="Rowan Vale")).to_be_visible()
                            self.assertLessEqual(await frame.locator("body").evaluate("b=>b.scrollWidth"), width)
                            if output := os.getenv("CALDRIS_CAPTURE_DIR"):
                                await frame.locator("body").screenshot(path=Path(output)/f"character-{width}.png")
                            await frame.get_by_role("button", name="Inventory").click()
                            await frame.get_by_role("button", name="Hold in right hand").click()
                            await expect(frame.get_by_role("status")).to_have_text("Move recorded.")
                            await expect(frame.get_by_text("standard · right")).to_be_visible()
                            await frame.get_by_role("button", name="Stow item").click()
                            await expect(frame.get_by_text("standard · carried")).to_be_visible()
                            await frame.get_by_role("button", name="Spellbook").click()
                            await expect(frame.get_by_text("fixture.spell", exact=True)).to_be_visible()
                            await frame.get_by_text("Full engine text", exact=True).click()
                            await expect(frame.locator("details pre")).to_contain_text("mastery")
                            await frame.get_by_role("button", name="Map", exact=True).click()
                            await expect(frame.get_by_role("img")).to_be_visible()
                            self.assertTrue(await frame.get_by_role("img").evaluate(
                                "img => img.decode().then(() => img.naturalWidth > 0)"))
                            if output:
                                await page.screenshot(path=Path(output)/f"map-{width}.png", clip=dict(x=0, y=0, width=width, height=800))
                            await frame.get_by_role("button", name="Outskirts").click()
                            await expect(frame.get_by_text("No surveyed positions in this area.")).to_be_visible()
                            await expect(frame.get_by_text("Place: Test b", exact=True)).to_be_visible()
                            await frame.get_by_role("button", name="Journal").press("Enter")
                            await expect(frame.get_by_text("Journal observation 22", exact=True)).to_be_visible()
                            await frame.get_by_role("button", name="Older").press("Enter")
                            await expect(frame.get_by_role("heading", name="Journal")).to_be_focused()
                            await expect(frame.get_by_text("Journal observation 12", exact=True)).to_be_visible()
                            await frame.get_by_role("button", name="Relationships").click()
                            await expect(frame.locator("article")).to_have_count(20)
                            await frame.get_by_role("button", name="Older").click()
                            await expect(frame.locator("article")).to_have_count(2)
                            await expect(frame.get_by_role("button", name="Older")).to_have_count(0)
                            await frame.get_by_role("button", name="Newest").click()
                            await expect(frame.locator("article")).to_have_count(20)
                            await frame.get_by_role("button", name="Creator").click()
                            await expect(frame.get_by_role("heading", name="Mira Vale")).to_be_visible()
                            await expect(frame.get_by_text("Ready for confirmation in the engine")).to_be_visible()
                            await expect(frame.get_by_text("Health 24 · Mana 12 · Stamina 12")).to_be_visible()
                            self.assertLessEqual(await frame.locator("body").evaluate("b=>b.scrollWidth"), width)
                        finally:
                            await page.close()
            finally:
                await browser.close()


if __name__ == "__main__":
    unittest.main()
