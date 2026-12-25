# Caldris 6.0 · M9 review: long play and combined systems

**The engine holds up in long, mixed play. Testing found one bug that could make a save impossible to export or resume. It is fixed, and
so are several refusals that did not say what was wrong.** No rule or number changed. No campaign is active.

One part of M9 is not done: play inside ChatGPT itself. That needs the player.

## 1. Simulated campaigns

[campaign.py](review/m9/campaign.py) plays one character through the same guarded turn a chat host uses: checks, travel, study, rest,
fights where the creatures act, shops, crafting, enchanting, social scenes, quests, milestones, level-ups. About one request in ten is
preceded by a deliberately broken copy of itself.

After every request it checks that a refusal changed no revision, that a commit added exactly one, and that coin moved only through
actions that move coin. On a sample it also compares the whole database after a refusal and repeats a request to see that it returns its
receipt. Regularly it validates the save, opens the player views, exports, restores and compares the save, and plays on from the restored copy.

Final run, on the finished engine ([campaigns.json](review/m9/campaigns.json)):

| | |
|---|---:|
| Campaigns | 28 (14 on disposable copies of the real staged world, 14 synthetic; 12 of the 28 on Python 3.13) |
| Requests | 83,725, of which 60,104 committed |
| Game time | about 3,230 days |
| Fights / journeys / trades / casts | 939 / 486 / 1,061 / 3,463 (222 different spells) |
| Authored milestones settled | 183 |
| Deliberately broken requests | 7,334: 6,831 refused, 503 still lawful |
| Export, restore and compare | 130 |
| Problems | **0** |

## 2. Sweep at the extremes

[sweep.py](review/m9/sweep.py) uses each thing once, with the lowest and the highest legal Spirit, Vitality and Charisma, and validates the
save at once and again after eight hours ([sweep.json](review/m9/sweep.json)).

| | Tried | Reached |
|---|---:|---:|
| Spells, at all three masteries | 1,920 | 1,720 |
| Creature abilities | 84 | 62 |
| Consumables | 160 | 120 |

No invalid save. The rest need a scene the script cannot invent, such as an attack to react to or a named injury. The M8 tests cover those
rows, but not at these extremes.

## 3. Found and fixed

| | Problem | Now |
|---|---|---|
| **M9-1** | A caster with negative Spirit used a rest-healing ritual (Accelerate Recovery, Tissue Renewal). The save kept a negative bonus that validation refuses, so it **could not be exported or resumed** | Valid. The rest itself still never heals less than its base |
| M9-2 | Reputation, membership, legal case or memory for a character without a social record failed with a raw database error | The refusal says to use `persona` first. The DM protocol says so too |
| M9-3 | A value of the wrong type could escape the host as a Python or SQLite error. Nothing was ever saved | An ordinary refusal |
| M9-4 | "Missing or unexpected fields" did not say which fields, or where | It names them, and the nested object they belong to |
| M9-5 | Restocking a shop under an old lot name gave a raw database error | Asks for a new name |
| BB-09 | A harvest with a decision already due failed with a range error | Stops cleanly, starts afresh afterwards |

M9-4 matters for play: a host that reads the refusal can now correct itself. The test script does exactly that.

## 4. Large saves

[scale.py](review/m9/scale.py), engine time on this four-CPU container, median / 95th percentile in ms, real world copy
([scale.json](review/m9/scale.json)):

| | 227 turns, 2 lots | 5,339 turns, 82 lots | 20,687 turns, 402 lots | Target |
|---|---:|---:|---:|---:|
| Skill check turn | 3.6 / 5.5 | 4.0 / 4.9 | 6.0 / 9.2 | 100 |
| Opening `look` | 0.7 / 1.1 | 1.0 / 1.1 | 2.2 / 4.1 | 100 |
| Inventory view | 0.8 / 1.2 | 5.1 / 5.5 | 25 / 38 | 100 |
| One-second activity | 3.9 / 6.1 | 9.9 / 11 | 35 / 42 | 1,000 |
| The same with an event due | 6.2 / 9.0 | 18 / 28 | 65 / 102 | 1,000 |
| Export / restore, once | 797 / 405 | 909 / 381 | 1,366 / 547 | none |
| Save file | 1.3 MB | 1.6 MB | 2.6 MB | none |

Time grows with what the character carries, hardly with the length of the history.

## 5. Regressions

- 944 tests pass on Python 3.12.3 and 3.13: the 937 from M8 and seven more (five in `test_m9_campaign.py`, one new harvest test that runs in two classes).
- The M8.5 checkpoint still verifies and opens. The catalogue is unchanged, so there is no new checkpoint.
- Codex's independent M9 runner: 9 of 11 scenarios pass. The two failures are expectations from the M7.2 engine: a fixed research time (a
  failed stage now costs more) and an old reader opening a save this engine has already upgraded.

## 6. Known limits

- **Not played in ChatGPT.** Whether ChatGPT calls the engine every time, and how long a turn takes there, is unknown.
- The simulated player acts at random. This shows the rules hold together. It does not show that play is balanced or fun.
- Half the campaigns start from a character given money, skills and spells by a test edit, to reach more of the catalogue.
- One character per save. Parties were not simulated.
- Some scenes depend on the DM's judgement. The engine records those rulings and cannot check them.

No player decision is open: the last six were approved after this review and are built ([DECISIONS](DECISIONS.md)). M10, the private release, needs explicit approval.

## People, rewards and starting gear (added 2026-12-25)

- Nineteen kinds of people fight with the character rules. [people.py](review/m9/people.py) ran 30 fights for each pairing of three
  heroes, four levels and 27 opponent groups, and of two and three heroes against six groups ([results](review/m9/people.json)). A level 1
  shield fighter beats one bandit 97% of the time and two 40%. With an archer and a mage beside them, four bandits fall 67% of the time.
- The first simulated party found no engine fault. It shows that allies matter more than levels early on.
- The simulator now also uses people, allies, looting, starting packages and coin rewards.
- The engine had no lawful way to pay a character for a quest. `award_coin` is new.
- The build is now `6.0-master-M8.6`. M8.5 saves restore under their own layout.
