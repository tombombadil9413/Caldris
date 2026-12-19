# Caldris 6.0 · M2 character mechanics

Build **6.0-master-M2.1**, schema 2, Python standard library, SQLite. This is an engine-development checkpoint. New databases start in staging with no protagonist, world, clock origin or active campaign. No activation command exists in this milestone.

## Character gate

The character flow is enabled in synthetic databases. Staging protects the campaign approval gate. The development kit includes a runnable example, test and benchmark reports, and the M0 audit and M1 evidence as historical baselines. The current scope and open rulings are in M2-REVIEW.md.

From a newly extracted development kit:

```sh
python3 caldris.py --db example.sqlite init-fixture
python3 caldris.py --db example.sqlite import @authoring/character-content.json
python3 caldris.py --db example.sqlite transact @authoring/character-draft.json
python3 caldris.py --db example.sqlite --text draft-view fixture.actor
python3 caldris.py --db example.sqlite creator-choices fixture.actor
python3 caldris.py --db example.sqlite transact '{"id":"confirm-1","expected_revision":1,"actions":[{"op":"confirm_draft","actor":"fixture.actor","draft_revision":1,"confirm":true}]}'
python3 caldris.py --db example.sqlite --text sheet fixture.actor
```

A second edit can replace any top-level draft field, including earlier selections. Use the revision of the draft actually reviewed. Invalid or incomplete drafts can be saved and repaired. Confirmation revalidates pinned content, prerequisite dependencies, budgets and the revision. An optional suggest_start action suggests an eligible level, ancestry or place and audits the die. It leaves the draft editable. For a player-facing explanation of controls and the operation fields, see M2-REVIEW.md.

M1 transfer: restore with the M1 reader. From this build run `python3 caldris.py --db old/state.sqlite migrate-m1 new.sqlite`. A fresh destination is required. This creates a verified copy and preserves the original. An M2 portable snapshot includes the updated reader and migration schema. Resource and eligibility edge cases that depend on pending rulings are documented in M2-REVIEW.md.

## Try the normal entry points
From this directory in a file-capable ChatGPT session or a local terminal:
```sh
python3 caldris.py --db blank.sqlite init
python3 caldris.py --db blank.sqlite status
python3 caldris.py --db blank.sqlite export checkpoint.zip
python3 caldris.py restore checkpoint.zip restored
python3 restored/caldris.py --db restored/state.sqlite status
```
Keep the ZIP and external receipt together. Match SHA-256 to the trusted receipt before using bundled code. Restore requires a new directory, verifies all file digests, schema, DB integrity and resume fields. Local commits persist in SQLite; export explicitly for transfer between chats. An incompatible build needs a matching reader or an approved migration. Never invent a missing save.

For experiments in an explicitly disposable database:
```sh
python3 caldris.py --db fixture.sqlite init-fixture
python3 caldris.py --db fixture.sqlite transact '{"id":"example","expected_revision":0,"actions":[{"op":"check","kind":"skill","attribute":"AGI","attribute_modifier":1,"proficiency":2,"modifier":0,"skill":"Medicine","dc":15,"stakes":"Keep or lose the sample","public":true}]}'
python3 caldris.py --db fixture.sqlite audit example
```
Retry the exact request after interruption. Identical IDs return the recorded outcome; conflicting payloads or stale revisions fail. A transaction includes validation, rolls and all listed effects. This milestone accepts DM-declared modifiers in fixtures. Use character_check for a sheet-backed roll. Combat integration is M3. Skill checks report threshold comparison and shifted degree separately pending D01. Standard attacks report binary hit and critical base-dice flag.

## Turn and authoring contract

Read status once at setup. On entering a scene read `context '{"scope":"place-id"}'`; by default it returns explicitly player-visible observations for that scope, four at a time, with a continuation offset. Echo the returned cache token under cached on a later read. Unrelated updates preserve this token. Fetch privileged versioned content by ID via entry only when needed. An NPC's observations must be attributed to that NPC's own scope. Presence is never evidence of a private fact. The simple status/JSON views work in text-only chats.

Establish task, stakes and DC before rolling. A quiet exchange needs no roll. Dispatch one batch for meaningful consequences, using the last known revision. Narrate from committed results. Keep secret audit, authoring and entry responses in private tool output. Operate one campaign DB per branch. If a due decision interrupts a skip, wait for the player's choice before submitting answer and further time. Do not narrate unchosen actions.

| Operation | Fields in addition to op |
|---|---|
| check | kind skill/attack, attribute, attribute_modifier, proficiency, modifier, dc, stakes, public; optional skill, advantage, disadvantage |
| dice | count, sides, flat, reason, public |
| observe | id, scope, body, source, certainty, public |
| enter | place (imported stable ID) |
| schedule | id, due (absolute integer seconds), notice, decision and public flags |
| advance | seconds, last operation in a batch |
| answer | id of pending event, choice text |

Scene/content lookup and caches are read-only. The scheduler consumes only due records. The clock can jump days without per-hour updates. Notices have no implicit financial, combat or recovery effects. Those domain handlers are later work. State revision advances once per accepted fixture batch. Authoring has its own immutable entry version sequence.

The development kit includes spec, AUDIT.md, DECISIONS.md, authoring templates, synthetic tests and benchmark evidence. The smaller portable checkpoint includes only runtime, README and state. Run `python3 -m unittest discover -s tests -v` and `python3 benchmark.py` in the development kit. No network dependencies.

## Authoring
Run `contracts` for required fields and types; `authoring/synthetic.json` is a complete importable structural template. Copy records to author new data; replace fixture IDs, text and mechanical definitions. Run `import @authoring/synthetic.json` in a disposable DB. Every ID starts at version 1, updates increment by one. References pin both ID and version, including forward references in one import. Conflicting replays or missing references roll back the whole import. Authored effect clauses and narrative conditions are descriptive at M1; runtime domain handlers and editorial approval belong to later gates.

For a private authoring map run `route '{"routes":[{"id":"fixture.route","version":1}],"from":"fixture.place","to":"fixture.place-b","mode":"walk"}'`. The result includes shortest compatible route distance and an SVG preview of the selected routes. This first contract treats each route as bidirectional. Journey resolution, player discovery map and political boundaries are later M6 work. Use `context` for player-facing text. A DM may explicitly request audience dm for attributed private facts in that scope. Authoring entry, route and audit are privileged and must not be relayed as player narration.

Use the global option `--text` before the command for a plain text response. `draft` accepts level, stats (six attributes), aptitude, affinities, skill_ranks and spent_c. It previews available points without saving a character. `preview` accepts stats (unmodified natural values), xp and sxp. Skill names in the budget preview may include author-supplied trades; final eligibility is an M2 check.
