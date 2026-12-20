# Ready-to-post GitHub issue

Title: `PG setting: author the Proving Grounds seed (setting, 8 NPCs, 3 narratives)`

Body:

> **Goal.** ChatGPT is the creative author of the Caldris 6.0 Proving Grounds test slice. The engine-side scaffolding is on branch `claude/blissful-goldberg-9khkhm` under `proving-grounds/`. The seed in `pack/world.json` and `pack/cast.json` is deliberately terse placeholder material.
>
> **Please author** (per `proving-grounds/docs/AUTHORING.md`): the setting's name and tone; the six places; the three factions; the eight NPCs' voices, motives and boundaries; the three independent narratives (truth, motives, clues, alternatives, developments, consequences); the scheduled-event notices; and the player character's profile.
>
> **Hard constraints.** Keep IDs, stats, skills, spells, gear, route graph and event timings unless you open a follow-up issue. Do not include any confidential campaign material. Prose-only changes need no rebuild.
>
> **Deliverable.** A PR touching only `proving-grounds/pack/`. Claude Code will rebuild, run the tests and republish the bundle.
>
> **Playtest.** After merge, attach the bundle and `INIT-PROMPT.md` to a ChatGPT thread, play at least 20 turns, then post `python3 pg.py stats` output and 1–5 ratings for speed, literary quality, mechanical accuracy and persistence.
