# Core rules

The master specification and later rulings, combined. This page wins over the older files beside it. Those are for looking up
detail: `MASTER-SPEC.md` (full design), `OLD-DECISIONS.md` and `OLD-JUDGEMENT-CALLS.md` (history).

## Rolls

- d20 + attribute + skill rank + modifiers against a difficulty. Roll only when the result matters and is uncertain.
- Difficulty: 5 trivial, 10 easy, 15 moderate, 20 hard, 25 exceptional, 30 master, 35 legendary. Set by the task, never by level.
- Margin: -10 or worse severe failure; -9 to -5 failure; -4 to -1 near success; 0 to 4 success; 5 to 9 exceptional; 10+ extraordinary.
- A natural 20 raises the degree by one and a natural 1 lowers it by one. Neither turns a failed total into a pass where only pass or fail counts.
- Advantage or disadvantage: two dice, take the high or low. They cancel and do not stack. In contests, ties go to the defender.

## Character

- Attributes STR, AGI, VIT, INT, SPI, CHA, from -3 to +7. 0 is ordinary. At creation, -3 to +3 with a sum of up to level + 1.
- Skill ranks 0 to 6, each worth +1. Total skill XP needed: 0, 25, 75, 175, 375, 775, 1,575.
- Skill XP per use: 1 routine, 3 challenging, 5 very hard, 10 exceptional. Per hour: practice 2, study 3, teacher 4.
- Starting skill points: 8 if Kindled (can use magic), 12 if not. Ranks 1, 2, 3 cost 1, 3, 6.
- Kindled characters start with one or two currents, and 4 spell points for one or 2 for two. Any tier 1 spell of their own currents is on offer.
- Levels 1 to 30. The next level costs 500 × current level. Each level gives 1 attribute point and 1 perk point; level 1 has 3 perk points.
- Start with 50 silver to spend on ordinary gear, and keep the rest.
- Ancestries give +1 to an attribute, +2 to a skill and a signature trait: `data/ancestry.json`. The bonus does not count for perk or spell minimums.

## Pools

| | |
|---|---|
| HP | 24 + 4 × VIT, at least 8 |
| Mana (Kindled only) | 12 + 4 × SPI, at least 0 |
| Stamina | 12 + 3 × VIT, at least 3 |
| Defense | 10 + AGI + shield, cover |
| Magical resistance | 10 + SPI |
| Carry | 40 + 10 × STR kg, at least 10 |

- Eight hours of safe rest: half of maximum HP (rounded up), all mana and stamina. Ten minutes restores stamina.
- Mana also returns at 2 + 2 × (half of SPI, rounded down, at least 0) per safe hour, but not while concentrating.

## Fighting

- Initiative d20 + AGI. A round is 6 seconds: one action, one move of 10 m, one reaction.
- Attack: d20 + attribute + skill rank against defense. A natural 20 that hits doubles the weapon dice, not the bonuses. There is no automatic hit or miss.
- Damage: dice + STR in melee, or AGI with a finesse weapon. Bows add half of AGI, rounded toward zero. Crossbows add nothing.
- Armor subtracts its number from each hit. Resistance halves what is left and vulnerability adds half; if both apply, they cancel.

| Move | Stamina | Effect |
|---|---|---|
| Heavy attack | 2 | one more weapon die, -2 to hit |
| Dodge (reaction) | 2 | attacker has disadvantage |
| Parry (reaction) | 2 | +3 defense in melee |
| Sprint | 2 | double move |
| Shove / grapple / disarm | 1 / 2 / 3 | contest |
| Cleave | 4 | two adjacent targets |
| Called strike | 3 | +5 difficulty, a real injury if it makes sense |
| Off-hand attack | 2 | with light weapons, no positive bonus to damage |
| Shield Wall | 3 | +1 defense for you and adjacent shield bearers until your next turn |

- A hit for half of maximum HP or more, or a fall to 0, can cause an injury: VIT check against 15.
- At 0 HP from a deadly blow: 3 rounds to be stabilised, one fewer for each further hit. A non-lethal finish leaves the target stable.
- A blow far past 0 (by half of maximum HP) may kill outright. Death is final. The same rules hold for everyone.
- People and animals flee, bargain and surrender.

## Magic

- Currents: Umbra, Radiance, Flame, Frost, Stone, Storm, Verdance, Arcane. No ninth. Limits are in the master specification, VII.1.

| Tier | INT needed | Mana | Learning difficulty | Hours to learn |
|---|---|---|---|---|
| 0 | -3 | 0 | 5 | 1 |
| 1 | -1 | 2 | 10 | 2 |
| 2 | +1 | 4 | 14 | 6 |
| 3 | +3 | 7 | 18 | 16 |
| 4 | +5 | 11 | 22 | 40 |
| 5 | +7 | 16 | 26 | 100 |

- A known spell simply works if you can pay. Attack spells roll d20 + INT + current rank, +2 for your own current.
- Your own current also costs 1 less mana, but never below 1.
- Damage or healing adds SPI once per target. In an area, roll for each target.
- Short of mana, a Kindled caster may pay 2 HP per missing point. That HP cannot be healed by magic until a full rest.
- One concentration spell at a time. When hurt: d20 + SPI + Concentration against 10 or half the damage, whichever is higher.
- Identical effects do not stack; the strongest counts.

## Money

- 100 copper = 1 silver, 100 silver = 1 gold. A laborer earns about 50 copper a day.
- Shops sell at catalogue price or up to 20% more. Used goods sell for 50 to 75%, or 25 to 50% in a hurry.
- Each reward is paid once. Pay and XP bands are in `ENCOUNTERS.md`.

## Time and world

- Six-day weeks. The world moves on by date; fixed deadlines expire on their own.
- Milestones in the story happen when the narrator rules that they do.
