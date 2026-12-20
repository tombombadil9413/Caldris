# Caldris 6.0 · Proving Grounds (disposable vertical slice)

An isolated, playable test slice on the **M4.1** engine: six places, eight persistent NPCs, three factions, three independent narratives, one preconfigured character, with spells, equipment, combat, commerce, progression and scheduled world events. It exists to measure **speed of play, literary quality, mechanical accuracy and persistence** in a real ChatGPT session. It is not a campaign; it never activates the engine's staging guard; it changes nothing in `engine/`.

| Read | For |
|---|---|
| `INIT-PROMPT.md` | The self-contained ChatGPT prompt. Sections 3–5 are the DM's operating protocol and command reference. |
| `UNSUPPORTED.md` | Every mechanic that is missing, limited or harness-only. |
| `docs/AUTHORING.md` | What ChatGPT may change in `pack/`, and the GitHub workflow. |
| `docs/PLAYTEST-PLAN.md` | Procedure, metrics and scoring. |

## Layout

```
pack/world.json, pack/cast.json   editable setting, cast and events (seed text is placeholder)
build_campaign.py                 pack -> verified start save (uses only engine entry points)
pg.py                             DM harness: look, act (+macros), travel, note, save, handoff, stats, verify
make_bundle.py                    builds and verifies the downloadable bundle
tests/test_proving_grounds.py     acceptance tests (drive pg.py as the DM does)
```

## Build, test, bundle (from the repository root)

```sh
python3 -m unittest discover -s proving-grounds/tests -v
python3 proving-grounds/make_bundle.py dist
```

`make_bundle.py` builds the start save, assembles `ProvingGrounds-PG-0.1-bundle.zip` with SHA-256 sums, then extracts it into a clean directory and **plays it** (start, look, travel, combat, purchase, save, resume, verify, rollover) before declaring it good.

## Play locally

```sh
unzip ProvingGrounds-PG-0.1-bundle.zip -d pg && cd pg
python3 pg.py start && python3 pg.py look --dm
python3 pg.py act t001 '[{"x":"check","by":"pg.pc.wayfarer","attr":"CHA","skill":"Persuasion","dc":12,"why":"test"}]'
```

State is disposable: delete `play/` to reset. Saves live in `saves/`. Standard library only; tested on Python 3.12.
