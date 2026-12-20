# Caldris 6.0 — Claude Code engineering handoff
**Prepared by ChatGPT · 19 December 2026 · M7–M10**
**Audience:** Claude Code, succeeding Codex as implementation engineer.
**Status:** M6.1 corrective implementation and PG-0.2 disposable vertical slice exist; production integration/final acceptance and actual host evaluation remain open. The main campaign is inactive.

## 1. Mandate and operating boundaries

Nathaniel (player and project owner) is transferring engineering responsibility from Codex to Claude Code because of usage limits. Continue the existing Caldris 6.0 project, not a replacement RPG or a rewrite. ChatGPT remains the creative author, DM and independent gameplay/architectural reviewer. Nathaniel retains approval of material game-rule changes, milestone release gates and campaign activation. Engineering implementation choices within the approved rules are delegated; do not require approval of every mundane implementation detail. Work in small testable milestones. Keep the player informed of genuine blockers and decisions, not routine implementation details.

The primary product objective is **fast, mechanically reliable, immersive literary play in ChatGPT**, not a feature-rich standalone app. Python and SQLite are the mechanical authority; ChatGPT interprets intent, portrays NPCs, judges contextual facts and writes prose. No mechanical narration engine or mandatory LLM dependency inside the Python runtime. No fabricated dice, results, or saved-state claims. Do not change underlying rules to solve interface inconvenience.

This is a fresh fictional continuity, *Caldris: The Hollow Throne*, 412 AS. Sophia and her previous campaign are not migrated. The real campaign is not authorized to start. Test exclusively on disposable synthetic saves until the player approves a real launch.

## 2. Read this repository in the correct order

Repository: `tombombadil9413/Caldris`. Inspect live refs before editing; pins below identify the handoff evidence, not a claim that no later commits exist.

| Ref at handoff | Commit | Purpose |
|---|---|---|
| main | 5daa56199bc38aa176a36597fae5143a9a3f0231 | Old M4.1/schema 5; **not the starting engine** |
| m6-world-narrative | 8278a0b11c27f7766eaa8a46797f7fd1e006aba0 | M6.0 and agreed retrospective |
| m6.1-corrections | 586357f3b2b4afd879d7d8df0887fff0827f98be | Schema 8 correction branch; review report at tip |
| pg-schema8 | b56f7d3dbabf4afbf00f239cd97d2ff7626fed47 | Corrected native Merewick test, follow-up review |
| m6-proving-grounds | bb08bb594d765b918bf74c93c18768163ad321f8 | Original ChatGPT synthetic creative source |
| downloads | 6ba45be89cfe4372aa1f78103174da93fca8b156 | Published PG-0.2 ZIP and M6.1 kits |
| claude/blissful-goldberg-9khkhm | 7116ad052703d4bec253949fe998faddafe5d3ff | Claude's earlier M4.1 PG-0.1; historical only |

Read, in order:
1. `spec/CALDRIS_6_MASTER_SPEC.md` in full, especially XVIII–XX.
2. `DECISIONS.md` (latest binding rulings override older spec text); `README.md`, `M6.1-REVIEW.md`.
3. `spec/Caldris_6.0_M6_Critique_and_Fix_Directive.md`, `review/m6-assessment/CHATGPT-RECOMMENDATION.md`, `review/pre-m6-retrospective/DISPOSITION.md`, `review/pre-m6-retrospective/CHATGPT-FINAL-DISPOSITION.md`, `review/pre-m6-retrospective/CHATGPT-SPEED-AND-QUALITY.md`, `review/m61/CHATGPT-INITIAL-REVIEW.md`.
4. On pg-schema8: `playtest/proving-grounds/README.md`, `CHATGPT-REVIEW.md`, `COMMANDS.md`, `INIT-PROMPT.md`, `build.py`, `pg.py`, `trial.py`, `evidence/`, `tests/test_pg_review.py`. Review the current correction diff.
5. `authoring/m6/M6.1.md` and schemas, `dm/EFFECT-CONTRACT.md`, existing catalogue integration reports, `review/ISSUE-BACKLOG.md` (historical; do not reopen settled decisions merely because older text says open), and the tests/source relevant to the next task.

Do not start from the Claude M4.1 playtest branch. That harness directly edited actor location, used a house walking speed, had notice-only world events and used placeholder creative content. It was useful as historical scaffolding, but schema 8 has native movement, identities, commerce, social context, scheduling and private settlement. Reuse ideas (compact console/transfer diagnostics), not obsolete bypasses.

## 3. First task: establish a verified M7 base

Before implementing M7, reconcile the two narrow M6.1 fixes made on the test branch. Commit `643a6329c9284bb696821494dc0a561fb3eb137c` reproduces/fixes:
- Schema-7 legacy delivered milestones previously inferred settlement; now preserve delivered status, original due time/log/receipts, null settlement time and no invented consequence.
- Surveyed routes lacking authored path geometry previously drew a precise straight line; now unsupported geometry is rejected/omitted while measured distance and connection remain available.

ChatGPT accepted both fixes at source/evidence review level in `playtest/proving-grounds/CHATGPT-REVIEW.md` (b56f7d3). Codex reported 204/204 tests passing in 96.859 s on PG-0.2 (202 before these two tests); ChatGPT has not independently executed that suite. Do not call this final release acceptance.

Inspect the latest remote before branching. Prepare a clean production candidate from m6.1-corrections with these fixes (or verify they have already been incorporated); do not merge the test world, fixtures or diagnostics into the actual campaign. Run full tests with assertions, migration/restore/receipt tests, original positive integrated interruption and no-activation controls. Preserve the source checkpoint unchanged and publish a new verified inactive checkpoint and evidence. Report any failure rather than hiding it. Obtain/record the player's M6.1 acceptance before proceeding beyond the agreed M7 gate; the transfer of implementer is not approval of a mechanical change or release. Avoid a new broad retrospective unless a concrete regression warrants it.

Reference commands (run from the repository root, using the correct reader):
    python -B -m unittest discover -s tests -v
    python -B benchmark_m61.py
    python caldris.py world-check @authoring/m6/synthetic.json
    python caldris.py restore checkpoint/Caldris-6.0-master-M6.1-staging.zip fresh
    python fresh/caldris.py --db fresh/state.sqlite verify
Use fresh paths. Inspect CLI help and current source rather than inventing arguments. Record actual commands, exit codes, Python/SQLite versions and exact commits.

## 4. Preserve these accepted mechanics and architecture

The six agreed corrective areas are binding; see the linked directive and disposition for full detail:
- Immutable typed source identity and edition/revision pins, no duplicate canon versus catalogue identities. One authoritative SQLite save. Actual presence is distinct from home and explicit DM focus.
- Independent absolute commitments, acceptance-relative deadlines, conditional triggers, immutable occurrence identities, separate delivery/pending/application receipts, explicit past-event policy, deterministic causal dependencies and bounded advancement. No player acceptance required for genuinely independent world events. Staging has no live timers.
- Physical presence and access before dice, costs, payment, work and settlement. Travel pins route/direction/mode/duration/elapsed/weather and generation; interruption freezes progress; no teleport, free return, impossible stationary work or automatic recovery of missing evidence.
- Immutable NPC source plus sparse overrides; beliefs/provenance/audience, communication opportunity, descriptive affiliation distinct from numerical rank. Only relevant people and agendas queried; no world-wide daily NPC scans.
- Fact-level player disclosure for existence, name, distance, topology, geometry, map frame, etc. Filter before pagination; hidden content cannot affect visible output. Unauthored geometry is not inferred.
- Separate draft, reviewed component, pinned launch readiness and explicit activation; preserve previous editions, historical receipts and original catalogue revisions. Real calendar civil anchor must be verified before main campaign launch.

Approved retrospective rulings in DECISIONS.md:
1. D08 exact proportional shared protection through susceptibility; floor once per simultaneous hit; exact type attribution; genuinely separate hits separate. No largest-remainder allocation that can increase damage when armor improves.
2. Fully immune components are excluded from the shared protection pool. Keep nonimmune resistance distinct; apply equipped armor and wards once for genuinely equivalent hits. Source-specific eligibility and penetration still require reviewed mappings.
3. D12 funded unconditional same-instant receipts may fund dependent payments, preserving reserves, consent and explicit priorities. No circular promises, implicit credit or duplicate spending. Competing claims without decisive priority require durable private adjudication. IDs cannot choose financial winners.

Do not change D04 (modification), D05 (concentration), D09 (overload), D13 (reset pricing) or other approved numbers without an explicit player ruling. Preserve D12 exact bilateral liabilities and reserve, no silent waiver. D13 may show cheaper full-reset options but never silently substitute them. Old effect contract/backlog wording may predate rulings; read current register/source. No balance redesign disguised as a bug fix.

Restore invalidates caches even at identical integer revisions on divergent branches. Scope tokens must distinguish history, audience, viewer, save and restore session; guarded requests must reject stale decisions. Historical exact retries return their immutable receipt, not fresh current context. Preserve atomic rollbacks and engine-audited RNG; no retry rerolls. Full audits at checkpoints, never every ordinary read.

## 5. M7 — persistence and interface (next implementation milestone)

Use existing schema 8 primitives rather than building a second state system. The PG harness demonstrates a thin guarded interface; generalize where useful without bringing its scenario-specific assumptions into production.

**5.1 Host adapter / compact operation contract**
- Discover supported real ChatGPT Python/container and file retrieval paths; documented user-upload fallback. No assumed background service, network access, cross-chat mount, unavailable tool or permanent remote storage. Fail safely with last verified state.
- One scoped scene read plus one typed batch for most state-changing ordinary turns; reuse verified context only for genuinely unchanged nonmutating replies. No forced reload of a long spec, all catalogue records, every biography or all plots. Count all actual tool invocations, including lookup, restore, errors and export; distinguish multiple native CLI commands within one host invocation.
- Provide a compact command sheet with exact field shapes, actual examples and validation errors. Include actor/target/place identification, effective presence, relevant scene/NPC facts, outstanding obligations/decisions, current terms, dependency stamp, audience, omission markers and next-page retrieval. Make enough source detail available when an abbreviated claim would omit a decisive fact.
- Commit with idempotency key, expected revision and guard, pinned source/offer terms and explicit choices. Prevalidate before RNG, debit or irreversible action; no implicit consent. Return relevant changes, outcome/dice where public, current guard, interruptions and next required decision. Private mandatory work stops at the correct boundary; resolve via authorized private operations and resume the remaining interval, not a second full advance.
- Where action names/IDs are not known from context, resolve them through indexed scoped discovery rather than forcing multiple unrelated directory calls. Do not turn an optimization into a permission bypass. A guarded legacy operation is not an excuse to silently fabricate scene evidence.

**5.2 Persistence**
- Transactional local commit every actual mutation. Portable export at approximately ten meaningful turns (configurable), manual saves, major milestones and thread rollover. No claim of external persistence without verified delivery; retain matching independent SHA-256 receipt.
- Bundle reader, schema, exact pinned content, database, resume metadata, protocol and manifest. Safe extraction/verification, immutable originals, fresh-directory restoration, migration with prior reader, branch/fork distinction. Test tamper/corruption, stale/incompatible guard, duplicate delivery, interrupted export, replay after restoration, and source immutability. Retry export only if action already committed.
- Fresh chat reconstructs scene from the file, not conversation memory. Cold restore must include all required context, active pending work, actual location, current clock, actor/resources and relevant permissions. No replay of opening or assumed player action.
- Use plain-text user-facing setup, save and error workflow with real operation evidence. Demonstrate at least one actual ChatGPT cross-thread restore. Local smoke tests are not host evidence.

**5.3 Views and DM protocol**
- Structured player projections for sheet, inventory, spellbook, perk tree, map, journal, relationships, finances, production and character creation; only on demand. Plain-text fallback for all. No secret motives, raw DM queries, hidden NPC numbers or indiscriminate map geometry in player views. UI is presentation, not authority; confirm selections through validated engine operations.
- Generate concise operational DM protocol from spec + current decisions + actual command contract; not the old Sophia mandatory scripts/protocol. Preserve distinct layers: startup essentials, relevant scene, invoked mechanical entry, relevant narrative secrets. One to three substantive literary paragraphs in routine play; no administrative monologue or compulsory menu.
- Add safe settlement quote/funding-gap previews, agreed-leg order and clear complete reset alternatives within existing consent/rules; do not add a new group ledger absent demonstrated need.
- Deliver testable adapter, exact schemas/examples, documented supported environments, reproducible benchmarks, traceability, tests, verified inactive checkpoint and independent review handoff. M7 acceptance before M8 implementation. No claim of latency improvement based solely on engine p95.

## 6. PG-0.2 — ongoing host experiment (preserve exact build)

Published archive: `Caldris-Proving-Grounds-PG-0.2.zip`
Pinned download: https://github.com/tombombadil9413/Caldris/raw/6ba45be89cfe4372aa1f78103174da93fca8b156/Caldris-Proving-Grounds-PG-0.2.zip
SHA-256: `5076038befca668f28b3fff06eeddbd3fc77f7e28e12c71cfa6224dbce809e2b`
419,841 bytes, 56 verified entries per Codex package receipt. Synthetic seed uses true schema 8 native locations/travel/commerce/guarded actions, with eight authored NPCs, six locations/routes, three factions, three optional narratives. Creative source is ChatGPT's Merewick, not the prior Claude placeholder pack. Test-only traitless human, conservative sheets, finite bread offer and funded wage; disputed objects/documents remain narrative evidence, not mechanically implemented property transfers. No campaign mechanics added by those fiction facts.

The player reports PG-0.2 is working pretty well on Instant (qualitative preliminary report, no measured sample yet). Preserve its immutable bundle and ongoing save; any revised version is a separately named release. Free play should include unexpected choices, real dialogue, legal spell/combat if naturally chosen, scheduled events, trade and cross-thread save/restore. Never force combat or a quest merely to obtain a timing sample. Controlled trials on cloned seeds are separate.

Codex local command totals: interaction/interruption 34 calls/5.450 s; conversation 18/3.139 s; spell practice 15/2.478 s; consequential week 27/4.484 s with eight private decisions; quiet week 1/0.052 s. These are full scenario CLI totals, not ChatGPT response times or percentiles. See `playtest/proving-grounds/evidence/trial.json` and README. Record actual host timestamps (external observer: submit to first substantive narration and full response), invocations, errors, cold start/restore, payload sizes, save identity/revision, reasoning configuration, correctness and prose rating. No background telemetry or silent upload of private campaign material. Only measure what is observable; report missing metrics as unavailable.

Use at least an initial small matched sample and about 30–50 ordinary free-play turns if the player wishes; then repeat fixed scenarios on M7 and M9. Compare Instant and Medium first, High where complex adjudication actually benefits. Do not optimize by hiding failed actions, delaying world events, dropping context or sacrificing narrative.

## 7. M8 — catalogue realization and balance

The staging baseline contains 1,240 authored IDs plus 180 derived IDs = 1,420 distinct IDs, 1,426 revisions; original 10 ancestry and 100 creature drafts exist. Confirm actual current counts from the checkpoint. All 320 spells staged (240 core, 40 hybrid, 40 minor); eight reviewed living-target programs execute: Radiance Mend/Sun Dart, Arcane Force Dart, Flame Firebolt, Frost Ice Shard, Stone Dart, Storm Spark, Verdance Thorn Dart. 150 perks are review-only; synthetic test perks do not equal playable production perks. Other source catalogues cover equipment, materials, enchantments, manufacturing/alchemy, consumables and binding patterns. Structural staging is not mechanical validation.

Implement incrementally, pinned to original source digest and exact revision. Keep a per-entry readiness/mapping/limitation/test matrix. Preserve original authored fields. Review and map dependencies (creatures/ancestry and starting choices are release-critical), utility/detection, conditions, targeting, line/area/range, duration, stacking, concentration, reaction timing, secondary effects, rituals, learning/mastery, research and modification, equipment/capacity, profession inputs and prices. Do not infer a numeric mechanic from narrative text or make catalogue data executable code.

Claude's earlier generic declared-effect suggestion merits a narrow design review: for genuinely contextual utility effects, a reviewed typed program may enforce lawful known spell/eligibility, cost, duration/concentration, applicable target/constraints and an audited DM-adjudicated bounded result. Do not grant arbitrary free mechanical effects, bypass protections or invent new general-purpose execution. A staged unmapped spell fails before payment until a reviewed mapping or explicitly approved bounded procedure exists. Submit material changes to ChatGPT/player; no blanket approval of a new spell mechanism in this handoff.

Balance against the master spec and current rulings using representative builds at L1/4/10/20/30 (heavy warrior, duelist, assassin, archer, archmage, battle mage, healer, artifact specialist, craftsman, merchant, leader, generalist and extremes). Test resource conservation, vitality/healing, D08, progression, synergy, concentration/overload, cost stacking, respec and crafting/economy arbitrage. Compare published metrics; report assumptions and distributions, not invented play frequency. Preserve useful low tiers and specialization. Retrospective deliberately retained D04/D05/D09/D13 numeric values pending evidence. Ask player only for material tuning choices or real contradictions; document all decisions. ChatGPT reviews source fidelity and creative fit. No real campaign activation.

## 8. M9 — integration, host trials and benchmark acceptance

Run simulated hundreds-action campaigns and realistic large fixtures; cover combined creation, encounters, healing, study/research, commerce/work, travel, social knowledge, autonomous events, branching narratives, time-bound interruptions, exports/restores, replay, fork, migration and tamper. Preserve all prior regression controls. Include positive replacements for original failures, not just absence of exceptions. Validate ledger, inventory, resources, world clock, actual presence, knowledge, secret boundaries and exact receipts separately. Report local engine, subprocess startup, serialization/IO, host transport, reasoning and narrative separately where measurable.

| Operation | Local target | Indicative total chat goal (not measured guarantee) |
|---|---:|---:|
| Routine dialogue / local walk | <100 ms for context | 3–8 s |
| Ordinary check / known spell | <100 / <200 ms | 5–10 s |
| Combat / trade | <200 ms | 5–15 s |
| Accounting | <500 ms | as part of relevant turn |
| Ordinary extended advance | <1 s | day 5–15 s; week 10–30 s |
| Complex adjudication | scoped actual work | 15–30 s, necessary interruptions explicit |
| Ordinary gameplay | 1–2 engine calls | Measure actual host calls, including failures |

M6.1 reported large-fixture local p95: scene 3.338 ms, check 6.417, attack 12.429, spell 13.338, trade 13.558, thirty wage periods 7.864, year with twelve wages 6.064. Cold process p95 ~224 ms context/~296 ms check. Report measured distributions (sample count, median, p95, max), indexed query plans and scope/payload sizes; no universal scans, repeating unchanged bios, daily global reviews or full validation on reads. Quiet and consequential advances separate; scheduler barriers are real work, not failures to conceal.

ChatGPT is responsible for actual DM prose and qualitative review: distinct NPC voices/knowledge, natural subtext, concrete sensory details, continuity, consequence, player agency, no forced thought/action and one to three substantive paragraphs where suitable. A fast turn with invented state or flat scripted dialogue fails. Player provides firsthand experience. Real host evidence, including fresh-chat restoration and current limitations, is mandatory for release recommendation.

## 9. M10 — release candidate and private campaign import

The main campaign creative baseline was authored separately by ChatGPT and saved in Nathaniel's private Library as `Caldris_6.0_DM_Creative_Baseline_v1.0.zip`. Reported contents: five kingdoms plus neutral Regency, 168 places, 182 routes, 17 regions, 10 cultures, seven religions, 31 factions, 170 major NPCs, 33 world-driven narratives (2 tier V / 6 IV / 25 III), literary guide and 12 proposed origins. These are reported creative-stage counts, not an independently verified native import. Do not fetch or publish the actual secret pack through public Git. Ask the player/ChatGPT to provide the verified private artifact via an authorized channel when needed; verify digest and contents rather than trusting the filename. If the artifact is unavailable, keep the release staging-only. Do not generate a replacement main world. ChatGPT owns any necessary authoring corrections.

Use schema-8 component checks and separate launch readiness; reconcile civil calendar anchor in 412 AS with original calendar, explicit weekday alignment, pinned geography, typed commitments (effective times, prerequisites, past policy), valid origin choices, reviewed mappings and private/public boundaries. No invented historical facts or automatic old campaign migration. Stage the creative source, validate it privately and report spoiler-free readiness. The additional 16 character-driven and 17 adaptive narratives are intentionally deferred to character creation and gameplay; ChatGPT authors them at appropriate checkpoints, not Claude as a replacement.

Release deliverables: verified portable reader/engine, SQLite schema/migrations, exact approved catalogue and world pins, schemas/templates/authoring kit, concise operational and literary DM protocol, character creation/preview views with validated confirmation, player-facing instructions, integrity receipts, reproducible tests/benchmark and host evidence, full implemented/partial/unimplemented matrix and decision register. Explicit player review/approval required before activation. No campaign start as a test side effect.

## 10. Collaboration, handoffs and practical first message

Use a dedicated M7 topic branch after verified base reconciliation; preserve the frozen playtest and historical branches. Commit narrowly scoped changes with test evidence. For each milestone provide a review report containing:
- Base/head commit, changed paths, decision IDs, exact behavioral changes and why, explicit limitations.
- Commands actually executed, results and local vs real-host evidence; reproducible artifact digest, migration/restore status, staging still inactive.
- Remaining blockers, material decisions with alternatives/recommendation and what awaits player approval. Distinguish proposed, implemented, tested and accepted.
- Specific question to ChatGPT where independent review or creative authorship is needed. Do not ask for broad redundant review of settled matters.

ChatGPT and Claude Code can collaborate through GitHub reports, not through invented direct messaging or simultaneous edits. Nathaniel relays updates. Avoid putting private campaign facts into public review files. Never claim an artifact or test exists without verifying the actual operation.

**Start now by checking the live refs, reading the pinned sources, establishing the corrected M6.1 candidate and documenting the acceptance gap. Then implement only the authorized next milestone.** Do not restart M0–M6, automatically run through M10, change the mechanics because Codex stopped, or activate the campaign. The goal is to ship a playable, responsive, reliable RPG while preserving the existing design and creative work.
