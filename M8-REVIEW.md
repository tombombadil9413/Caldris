# Caldris 6.0 · M8 review

**The catalogue is finished: every row can be used in play and has a passing test.** No campaign is active, and M9 has not
started. This is the review gate, so nothing further happens until the player has looked at it.

| | |
|---|---|
| Build | `6.0-master-M8.5`, schema 11 |
| Runtime fingerprint | `a44d2ee590ff7067c6714ed0be3a5f93fc6621b77badc350a5b8bca867cb7b7e` (53 members) |
| Checkpoint | `checkpoint/Caldris-6.0-master-M8.5-staging.zip`, SHA-256 `2d9443a909aad81952c19a1a373b02805959bd27b6f1ab01ccee4d6b5cd5c7ba`. Inactive, revision 0, no characters, no timers, no private world |
| Tests | 937 pass on Python 3.12.3 and on 3.13 |
| Branch | `beta-0.1-launch` |
| Host package | [review/beta/launch-4/REPORT.md](review/beta/launch-4/REPORT.md) |

## 1. What was asked, what is done

| Family | Rows | Usable and tested | Written by hand or derived |
|---|---:|---:|---|
| Spells | 320 | 320 | authored |
| Perks | 150 | 150 | authored |
| Equipment and materials | 336 (330 entries, 6 later revisions) | 336 | authored |
| Enchantments | 100 | 100 | authored |
| Recipes | 150 | 150 | authored |
| Consumables | 80 | 80 | authored |
| Creatures | 100 | 100 | authored |
| Ancestries | 10 | 10 | authored |
| **Authored total** | **1,246** | **1,246** | |
| Binding techniques | 100 | 100 | derived |
| Alchemical formulas | 80 | 80 | derived |

"Tested" means a named test covers the row. It does not mean every sentence of its text is automated. The per-row record is
[ledger.json](review/m8/ledger.json), with counts in [summary.json](review/m8/summary.json). The checkpoint also holds second
revisions of four creatures from approved corrections, so it has 1,430 rows.

## 2. What is not automated

| Rows | Part | Why |
|---:|---|---|
| 1 | Shade elemental's resistance while incorporeal | Needs your decision (S4-00) |
| 8 | Shield Wall, for each shield | Needs your decision (S8-00) |
| 36 | Making gear from another material | Needs your decision (S8-01) |
| 4 | Limits in the rules: two dispels, Greater Mend, Animal Vigor | Correct as written; nothing to do |
| 184 | What a spell does to scenery, what a tool is good for, and similar | Left to the DM by design |

Many of the unusual spells and creature abilities need the DM to state facts about the scene, such as distance or what is in the way.
The engine lists the facts it needs and then applies the numbers. It cannot tell whether the DM stated them truthfully.

## 3. For the player to decide

[RULINGS-TO-REVIEW](review/m8/RULINGS-TO-REVIEW.md) has every judgement made while finishing M8. Four need a decision (S4-00,
S8-00, S8-01, L-01) and two are optional balance changes (B-1 bows, B-4 crafting income). Everything else already works as described and
only needs a reply if you want it different.

## 4. Balance

[BALANCE](review/m8/BALANCE.md) covers 9,600 fights through the real engine, exact tables for spells, checks and crafting, and ten
exploit attempts. No number was changed. In short: bows are too weak, crafting earns too much if shops buy without limit, and magic
overtakes swords above level 10 when fighters do not use maneuvers. No way was found to create mana, XP or ability uses for free.

## 5. Speed

95 times in 100, on the development machine, a request finishes within the time shown. Full results: [benchmarks.json](review/m8/benchmarks.json).

| Request | Milliseconds |
|---|---:|
| Attack | 5.9 |
| Attack spell | 5.2 |
| Character sheet | 0.5 |
| Trade | 10.3 |
| Scene read with 100,000 old appointments | 0.9 |
| A year with twelve wages | 2.7 |
| Any command started from the shell (cold start) | 106–128 |
| Restoring a save with 25,000 scheduled events | 167 |

ChatGPT's own time is not included and was not measured.

## 6. Limits

- The rules are tested one at a time and in some combinations, not in a long campaign. That is M9.
- Sheets of the world's NPCs are created during play, not in advance.
- ChatGPT can still claim it ran something it did not. The session tool makes that checkable but cannot prevent it. The first
  launch failed for this kind of reason; the corrected tool has passed only trial runs here, not a real ChatGPT session.
- Saves made on an older build are not moved to this one. The earlier trial campaign is not carried over, as the player chose.

## 7. Next

1. The player looks at the rulings list.
2. The player launches a new campaign with the new package.
3. M9 (long play, combined systems) starts only when the player says so.
