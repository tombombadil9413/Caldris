# Caldris: handover for a fresh start

Written 2026-12-25 for whoever builds the new version. Read this first, then `CLAUDE.md`.

## What we are making

> "I just wanted to build a little RPG I could play on my phone and it's become a massive headache."

A solo text RPG for one player, Nathaniel, played on a phone. An AI narrates. A small program rolls the dice, keeps the numbers
and saves the game. The world is *The Hollow Throne*. No character has been
chosen yet.

**Done means** Nathaniel finishes an evening of play and wants another one. Test counts and catalogue coverage don't measure that.

## Why we are restarting

The old engine works: 969 tests pass, and a full kit exists. But it is the wrong thing to keep building on.

- **It was built before it was played.** All 1,420 catalogue entries were made to work before one full evening of play. The only play
  on record stopped at character creation.
- **It had several authors.** Codex wrote about 38% of the engine, Claude about 62%, and ChatGPT wrote the world and many rulings.
  Work went back and forth through directives, reviews, merges and re-checks.
- **It is tangled.** 32 of its 40 modules import each other in one loop. There are 82 database tables and functions of up to 384 lines.
- **It guards against its own narrator.** Every request needs exact fields, pinned versions and declarations. That made it hard
  for the chat AI to run, and that is where play failed.

A single author fixes the second point only. The first one mattered most, and one author could repeat it. The stages below are there to prevent that.

## Settled, do not reopen

- Nathaniel decides rules and direction. One AI builds. No other AI reviews, directs or commits.
- Play happens in ChatGPT, on a phone. It is cheaper, and he prefers its chat.
- Python standard library only. ChatGPT's sandbox can vanish at any time, so the save must be a file the player downloads.
- No fudged or invented dice. No enemy scaling. No forced main quest. Death is final. The narrator never speaks or acts for the player.
- Six attributes, no classes, eight magical currents. Core rules are in `rules/CORE-RULES.md`.
- The narrator never shows world secrets to the player. The world files may live in the repository.

## What to reuse

| Take | Where | How |
|---|---|---|
| Core rules | `rules/CORE-RULES.md` | Build from this. It already includes the later rulings |
| Catalogues | `data/*.json` | 1,439 entries as plain JSON, one file per kind. Load only what a stage needs |
| Worked-out effects | `mechanics` inside each entry | What each spell, perk or creature does, as numbers. **The most valuable part of the old work** |
| Dice and pools | `code/resolution.py` | 109 lines, needs nothing else. Use it or rewrite it |
| ChatGPT start and resume | `code/old_host_session.py` | For ideas only: how the old kit unpacked, saved and resumed in ChatGPT's sandbox |
| Correct answers | `data/golden.json` | 129 cases the new dice, level and pool code must match |
| Fights, XP, pay | `rules/ENCOUNTERS.md` | Numbers from simulated fights. The commands in it are the old ones |
| World | `world/*.json` | 170 people, 168 places, 33 quests, by kind. The author's source is in `world-files/` |

Notes on the data:
- `source` is the written entry and `mechanics` the machine version. If they differ, `source` wins.
- `scene_work` marks spells whose effect depends on the scene. Let the narrator judge those.
- Ignore phrases such as "authored target and limitations satisfied". They were for the old checks.
- Two enchantments and four consumables have no `mechanics`. Use their text.

**Leave behind:** the old engine, database, tests, save format, kits, build and verification tools. Open the old repository only
to look up how one rule was worked out. It stays frozen at commit `7183b57`, branch `beta-0.1-launch`.

## How to build it

**Program.** Five or six small files that depend on each other in one direction only: rules → data → state → actions → play. The save
is one JSON file. The world and catalogues are read-only and separate.

**Trust the narrator.** The program owns dice, HP, mana, items, coin, XP and time. The narrator decides everything else and can record a
free-text note. Fill in sensible defaults and refuse only what would break the numbers.

**Make lying hard.** The old play test failed because ChatGPT claimed rolls and saves it had not made, then misread real ones.
- One short command per player turn, such as `play.py check stealth 12` or `play.py attack thug`.
- Each command prints a finished line to show the player, with a turn number, for example `#14 Stealth 15 vs 12: success`.
- The numbering has no gaps, so a missing or repeated number shows at once.
- Each command saves by itself. `play.py save` gives the download.

**Tests.** The golden cases, plus one test for each bug found in play.

## Stages

Each stage ends with Nathaniel playing in ChatGPT. **Do not start the next one until he has.**

1. **One evening.** One ready-made character, picked by Nathaniel from three the author offers. The start town, a few people, one quest. Skill checks, one fight against a thug, loot, coin,
   one shop, resting, save and resume. No character creator and at most two spells. At most 1,500 lines of code.
2. **What annoyed him.** Fix only what he reports.
3. **More of what he used.** Probably levelling, perks, more spells and enemies, travel and allies, in the order he misses them.
4. **Character creation**, when he wants a second character.
5. **Crafting, enchanting, property, factions.** Only if he asks.

## Decisions for Nathaniel

1. **New or existing repository.** A new one is cleaner to build in. This folder holds everything needed and can be copied as it is.
2. **Rules to leave out until missed.** Recommended: arcane load and overload, exact fractions of goods and coin, debts and
   accounts, spell mastery ranks, and equipment wear. They are written down and can return.
3. **Which quest opens stage 1.** Four quests mention the start town. The author should suggest one without spoiling it.

## If you want to play now

The last kit from the old version (candidate 10) is in `playable-kit/`: upload both files to ChatGPT and ask it to follow
START.txt. It works in our own trial. It has not been tried in ChatGPT. An evening with it would
show which rules matter before the new version is built. Its saves will not carry over.
