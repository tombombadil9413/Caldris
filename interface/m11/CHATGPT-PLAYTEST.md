# Private Caldris playtest in ChatGPT

The first in-ChatGPT test is a read-only synthetic folio. It can open Rowan’s character sheet, inventory, spellbook, map, journal, relationships and finances, plus the M7.2 preview of Mira’s separate synthetic draft. Map geometry follows the fixture’s discoveries. The existing local prototype still supports its guarded inventory turn. The private host test publishes only the view tool and issues no inventory tickets.

## Provision the private connection

Use OpenAI Secure MCP Tunnel in a Platform organization linked to the intended ChatGPT workspace. Keep the custom MCP server private to approved testers. Leave the app server on loopback. This test uses a temporary synthetic save and has no campaign, upload, save selection or write operation.

1. The organization’s tunnel operator creates or selects a tunnel in [Platform Tunnels](https://platform.openai.com/settings/organization/tunnels). The restricted runtime key requires Tunnels Read and Use for the selected tunnel. Supply the key to the daemon through a secure environment reference named `CONTROL_PLANE_API_KEY`. Keep the key out of chat, command arguments, Git and logs.
2. Install the project's [Python dependencies](requirements.txt) and the [official tunnel client](https://github.com/openai/tunnel-client/releases). Start the folio from the repository root.

   ```sh
   python -B -m interface.m11.server --read-only --transport streamable-http --port 3091
   ```

3. Point the client to the private endpoint and verify readiness. Run the daemon with the restricted key available in its environment. The tunnel ID is a routing identifier.

   ```sh
   tunnel-client init --sample sample_mcp_remote_no_auth --profile caldris-playtest \
     --tunnel-id "$CALDRIS_TUNNEL_ID" --mcp-server-url http://127.0.0.1:3091/mcp
   tunnel-client doctor --profile caldris-playtest --explain
   tunnel-client run --profile caldris-playtest
   ```

4. In [ChatGPT’s connector settings](https://chatgpt.com/#settings/Connectors), add a private custom MCP server with **Tunnel** as the connection and select the provisioned tunnel. Apply whatever connector authentication the workspace requires. Keep the poller running during discovery and play.
5. In a new ChatGPT web conversation with the app selected, ask “Open Rowan Vale’s character sheet in Caldris.” Verify the tool call, folio rendering, map area navigation, journal pagination and fallback text. Record the observed result before sharing any conversation launch link. Repeat separately in each supported mobile client.

The local MCP SDK client exercised all eight views over Streamable HTTP, including disclosure checks and rejection of a complete mutation request. The Chromium sandbox verifies the widget interface. [Test log](evidence/creator-and-http.log) The Cloud download preview requires the owner session and serves the existing artifacts, so its URL is unsuitable for ChatGPT tool traffic. Actual tunnel polling, connector creation and an in-ChatGPT call require the linked workspace’s authorization.

[OpenAI Secure MCP Tunnel guide](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels) · [Connect an app to ChatGPT](https://developers.openai.com/apps-sdk/deploy/connect-chatgpt/)
