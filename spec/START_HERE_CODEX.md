# Caldris 6.0 — Codex handoff

Read `CALDRIS_6_MASTER_SPEC.md` in full before making changes. It is the consolidated player-approved design baseline, not an implementation. It supersedes conflicting previous briefs. Sophia is retired; create no migration or continuation. Preserve old files separately.

## First assignment

1. Inspect any existing candidate engine only to identify reusable components and mismatches. Do not assume it is approved.
2. Produce a rule-to-module/test traceability matrix covering I–XIX and amendments. Identify missing or conflicting details using the decision register. Propose resolutions for affected mechanics; do not silently change rules. Proceed on unblocked work.
3. Build the portable Python/SQLite foundation and central dispatcher, atomic state changes, idempotent transactions, audited dice, indexed clock/due events, scoped context retrieval and verified exports. Follow milestone order in XX; test each milestone.
4. Build data schemas, authoring templates and importers so ChatGPT can create catalogues and authored worlds without changing engine code. Use clearly labelled synthetic fixtures for testing. Do not invent the final 240 spells, 150 perks, other final catalogues, or a new campaign on behalf of ChatGPT.
5. Preserve ordinary gameplay target of one or two engine calls, no routine global scans, no full-world or NPC simulation. Measure real performance; separate engine execution from ChatGPT latency. The game runs inside supported ChatGPT sessions, with text fallback for UI.
6. Return actual test and benchmark evidence, versioned artifacts, unresolved decisions and a clear implementation status. Do not activate a campaign or claim untested behavior is verified.

## Source priority

Latest explicit player amendments in the master specification override earlier proposals. Provisional examples and flagged open details are not new binding rules. Ask the player for material decisions, not for permission to choose ordinary internal engineering details. Keep the engine reusable and the campaign content separate. ChatGPT is the author and DM; Codex is the implementer.
