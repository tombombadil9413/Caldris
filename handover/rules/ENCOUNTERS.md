# Running opponents and rewards

One page for the DM. The numbers are starting points taken from simulated fights ([data](../review/m9/people.json)) in which
everyone attacks each turn and nobody retreats, bargains or drinks a potion. Good play does better than the table.

## People

Bring one in with `spawn_creature`, using `{"id":"creature.bandit","version":1}`. They carry real gear, coin and spells and use the
same `attack` and `cast` as the player. `dm-creature` lists each weapon with its skill and attribute. For a
named NPC, use the NPC's own id and exact name. Do this before giving them a simple sheet. The XP is the most one is worth in total.

| Person | XP | Person | XP | Person | XP |
|---|---|---|---|---|---|
| townsperson | 15 | hedge_mage | 90 | sergeant | 260 |
| cutpurse | 35 | bounty_hunter | 110 | battle_mage | 320 |
| thug | 40 | enforcer | 130 | knight | 420 |
| poacher, cult_adept | 45 | soldier | 130 | archmage | 650 |
| bandit | 50 | duelist | 170 | | |
| smuggler | 55 | bandit_captain | 220 | | |
| town_guard | 65 | assassin | 240 | | |

## How hard is it?

Add up the opponents' XP. If they outnumber the heroes, count it 1.5 times for two opponents, twice for three or more.

| Hero level | Alone: fair | Alone: a coin toss | Two heroes: fair | Three heroes: fair |
|---|---|---|---|---|
| 1 | 40 | 75 | 120 | 150 |
| 4 | 90 | 130 | 130 | 250 |
| 10 | 240 | 400 | 370 | 650 |
| 20 | 300 | 500 | 650 | 650 or more |

- At level 1, one thug or one bandit is a real fight. Two at once usually win. Give a new character an ally, a way out or a way to talk.
- Shield fighters do better than this table, archers and mages worse until about level 10. Mages gain most from an ally in front.
- Most people do not fight to the death. Have them yield, run or bargain when hurt, and let the player do the same.
- Above the coin toss, show the danger first and leave a way to avoid it.

## XP

A level costs 500 XP times the current level. Give XP for the challenge met, not only for kills.

| Event | XP |
|---|---|
| Small discovery | 10–25 |
| Real challenge solved | 25–75 |
| Important discovery | 75–150 |
| Small quest | 100–250 |
| Major quest | 250–750 |
| Major story turn | 500–1,500 |

Opponents: `creature_reward`, also for a peaceful end (`noncombat`). Everything else: `award_xp` with a `source` used once.

## Coin

100 copper is 1 silver, 100 silver is 1 gold. A laborer earns about 50 copper a day, a skilled worker 1–2 silver.

| Work | Pay |
|---|---|
| Errand, half a day | 50c–2s |
| Small quest | 5–15s |
| Dangerous job | 20–60s |
| Major quest | 1–3g, or an item of that value |

Pay with `{"op":"award_coin","actor":"pc","copper":1500,"source":"quest.x.reward","basis":"..."}`. With `payer`, it comes out of that
person's purse, which must hold enough. Without it, the coin enters the world as a find or an unnamed employer's pay.

## Loot

After a fight, `{"op":"loot","actor":"pc","target":"b1","copper":50,"lots":[{"lot":"shortsword","new_lot":"b1-sword","count":1}],"basis":"..."}` takes what a
beaten opponent carries. Someone who gives up needs `"yielded":true`. The player says what they take; carried weight counts.

- Used gear sells for 50–75% of its price, or 25–50% in a hurry or when stolen.
- Townsfolk and guards notice stolen or bloodied gear. Robbing the dead or a prisoner can cost reputation.
- Animals carry nothing: use `harvest`.
