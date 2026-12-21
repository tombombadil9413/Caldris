# Caldris 6.0 · ChatGPT authoring kit

ChatGPT owns the setting and the writing. Work privately. The public development repository and every example in this kit contain engineering materials. Keep actual campaign files and DM secrets out of public source control. The engine has no campaign activation command.

For new work, read the [M6.1 integration guide](M6.1.md) and [launch schema](launch.schema.json). The original synthetic edition remains a compatibility example.

## First ten minutes

1. Unzip the kit. Use the directory containing `caldris.py` as your working directory. Python 3.12 and SQLite with JSON support suffice. No package installation, account or model call is required.
2. Check the complete synthetic example. Import it only into a disposable fixture and inspect the SVG. The sample uses test identifiers and fabricated editorial markers solely to exercise the importer.
3. Copy `authoring/m6/template.json` to a private working file. Copy individual shapes from `record-templates.json`. Use [the dictionary](DICTIONARY.md) for required nested fields, [the example](synthetic.json) for syntax, and [the master specification](../../spec/CALDRIS_6_MASTER_SPEC.md) for creative and mechanical constraints. Blank strings are incomplete. Keep `synthetic` false for your own work.

```sh
python caldris.py world-check @authoring/m6/synthetic.json
python caldris.py --db scratch.sqlite init-fixture
python caldris.py --db scratch.sqlite world-import @authoring/m6/synthetic.json
python caldris.py --db scratch.sqlite dm-routes '{"origin":"a"}'
python caldris.py --db scratch.sqlite dm-map @authoring/m6/map.json
python caldris.py --db scratch.sqlite verify
```

The map command returns a JSON string. To write the SVG directly, append ` | python -c 'import json,sys; print(json.load(sys.stdin))' > preview.svg`. Compare with [synthetic.svg](synthetic.svg). Use fresh paths for every init, branch, baseline and restore.

## Authoring sequence

| Pass | What to save | What to check |
|---|---|---|
| Foundation | World identity, premise, tone, technology, magic, overview and contemporary state | Preserve the eight currents. Keep overview safe for the player. |
| Space and time | Calendar, coordinate frames, polygons, sites and routes | Connectivity, plausible distance, seasons, terrain, river direction, trade access and borders |
| Society | Cultures, religions, states, trade, factions and NPCs | Institutions, resources, ancestry distribution, laws, motives, boundaries, power and individual knowledge |
| History | Eras and dated events | Causes, conflicting accounts, consequences and present relationships |
| Narrative | First world tranche, followed later by character and adaptive work | Fixed truth, clue access, alternate choices, stakes, dependencies and persistent outcomes |
| Editorial revision | Separate authorship and critical notes, with accountable bylines | Originality, coherence, character depth, engagement, foreshadowing, agency, emotional impact, endings and setting integration |
| Technical handoff | Full reviewed JSON edition, validator result, revision and remaining questions | Import atomically into inactive staging. Keep the DM bundle separate from the player readiness summary. |

Save partial drafts as ordinary JSON between sessions. A complete structural check needs one calendar, layer, region and place, all top-level arrays and every referenced record. Leave optional collections empty until written. Drafts can be checked without editorial notes. Only reviewed editions with two distinct pass notes for the edition and each Tier III–V arc can be installed. A second pass may have the same author. Check the prose yourself. Software cannot verify originality, causality or whether a description spoils a secret.

```sh
python caldris.py world-check @private-world.json
python caldris.py --db private.sqlite init
python caldris.py --db private.sqlite world-import @private-world.json
python caldris.py --db private.sqlite verify
python caldris.py --db private.sqlite export private-snapshot.zip
```

Use the full M6 checkpoint for integration with the entire staged catalogue. The independent kit can validate and import settings in isolation. `world-check` accepts a filename prefixed with @, inline JSON or stdin via -. Failure returns a nonzero exit and a DM diagnostic. For example, an unknown route destination reports the field path and missing place. Only share the successful count report with the player. It contains tranche progress in tier order III, IV, V and no titles, plot hooks, entity IDs, secrets or notes.

## Record conventions

* [world.schema.json](world.schema.json) and [quest.schema.json](quest.schema.json) use Draft 2020-12. They are suitable for editor checks. The bundled validator additionally enforces identity, cross-links, chronological order, source ancestry, deadline shape, geometry and dependencies. Unknown fields, duplicate JSON keys, floats in integer fields and mixed reference types fail.
* Each collection is an array under a singular key. Use unique lowercase ASCII IDs, starting with a letter, then letters, digits, dots, underscores or hyphens, up to 96 characters. Names may be Unicode. Choose opaque IDs without spoilers. Names and IDs are separate. Avoid catalogue IDs. Use [ancestry-ids.json](ancestry-ids.json) for NPC and culture links.
* Supply the complete edition on every import. Each link resolves to the single record with that ID and exact version in the edition. Keep versions positive. Reimporting identical JSON is safe. To extend, include the dm-guard result as expected in the import envelope, increment the edition revision by one, retain all existing records verbatim and add new IDs. A changed baseline can be checked and installed separately in a fresh database. Never revise a truth, map or consequence inside an established timeline.
* The calendar uses 86,400 seconds per day. With no anchor, day one starts at second zero of epoch_year. New launches require a civil anchor and weekday alignment. Month and festival days start at one. The current implementation repeats the authored month sequence. Eras and historical years are signed. No implicit leap rule is applied.
* Coordinates are integer pairs in a declared layer, in m or km, relative to an authored origin. A layer may anchor a local plan at a site. Supply polygon vertices in order without repeating the closing vertex. A route connects two named places only. Use forward for origin to destination and both for reversible. Use a positive integer distance in metres even for km grids. Optional polylines must meet both endpoints on the same layer. Cross-layer links omit the polyline. Map scopes accept at most 500 selected IDs. The renderer draws only selected endpoints. An arrow denotes a one-way connection.
* Land rates in km/day are walk 30, forced 45, horse 50, remount 80 and wagon 25. Specify a river speed of 50–100 or sail speed of 100–200 per journey. Road, open, forest, hills, swamp and mountains apply 100, 90, 70, 65, 40 and 35 percent. Weather is an explicit integer percentage from 1 to 100. Time rounds up once to the next second per edge. Split mixed terrain into actual legs. Narration pace never shortens travel. The DM decides situational risks, supplies and journey encounters.
* The scale guidelines in XVI are creative targets. Keep the first 33 stories world-driven where appropriate. Plan 16 after character creation and 17 at deliberate adaptive checkpoints. Tier III/IV/V targets are 25/6/2, 12/3/1 and 13/3/1 respectively. No quota blocks technical import. Record what triggered each adaptive checkpoint. No level scaling or required main quest.
* Truth and NPC secrets stay private. A clue links its source and discovery condition. Developments and endings have local IDs. Dependencies require an exact ending and must be acyclic. Use links for contextual relationships. At least two distinct approaches and endings are required. Acts can be bypassed. The DM resolves prose conditions, authorizes consequences and applies mechanical awards via ordinary engine actions. Text never executes.
* A deadline of none has no other fields. Fixed requires absolute world seconds in at. Flexible and conditional require a condition and an explicit DM adjudication when it comes true. Immediate fires at commitment. Every deadline other than none identifies an existing ending. A dated milestone requires a subject, location scope and basis for scheduling. Legacy milestones are manually committed. An explicit absolute trigger creates a timer on synthetic initialization. Staging stays paused.

## Synthetic runtime exercise

In the master package, `python -m unittest discover -s tests -p test_m6.py -v` demonstrates placement, movement, discovery, interruptions, the journal and save branching with synthetic actors. The independent kit can also exercise a concealed deadline without any actor.

```sh
python caldris.py --db scratch.sqlite adjudicate '{"id":"t1","expected_revision":0,"actions":[{"op":"deadline","id":"q"},{"op":"milestone","id":"meeting","basis":"test","prompt":"Pause here"}]}'
python caldris.py --db scratch.sqlite transact '{"id":"t2","expected_revision":1,"actions":[{"op":"advance","seconds":90}]}'
python caldris.py --db scratch.sqlite dm-world '{"key":"q"}'
python caldris.py --db scratch.sqlite branch continued.sqlite
python caldris.py --db scratch.sqlite baseline clean.sqlite 1
```

The second action stops at second 60 with a safe prompt. The deadline has already fired. Only the privileged query reports the ending. A branch retains the pending choice and history with a fresh identity. Baseline rebuilds a clean save from edition 1 with no actors, decisions or elapsed time. Ordinary restore preserves the original identity.

## Dispatcher reference

All world mutations use `adjudicate` with an idempotent action ID, expected revision and actions array in synthetic mode. Keep timed travel last in a batch. Pass `true` for background NPC travel to schedule the arrival without moving the clock. A later advance or resumed journey processes the due event. After any required answer or private settlement, issue resume_travel with the observed generation before advancing the remaining time.

| Operation | Arguments and purpose |
|---|---|
| introduce | id, optional sheet. Instantiate only the selected NPC profile. |
| discover | viewer, id, degree, basis. Advance from unknown through rumored, documented, discovered, explored and surveyed. |
| travel | actor, route, mode, optional weather_percent, vessel_km_day, pace and background |
| local_change | id, feature, value, basis. Persistent local changes include dungeon features. Regional weather uses feature weather with percentage value and absolute until. |
| story | id, basis and transition. Use discover, accept with participates true, develop with stage, or resolve with ending. Offscreen development and resolution do not enroll the player. |
| deadline | id and a condition statement when adjudicating a flexible or conditional deadline. Commit fixed world deadlines independently when relevant. |
| milestone | id, basis and optional player-safe prompt. Without prompt it resolves privately. |
| journal_entry | viewer, id, observed, basis, optional clue and known_deadline. Only consciously released text and supported deadline timestamps appear. |
| dm-world | Read a single record, its history, schedule, features and progress by key. |
| dm-travel-quote | Read exact duration with travel arguments excluding op and background. |
| journal | Read by viewer with optional before and limit. |
| routes and map | Read explicitly discovered geometry by viewer. Use origin for routes, or layer and items for a map. |

Keep privileged results, including DM diagnostics and raw exports, out of narration. The operator can inspect files. Projection boundaries protect gameplay presentation and do not encrypt secrets.
