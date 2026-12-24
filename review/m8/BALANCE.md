# M8 balance matrix and exploit report

**B-1 and B-4 were approved on 2026-12-24 and are in these tables.** Nothing else was changed. This reports what the approved numbers do, and what stands out. Source: `review/m8/balance.py`,
which writes `balance.json`; checks in `tests/test_m8_balance.py`.

## What stands out

| # | Finding | Evidence | Suggestion, if you want a change |
|---|---|---|---|
| B-1 | **Bows fell far behind** (settled). They now add half of AGI to damage. | A level 30 archer kills a bear in 6 turns instead of 10; a greatsword needs 3. At level 10 the win rate against a giant boar went from 20% to 88%. Heavy natural armor still stops most arrows: 0–20% against a stone elemental. | Approved and built |
| B-2 | **Swords and magic drift apart above level 10.** Attributes stop at +7 and weapon skill at +6, so level 30 fights almost like level 20. | Fighters win 0–2% against an iron golem at level 30; the mage wins 95% and the spellblade 92%. | Try play first. Fighters also have maneuvers and active perks that this test does not use. |
| B-3 | **The cheapest attack spells are the most efficient.** Tier 1 does 6.5–7.5 damage per mana; tiers 2 to 5 do 1.0–3.3. | Spell table below | None. High tiers buy speed and area, which is a fair trade. |
| B-4 | **Crafting paid far more than wages** (eased). Superior work now takes twice the time, masterwork four times. | The best recipe fell by 42–50% and the median by 24–34%, but a crafter with buyers for everything still earns more than a wage. For income alone, fine quality is now the best target. | Approved and built. The DM still limits it through what shops will buy |
| B-5 | **Trading at wholesale can be a money pump** if the DM opens both sides: buy at 60%, sell to a merchant at 75% or direct at 110%. | The approved price bands | None in the rules. The DM should not open both sides for the same goods. Ordinary shops are safe (sell at 100% or more, buy at 75% or less). |
| B-6 | **Resetting every perk is nearly free early**: 25 copper at level 1, against 5,000 for replacing one perk. | 25 × level² | None. It lets a new player fix mistakes, and it never restores a spent use. |
| B-7 | Six recipes cost more to make than the item is worth. | `focus.aquamarine_sphere`, `focus.resonant_sphere`, `focus.crystal_binding_lattice`, `focus.smokestone_sphere`, `focus.arcane_lens_sphere`, `item.barrel` | None. They are bought or made for use, not for profit. |

## Fights

Win rate and average number of player turns, 40 fights per cell, one character alone.

| Build | Level | wolf | 3 wolves | bear | giant boar | stone elemental | iron golem | elder treant | ash dragon |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| shield | 1 | 100% / 4.9 | 75% / 14.1 | 88% / 6.6 | 10% / 5.8 | 0% / 3.2 | 0% / 2.6 | 0% / 1.6 | 0% / 1.5 |
|  | 4 | 100% / 3.5 | 100% / 10.6 | 92% / 4.8 | 48% / 5.0 | 2% / 3.4 | 0% / 2.6 | 0% / 1.6 | 0% / 1.5 |
|  | 10 | 100% / 2.5 | 100% / 7.8 | 100% / 3.9 | 100% / 4.6 | 45% / 5.9 | 0% / 4.9 | 0% / 2.5 | 0% / 2.5 |
|  | 20 | 100% / 2.5 | 100% / 7.7 | 100% / 3.9 | 100% / 4.5 | 95% / 7.0 | 0% / 11.8 | 0% / 5.7 | 0% / 5.7 |
|  | 30 | 100% / 2.5 | 100% / 7.7 | 100% / 3.9 | 100% / 4.5 | 95% / 7.0 | 0% / 13.2 | 0% / 5.9 | 0% / 5.8 |
| greatsword | 1 | 100% / 3.0 | 98% / 9.8 | 95% / 4.2 | 30% / 4.2 | 0% / 2.7 | 0% / 2.4 | 0% / 1.5 | 0% / 1.5 |
|  | 4 | 100% / 2.3 | 100% / 7.5 | 100% / 3.4 | 78% / 3.7 | 2% / 2.7 | 0% / 2.4 | 0% / 1.5 | 0% / 1.4 |
|  | 10 | 100% / 2.0 | 100% / 5.9 | 100% / 2.8 | 100% / 3.1 | 78% / 4.0 | 0% / 4.7 | 0% / 2.6 | 0% / 2.6 |
|  | 20 | 100% / 2.0 | 100% / 6.0 | 100% / 2.8 | 100% / 3.1 | 100% / 4.2 | 2% / 10.0 | 0% / 5.0 | 0% / 5.0 |
|  | 30 | 100% / 2.0 | 100% / 6.0 | 100% / 2.8 | 100% / 3.1 | 100% / 4.2 | 2% / 10.9 | 0% / 5.1 | 0% / 5.2 |
| archer | 1 | 90% / 8.6 | 0% / 6.7 | 8% / 6.2 | 0% / 4.6 | 0% / 2.9 | 0% / 2.4 | 0% / 1.6 | 0% / 1.5 |
|  | 4 | 100% / 5.6 | 12% / 8.5 | 62% / 6.2 | 2% / 5.4 | 0% / 3.5 | 0% / 2.9 | 0% / 2.2 | 0% / 1.9 |
|  | 10 | 100% / 3.8 | 100% / 10.9 | 100% / 6.2 | 88% / 7.8 | 2% / 6.9 | 0% / 6.2 | 0% / 3.9 | 0% / 3.9 |
|  | 20 | 100% / 3.7 | 100% / 10.8 | 100% / 5.8 | 98% / 7.5 | 0% / 8.2 | 0% / 7.0 | 0% / 4.0 | 0% / 4.0 |
|  | 30 | 100% / 3.7 | 100% / 10.8 | 100% / 5.8 | 100% / 7.5 | 2% / 8.8 | 0% / 7.5 | 0% / 4.1 | 0% / 4.1 |
| archer from 60 m | 1 | 100% / 8.8 | 0% / 10.4 | 15% / 8.9 | 2% / 7.8 | 0% / 6.9 | 0% / 6.3 | 0% / 5.5 | 0% / 3.5 |
|  | 4 | 100% / 5.5 | 70% / 13.7 | 95% / 7.1 | 18% / 8.0 | 0% / 7.7 | 0% / 6.4 | 0% / 5.7 | 0% / 3.7 |
|  | 10 | 100% / 3.7 | 100% / 10.9 | 100% / 6.0 | 98% / 8.0 | 2% / 10.2 | 0% / 9.5 | 0% / 7.3 | 0% / 5.5 |
|  | 20 | 100% / 3.8 | 100% / 11.0 | 100% / 6.0 | 100% / 7.8 | 12% / 11.6 | 0% / 10.9 | 0% / 8.2 | 0% / 5.8 |
|  | 30 | 100% / 3.8 | 100% / 11.0 | 100% / 6.0 | 100% / 7.8 | 20% / 12.0 | 0% / 11.3 | 0% / 8.4 | 0% / 6.0 |
| mage | 1 | 98% / 3.7 | 0% / 4.3 | 38% / 3.8 | 5% / 2.9 | 2% / 1.7 | 0% / 1.5 | 0% / 1.1 | 0% / 1.1 |
|  | 4 | 95% / 3.2 | 0% / 5.6 | 20% / 3.8 | 10% / 2.9 | 0% / 1.9 | 0% / 1.7 | 0% / 1.1 | 0% / 1.1 |
|  | 10 | 100% / 1.0 | 100% / 6.8 | 100% / 1.8 | 98% / 1.9 | 72% / 1.6 | 2% / 1.7 | 0% / 1.2 | 2% / 1.2 |
|  | 20 | 100% / 1.0 | 100% / 3.0 | 100% / 1.6 | 100% / 1.9 | 100% / 1.9 | 82% / 3.1 | 0% / 2.6 | 25% / 2.5 |
|  | 30 | 100% / 1.0 | 100% / 3.0 | 100% / 1.6 | 100% / 1.9 | 100% / 1.9 | 95% / 3.3 | 0% / 3.2 | 42% / 3.0 |
| spellblade | 1 | 100% / 6.2 | 42% / 12.2 | 38% / 6.5 | 2% / 4.4 | 0% / 2.4 | 0% / 1.9 | 0% / 1.4 | 0% / 1.3 |
|  | 4 | 100% / 4.5 | 78% / 10.8 | 80% / 5.8 | 15% / 4.3 | 0% / 2.4 | 0% / 1.9 | 0% / 1.4 | 0% / 1.3 |
|  | 10 | 100% / 2.8 | 100% / 8.1 | 100% / 4.5 | 85% / 4.9 | 0% / 3.3 | 0% / 2.5 | 0% / 1.6 | 0% / 1.5 |
|  | 20 | 100% / 1.1 | 100% / 6.6 | 100% / 2.6 | 100% / 3.2 | 80% / 4.6 | 2% / 5.8 | 0% / 3.4 | 0% / 3.4 |
|  | 30 | 100% / 1.0 | 100% / 3.5 | 100% / 1.6 | 100% / 1.9 | 100% / 1.9 | 92% / 4.7 | 0% / 4.2 | 0% / 4.1 |

**How to read it.** With 40 fights, a figure near 50% can be off by about 15 points; 0% and 100% can hide up to about 9%.

**Assumptions.**
- Every build passes the engine's own character check, with all attribute points spent and perks bought within budget.
- Weapon rank is 2, 3, 4, 5, 6 and gear quality standard, standard, fine, superior, masterwork at the five levels.
- Everyone attacks each turn until someone reaches 0 HP. Nobody uses potions, enchantments, reactions, maneuvers, active perks,
  creature special abilities, terrain or retreat. So a careful player does better than this, and a dangerous creature does too.
- "Archer from 60 m" gives the archer free turns while the enemy closes at twice its movement. The other archer starts beside it.
- Not measured here: overcasting, mastery ranks, Arcane Capacity overload, and healing during a fight. Their rules are tested, but
  their effect on win rates is unknown.
- The treant and the dragon are legendary creatures. A lone character losing to them is not a fault.

## Spells: mean damage per mana

Exact, on one target, at Learned, with SPI +3 and an affinity discount of 1.

| Tier | Mana | Mean damage | Per mana |
|---:|---:|---:|---:|
| 1 | 1 | 6.5–7.5 | 6.5–7.5 |
| 2 | 3 | 6.5–10 | 2.2–3.3 |
| 3 | 6 | 10–13.5 | 1.7–2.3 |
| 4 | 10 | 13.5–20.5 | 1.4–2.1 |
| 5 | 15 | 17–31 | 1.1–2.1 |

- Area spells deal this to every creature caught, for the same mana, with separate dice and resistance.
- Ten lasting zones run for a minute, so a creature that stays inside can take several times the figure shown.
- The currents match each other tier for tier. Umbra has no direct damage spell and Verdance stops at tier 2; both are built
  around control instead. Healing follows the same curve (7.5 per mana at tier 1, 1.0–2.3 above).

## Social, knowledge and crafting checks

Chance to meet the difficulty with attribute plus rank of +5, +8, +11, +12, +13. No perk, focus, tool or advantage.

| Level | DC 10 | DC 15 | DC 20 | DC 25 | DC 30 | DC 35 |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 80% | 55% | 30% | 5% | 0% | 0% |
| 4 | 95% | 70% | 45% | 20% | 5% | 0% |
| 10 | 95% | 85% | 60% | 35% | 10% | 5% |
| 20 | 95% | 90% | 65% | 40% | 15% | 5% |
| 30 | 95% | 95% | 70% | 45% | 20% | 5% |

## Crafting income

Best expected copper per 8-hour day, by the engine's own production outcomes: materials at full price, sold to a merchant at 75%.

| Crafter | Median recipe | Best recipe | Recipes that lose money | Daily wage in the spec |
|---|---:|---:|---:|---|
| novice +5 | 359 | 1,274 (`weapon.knuckle_guards`) | 10 | apprentice 50–80 |
| expert +11 | 794 | 2,087 (`armor.hide_jerkin`) | 3 | professional 200–400 |
| master +13 | 972 | 2,338 (`armor.studded_leather_coat`) | 1 | master 400–800 |

Assumes a basic workshop, no perks, and a buyer for everything, which is the unrealistic part. Formulas and enchantments are not
in this table: enchanted goods have no fixed price, only a DM appraisal.

## Exploit checks

| Attempt | Result | Evidence |
|---|---|---|
| Stack the same bonus twice | Strongest one counts | `test_m3` identical effect; `test_m8_spells` barkskin, wind step; `test_stream_a_spells` wards |
| Respec to get a used ability back | Refused | `test_m82_limited_use` respec and rebuy |
| Claim the same XP, skill or perk award twice | Refused | `test_characters`, `test_directive` |
| Create mana by moving it between items, rituals or potions | Conserved | `test_m3` reservoir; `test_integration` reservation and capture; `test_m8_workshops` mana elixir |
| Heal back HP spent as mana with a spell | Healing cannot restore it | `test_m3` mend and vitality |
| Harvest a creature repeatedly, or farm XP from it | Once, up to a ceiling | `test_m8_creatures` rewards and harvest |
| Resend a request to roll again or pay twice | Same result returned | `test_foundation`, `test_m5`, `test_m82_limited_use` |
| Sell goods back to a shop at a profit | Not possible in an ordinary shop | `test_m8_balance` |
| Buy wholesale and resell | Possible if the DM opens both offers (B-5) | the approved price bands |
| Craft and sell | Profitable without limit except buyers (B-4) | income table |
