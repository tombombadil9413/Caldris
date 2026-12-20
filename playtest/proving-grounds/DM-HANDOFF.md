# Proving Grounds — DM and integration handoff

**DM-only, synthetic, non-canonical.** Author: ChatGPT. [Structured world draft](world.draft.json) at 29e7df91faa07d4ce261b212b05d29dc6d6e3c75. Base engine: M6.0 schema 7, 407766596830afaad87b57cad218b4b506538afb; branch includes subsequent review documents but not corrective implementation. Do not merge the playtest into the campaign. The purpose is to evaluate speed, literary quality and practical engine operation without spoilers for the actual Caldris campaign.

## Creative design

Merewick is a small river settlement in late spring. The previous evening's rain has left a fresh mark on the riverbank. There are three overlapping problems, none of them dependent on a protagonist. The people have work, commitments, imperfect knowledge and competing interpretations. The player may earn money, make enemies, help, ignore all three matters, or leave the slice. No chosen-one framing or compulsory quest acceptance.

The Old Sluice is the small dungeon/exploration site. Internally it has three clearly distinct spaces: counting room (dry entrance, abandoned desk, concealed empty sack), barred passage (stuck latch, no magic lock implied), and inspection landing (loose retaining pin; slick edge and river below). The counting room is reachable from the path; the landing is reached through the passage only when safely accessible. Do not turn this prose into automatic movement, trap damage, loot, an extra global route, or a creature spawn. If M6.0 cannot represent sublocation reach and container access safely, treat exploration as explicitly DM-adjudicated within one verified place, avoid remote actions and report that limitation. Codex may create a separate synthetic sublocation fixture later if it uses supported primitives. No additional canon locations are required.

## Character and opening

Proposed test protagonist: **Rowan Vale**, adult human, Kindled, former river-caravan attendant, visiting for ordinary paid work. Name and outward description may be altered before play. No affiliation, plot immunity, initial romantic relationship or secret special power. A plausible Level 1 Radiance affinity build is preferred: legally learned Mend and Sun Dart, modest INT/SPI and Lore or Medicine, ordinary clothing, a simple weapon or staff if legally available, starting funds and supplies within the actual origin budget. Do not assume exact spell count, equipment price, starting points or perk availability without querying the pinned catalogue and character validator. Unspent budget is acceptable if the actual rules permit it. The player should receive the verified sheet before choosing their first action. Codex owns the exact mechanical origin, stats, equipment and approved mappings; use existing creation/confirmation operations, never patch a final actor silently.

The current eight reviewed living-target programs visible in engine/spells.py are Radiance Mend and Sun Dart, Arcane Force Dart, Flame Firebolt, Frost Ice Shard, Storm Spark, Stone Dart, Verdance Thorn Dart. Select only spells that actually pass the origin, learning and eligibility gates; list the tested limitations of those programs. No need to grant all eight to one character. An optional separately labeled fixture can test approved synthetic persistent effects and creative modification, if such a fixture is legally assembled from supported operations. Do not label a synthetic effect as a mapped official spell or silently add a ninth official program. Unmapped perks, spells, ancestry mechanics, creature mappings and source-specific effects must be disclosed as unsupported, not simulated with fabricated rolls or costs.

Start in the Bent Reed inn at approximately 08:00 on day 1 of the test calendar. The synthetic calendar starts at elapsed second zero, midnight, and the proposed playable seed is at elapsed second 28,800 (08:00); use a supported advance, not an invented civil anchor or a direct clock edit. Commit no event before its authored instant. If setup changes the initial time, report the actual time and reconcile schedule explicitly rather than silently shifting all deadlines. The character has already paid for the preceding night's lodging if and only if the actual seed contains that arrangement; otherwise begin as a visitor in the common room, with no invented expense or entitlement.

**Opening prose exemplar (only after verifying the seed):**

> The Bent Reed smells of damp wool and the first bread of the morning. Beyond the patched green door, water drips steadily from the eaves. A man in a mud-streaked coat stands at the end of the counter, trying to persuade Mara Tern to look at a scrap of paper she has already examined twice.
>
> “A receipt,” she tells him, without raising her voice, “isn't a matter of opinion.”
>
> She puts the paper beside the bread knife and turns to you. “Breakfast? Or are you looking for work?”

Use that scene only if Bram's actual presence in the inn and Mara's knowledge of the receipt are established; otherwise narrate the appropriate verified occupants and omit the unsupported dialogue. The user may speak, buy food, leave, examine the board, or choose another action. Do not force an introduction or quest.

## Starting presence and objects

These are explicit proposed initial placements, NOT deductions from NPC home fields:
- Mara and Nell: inn (Mara treasurer/keeper; Nell on duty).
- Bram: inn at 08:00 for a brief voluntary discussion with Mara, then smithy when his actual movement is adjudicated; no instantaneous offscreen teleport.
- Linet: chapel.
- Edda and Jory: square.
- Tovin: ruin, if safe.
- Silas: square, not at his home/ruin; leaves for the ruin only on actual travel.
- Rowan: inn.

Mechanical proof is required for any registered property, funded wage, tool lease, finite merchant stock, station, item, ownership, inventory or container. In particular, the borrowed punch, misplaced receipt, plate and sack are authored facts; if they have actual economic or access consequences, seed supported objects/records with stable references and custody. Do not invent new catalogued item mechanics or prices. A document may be narrative evidence rather than an inventory asset; mark the distinction. No duplicate claims across canonical and legacy identities. Any synthetic actors/facilities should have minimum necessary sheets, actual balances and eligible access, not invented numeric standings inferred from personality.

## Independent event plan (DM-only)

The existing M6.0 schema cannot encode the full commitment/time-basis/consequence distinctions agreed for M6.1. Therefore the JSON deliberately has **no live milestone records** and all three quest deadlines are none. This table is the authored commitment plan for Codex to translate and validate. Import remains inert. Once the test timeline is explicitly initialized, register supported occurrences using real elapsed seconds, stable identity, idempotent registration and explicit authorization. Do not treat a milestone log as a completed consequence. If M6.0 cannot safely settle a private mandatory effect, stop the relevant operation at its time, keep the pending state explicit, and record the limitation; never expose a private marker in a public decision prompt. For unsupported interruption semantics use a known public pause test as a distinct control, not a fake private stop.

| Occurrence | Elapsed seconds | Trigger and effect |
|---|---:|---|
| pg.warning | 36,000 | Independent, day 1 10:00. Edda posts a public warning unless superseded by an established decision. Public notice requires actual discovery; it does not close a road by itself. |
| pg.inspect | 39,600 | Independent scheduled intention, day 1 11:00. Jory leaves if available and not reassigned. Actual travel and observation require supported settlement. |
| pg.records | 43,200 | Independent appointment, day 1 noon. Mara/Bram compare accounts only if both present and willing. Knowledge changes only by actual communication. |
| pg.salvage-approach | 64,800 | Independent conditional intention, day 1 18:00. Silas starts travel only if free and opportunity remains. No automatically stolen item. |
| pg.salvage-attempt | after actual arrival | Conditional, not a fixed timer. Resolve Silas's decision and any access/property consequences privately. |
| pg.wage | 115,200 | Day 2 08:00. A separately registered funded unconditional wage. Codex selects actual lawful amount, reserve and contract; no duplicate manual posting. |
| pg.review | 118,800 | Day 2 09:00. Wardens consider evidence actually available to them. Resolve access only if lawful, mechanically possible, and explicitly settled. |
| pg.order | 129,600 | Day 2 noon. Bram evaluates actual materials and tool access before taking a repair order. |
| pg.donations | 151,200 | Day 2 18:00. Linet checks donated supplies; no fictitious inventory mutation. |

The story continues when the player ignores it. Do not guarantee an outcome based on a prose condition alone. Use distinct event keys and consequence receipts. Confirm actual event timing, cancellation and restore/retry behavior. The wage due should be an ordinary registered contract, not a separate narrative simulation of payment. For a quiet-week benchmark, make a separate matched fixture with no creative barriers; for a consequential week use the registered independent events, and stop at unresolved barriers. Report both.

## Optional encounter and tests

Silas is not an automatic enemy. A fight can occur if actual decisions produce hostility and both participants are present; he seeks a way out when losing, but may be unable to escape. Use ordinary legal nonlethal/hostile mechanics and engine initiative, attacks, injury and recovery. No authored stats, predetermined hit, automatic death or scripted retreat against the mechanics. If the player resolves the matter peacefully, preserve that success. Do NOT force the encounter to obtain a benchmark. A separate disposable sparring fixture with a willing, appropriately configured opponent can measure combat without retconning this narrative. The opponent is not an additional named narrative NPC.

Suggested voluntary gameplay coverage: talk to Mara and Edda, inspect the bank, quote a purchase, seek the punch, discuss accounts, explore the sluice, use a known spell with legal target, arrange a legitimate healing or skill check, advance time, optionally resolve a confrontation, then save and resume in another chat. The user is not required to follow this path. Distinguish normal unstructured play from scripted comparable measurements. Collect any unavailable system as a limitation rather than making up a result.

## DM playtest protocol (creative layer)

1. Preflight: only a disposable Proving Grounds save; verify artifact receipt, reader/schema, timeline identity, current state, seed fingerprint, applicable supported commands and pending work. Do not import the Hollow Throne baseline or old campaign protocols. Use Codex's compact exact command reference; this is not a replacement for that reference.
2. Each turn: interpret only the declared action. Reuse verified relevant context if still current and scope/permissions are reliable; on M6.0 invalidate all host context on restore and beware divergent equal revisions. Retrieve the actor, target, location, applicable terms and pending work as needed. Batch only unconditional steps permitted by the actual transaction interface; keep player decisions explicit. All dice, state changes, costs, time and supported consequences originate from the engine, never a prose substitute.
3. Read the committed result and relevant updated facts before narrating. If something cannot be represented, report the exact blocker; do not pretend an unsupported effect occurred. Do not reroll, bypass a failure, use a hidden public prompt, or repeat a committed action to repair a failed export. A purely nonmutating reply may reuse safe context; substantive time or state changes require persistence.
4. Narration: one to three substantive literary paragraphs as appropriate. Give characters their distinctive cadence, knowledge limits and goals. Use concrete details sparingly, allow silence, avoid repeated summaries and menu-like choices. Never reveal secret motives or outcomes before the player has evidence. No player thought, speech or action invented. Ordinary transactions and walks should not become administrative monologues. Do not hide actual consequences to meet a latency target.
5. Save cadence: use approved durable commits and portable exports (about ten meaningful turns, milestones/manual/rollover); verify each actual export and restore. Record the actual calls, failed attempts, relevant context and elapsed local timing without showing private payloads. External observer logs complete response and first substantive narration. Separate host timing from engine runtime. If a required operation is unavailable, stop and report rather than continue improvised play.

## Codex integration request

Use the isolated m6-proving-grounds branch. Do not implement M6.1 retroactively in this test, alter production mechanics, or merge test canon into the real world. The known M6.0 canonical/legacy identity gap means a native authored-world import is **not proof of a playable settlement**. Choose an explicitly documented synthetic legacy fixture only where necessary to exercise supported runtime mechanics. If used, maintain a one-to-one fixture crosswalk to the authored IDs without representing both as independently existing places, and record that the canonical integration gap remains untested/failed. Prefer a single authoritative runtime location system per test scenario. Do not use a workaround to claim that the M6 defect is fixed.

Deliver a verified portable disposable playtest seed (or clearly labeled matched seeds), legal character sheet, supported command reference, minimal self-contained new-chat initialization prompt, event translation table and known limitations. Run the native validator/import on the draft where feasible; the source draft passed a custom schema-subset/type/reference check and route-distance checks, not native engine validation. Verify genuine CLI calls for creation, cast, trade, independent advance, interruption where supported, export/restore and replay. Test native canonical integration separately from any legacy baseline. Record artifacts and receipts. If blockers prevent a full vertical slice, publish the maximal honest supported subset and list the blocked scenarios rather than fabricate functionality.

I chose the six place IDs, names, fictional jurisdiction, test calendar, NPCs, story truths, potential consequences and proposed character within delegated test-setting authorship. Mechanical terms, identity migration, current supported spell/perk mappings and production rules remain with the approved engine/engineering review. No engine change or campaign launch is authorized here.
