# Caldris inside ChatGPT · M11 prototype

**SUSPENDED — player direction, 2026-12-20.** Preserve this isolated prototype at engineering checkpoint `db28d8afa0b5508b96232ae144a69dd35298c620` and its evidence. Stop further M11 feature development, tunnel provisioning, connector registration, host trials and deployment. No merge or production dependency. Codex redirects to M0–M10 independent QA; resume M11 only on explicit player authorization after core release work. Instructions below are historical, not authorization to execute.

The first M11 slice opens Rowan Vale's synthetic character sheet, inventory and spellbook. It also displays the engine's map, journal, relationships and finances, plus a read-only preview of a separate synthetic character draft. The map switches between a surveyed area and outskirts known by name. The journal and relationships offer **Older** and **Newest** navigation. In Inventory, **Hold in right hand** and **Stow item** move a one-unit lot using the M7.2 guarded turn. Each panel includes the complete player-facing engine text. The same tools work for text-only MCP clients.

[Desktop character](evidence/character-1024.png) · [Phone character](evidence/character-390.png) · [Phone map](evidence/map-390.png) · [Integration test output](evidence/m11d.log)

[Private ChatGPT playtest setup](CHATGPT-PLAYTEST.md)

## Run locally

Run these commands from the repository root on the isolated branch with Python 3.12. The runtime dependency is the Python MCP SDK.

```sh
python -m venv .venv
.venv/bin/python -m pip install -r interface/m11/requirements.txt
.venv/bin/python -B -m interface.m11.server --transport streamable-http
```

Connect a local MCP client to `http://127.0.0.1:3091/mcp`, or configure it to launch `.venv/bin/python -B -m interface.m11.server` over stdio with the repository as its working directory. Call `caldris_view` with `{"panel":"sheet"}`. Each server process creates a fresh temporary synthetic SQLite slot, preserves changes between calls, and removes the slot at normal shutdown. Each client of the same process shares the same character. Keep this single-user prototype on loopback.

The UI resource uses the MCP Apps HTML profile, a parent-frame JSON-RPC handshake, tool-result notifications, and host-mediated tool calls. The document loads no external assets. A text-only client can read the MCP text response, request the inventory, and submit the same narrowly typed move using its inventory ticket and a UUID after an explicit player choice. M7.2's native text commands remain available for other gameplay. [MCP Apps protocol](https://github.com/modelcontextprotocol/ext-apps/blob/main/specification/2026-01-26/apps.mdx) · [OpenAI Apps SDK](https://developers.openai.com/apps-sdk/)

## Authority and failure handling

The branch starts at M7.2 commit `ee255f4f1225bdea94d02277a9d158aa5d25fe72`. The adapter takes its viewer and database from the server. The caller chooses a panel or a one-unit inventory move. Player views come from `engine.views.view`. The synthetic character comes from the existing authoring example, with Rowan's name supplied for this test. Every displayed resource and revision comes from SQLite through the engine.

For inventory, the adapter reads the view and its bounded guard in a single SQLite snapshot. Read-only panels skip guard generation. An opaque ticket refers to the exact guard held by the server. A move calls `host.turn` with that guard and the original intent UUID. On uncertain delivery the widget offers to retry those same arguments. Stale state requires a fresh player choice. Only the 64 most recent distinct inventory guards are retained, so very old views may require a refresh. The ticket addresses stale state and supplies no user authentication. Player responses contain the player projection and a short outcome. Private host context and raw receipts stay on the server.

## Read-only navigation

- Map areas have server-owned fixture scopes. `caldris_view` accepts `area: "survey"` or `area: "outskirts"`. The engine applies viewer disclosure before returning known facts and optional geometry. The widget renders the SVG as an image and always shows the engine's text. Names-only results have no image.
- Journal pages have up to ten entries. Use `data.next` as `before` for an older page. The adapter asks the engine for one extra entry to detect the end, then removes it from both structured content and text. Relationships use the native 20-row view and pass `data.next` as `offset`. Omit the cursor to return to the newest page.
- Fixtures use two synthetic viewers and authored secrets to exercise both positive and negative disclosure. The prototype has one server-selected player. Relationship offset pagination covers this synthetic fixture, whose relationship observations cannot change through the MCP adapter.

## Verification

| Path exercised | Observed result |
|---|---|
| MCP SDK client over stdio | Discovery, linked UI resource, eight views, text fallback and successful equip. Separate MCP checks verify pagination across all 22 observations of each kind and check both payload and text for hidden records. Exact retry maintains revision. Changed content, stale guard, expired ticket and unsupported view cannot commit a move. |
| MCP SDK client over loopback Streamable HTTP | The read-only endpoint negotiated MCP, served all eight views and the linked HTML, withheld inventory tickets and private fixture facts, and refused a fully formed inventory move without changing the revision. |
| Chromium 156.0.8078.79, sandboxed iframe | At 390 and 1024 CSS pixels the host simulator completed the UI handshake, displayed the real sheet without horizontal overflow, equipped and stowed the item, then opened the spellbook and its text fallback. The same run checks SVG decoding, names-only fallback, keyboard journal navigation and relationship paging. |
| Actual ChatGPT web, iOS and Android | Pending a development connector test with a reachable, appropriately authenticated endpoint. No compatibility claim for those hosts yet. |

Run the reproducible SDK and browser tests locally with Chromium available on PATH, or point `CHROMIUM` to its executable.

```sh
.venv/bin/python -m pip install playwright==1.62.0
.venv/bin/python -B -m unittest interface.m11.test_protocol interface.m11.test_widget -v
```

## Remaining phases

| Phase | Next acceptance gate |
|---|---|
| M11A/B · server and folio | Current isolated slice ready for review. Check host refresh, lost delivery and navigation inside ChatGPT before accepting host integration. |
| M11C · creator and perks | The creator preview uses the native M7.2 draft review, including the engine's confirmability result and calculated starting resources. Draft edits and confirmation still need dedicated tool and UI flows. M7.2 has no player perk-tree projection, so defer tree eligibility and purchase UI until an approved contract provides it. |
| M11D · map and narrative | Local read-only map and populated journal/relationship paging verified with synthetic disclosure fixtures. Confirm these paths inside ChatGPT at the host gate. |
| M11E · combat | Expose a player-safe committed combat result. Visualize the actual engine dice and resulting resources. Verify retries against the same receipt. |
| M11F · hosting, authentication and saves | Bind authenticated principals to slots and viewers. Verify isolation, restore from a trusted receipt, durable recovery and concurrent access before any multi-user test. |
| M11G · host and devices | Test the development connector in ChatGPT web and on physical iOS and Android devices. Record host version, tool round trip, rendering, tap targets, scrolling, reconnect and text fallback. Production deployment remains gated on M10 acceptance. |

Independent M8 results remain on the QA branch. [E1 retest evidence](https://github.com/tombombadil9413/Caldris/blob/d9c1990/review/m9-preparation/retest-b6a6569/summary.json)
