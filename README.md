# Caldris 6.0

A text role-playing game with real rules. A program keeps the world, rolls the dice and saves the game; a chat AI plays
the narrator. It needs only Python 3.12 or newer. Build **6.0-master-M8.6**, schema 11.

The game engine is frozen. The standalone application proof of concept uses it directly. See the [CAI-01 setup and architecture guide](CAI-01.md) to run the local demo. The [original handover](handover/HANDOVER.md) records the project's history.

**To play**, read [the launch guide](BETA-LAUNCH.md). The world is in [handover/world](handover/world), and a ready kit is in
[handover/playable-kit](handover/playable-kit). Both contain story spoilers.

## Where things are

| Path | What it holds |
|---|---|
| `caldris.py`, `engine/` | The game |
| `dm/` | How the narrator runs it: [protocol](dm/PROTOCOL.md), [opponents and rewards](dm/ENCOUNTERS.md) |
| `beta/`, `BETA-*.md` | Building, checking and starting a playable kit |
| `authoring/`, `catalogues/` | Writing a world; spells and other rule data |
| `tests/` | The regression suite |
| `DECISIONS.md` | Binding rulings |
| `review/m8/RULINGS-TO-REVIEW.md` | Judgement calls the player can still change |
| `M8-REVIEW.md`, `M9-REVIEW.md` | What works, and how it holds up in long play |
| `spec/` | The master design |
| `review/history/` | Reviews of earlier milestones (M2 to M5 stay at the top because saves include them) |
| `review/`, `checkpoint/`, `evidence/` | Source catalogues, evidence and earlier builds. The tests read some of these |
| `tools/` | Old timing and review scripts |

## Everyday commands

```sh
python caldris.py --help                                        # every command
python caldris.py --db save.sqlite look '{}'                    # where the game stands
python caldris.py --db save.sqlite export saved.zip             # save, with a receipt
python caldris.py verify-restore saved.zip folder @saved.receipt.json
python -m unittest discover -s tests                            # all tests, about ten minutes
```

Resume only through `verify-restore`, with a receipt you trust. A save opens only with the engine that made it, or a later
one that lists its build.

## Rules for changes

- State changes go through `transact` or `turn`. An unclear or unsupported action is refused, never guessed.
- Catalogue data never runs as code.
- The player approves rule changes and campaign activation.
- Never put passwords or keys in Git.
