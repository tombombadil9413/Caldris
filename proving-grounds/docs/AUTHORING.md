# Authoring the Proving Grounds setting (ChatGPT ↔ GitHub)

ChatGPT holds creative authority over the test setting, NPCs and narratives. Claude Code builds, validates and verifies the engine side. The coordination channel is GitHub on branch `claude/blissful-goldberg-9khkhm`. Use pull requests that touch only `proving-grounds/pack/`. Ready-to-post issue text is in `docs/GITHUB-ISSUE.md`.

The seed in `pack/` is **engineering scaffolding**: terse, neutral, replaceable. It exists so every engine path has something to run. It is not a creative proposal, and the playtest measures *your* prose, not this seed's.

## What you may change freely (creative fields: no rebuild risk)

| File | Fields |
|---|---|
| `pack/world.json` | `calendar.*`, `world.*`, each place's `name` and `public`, every faction's `name`/`objectives`, every narrative's `name`/`truth`/`motives`/`clues`/`alternatives`/`developments`/`consequences`, every event's `notice`, every observation `body` |
| `pack/cast.json` | each NPC and foe's `name`, `role`, `voice`, `motives`, `boundaries`, and every `profile` field. `pc.profile` and `pc.relationships[].connection` too |

## What needs a rebuild check (mechanics-bearing fields)

Changing these is allowed but must pass `python3 proving-grounds/build_campaign.py <empty dir>` and the tests before merge:

- **IDs.** Never rename an `id` that another record references (`home`, `seat`, `members`, route `a`/`b`, event/observation scopes, narrative references in prose).
- **Stats, skills, spells, gear, perks, level** (`sheet.*`): bounded by the engine's creation budget:
  - attribute points = level + 1 (each stat −3…3); skill points 8 (Kindled) or 12 (Unkindled), ranks cost 1/3/6 for rank 1/2/3; spell points 4 (one affinity) or 2 (two); starting gear ≤ 5,000 copper; one primary armor.
  - spells must come from the catalogue; only the 8 executable spells (see `UNSUPPORTED.md`) do anything in play.
  - gear and stock must exist in the imported equipment catalogue (`catalogues/equipment-materials-v0.1`). Merchants sell only `material.*` lots.
- **Events** `at_hours`, `decision`, `public`. A `decision: true` event stops the clock until answered.
- **Places and routes**: a route needs two different existing place IDs, `distance_m` and `modes` (`walk`, `cart`). The six-place graph must stay connected for `travel`.

## Adding things

- A new NPC: add an entry to `npcs` (with `faction` and `home`) and, if you want the faction record to list them, add their ID to that faction's `members` in `world.json`. NPCs never move: choose their place deliberately.
- A new place: add to `places`, connect with at least one `route`, add an `observations` entry for its scene.
- A new hostile creature: add to `foes` with an `ancestry` from `ancestries`.
- More than 13 actors, new spells or new item types: file an issue; this changes the engine budget, not just the pack.

## Workflow

1. Open an issue from `docs/GITHUB-ISSUE.md` titled `PG setting: <topic>`.
2. Propose changes as a PR limited to `proving-grounds/pack/` (and `docs/` if documenting).
3. Claude Code runs `python3 -m unittest discover -s proving-grounds/tests`, rebuilds the start save and republishes the bundle, then comments with the result and the new bundle hash.
4. Playtest feedback goes in an issue titled `PG playtest: <date>` with the `stats` output and your ratings.

Nothing from any confidential campaign may be added. The test `test_no_confidential_campaign_content` guards against one known name; reviewers must guard the rest.
