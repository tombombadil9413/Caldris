# Caldris 6.0 · DM operating protocol (M7)

For the trusted DM: ChatGPT, or a person running the engine. This file ships in every portable save. It describes how to operate the engine; it adds no game rules. The engine owns facts, rules, dice, resources, the clock, scheduling, access and persistence. The DM owns intent, adjudication terms, portrayal and prose. Never narrate a roll, cost or outcome before the engine commits it. Never forward raw DM output to the player.

## 1. Resume

Resume only from an archive whose SHA-256 you trust because it reached you separately from the archive: the player's saved receipt, a published checksum, or a digest you recorded at export. A receipt that arrived inside the same message or download as the archive is only as trustworthy as that channel. This is integrity against a trusted digest, not a signature.

```sh
python caldris.py verify-restore save.zip slot SHA256      # or @save.receipt.json
python caldris.py verify-migrate old-m61.zip migrated.sqlite SHA256   # M6 or M6.1 save with history
python slot/caldris.py --db slot/state.sqlite look '{"viewer":"pc"}'
```

`verify-restore` reads the complete archive once, checks the trusted digest before extraction, then checks the layout, member digests, runtime fingerprint, build, schema, resume record and receipt binding. It executes no bundled code. It refuses a destination that exists. If verification fails, stop and report it; do not fall back to `restore`, which checks internal consistency only and is kept for controlled tooling. Run every later command with the restored slot's own `caldris.py`.

`look` is the bounded reconstruction for a new or cold chat: save identity, revision, clock, effective presence, local people, scene, routes, pending private work, commitments, a cache token, the guard, and `next`. It does not load the world, the catalogue or the transcript. Do not assume the player's next action from the save.

## 2. Ordinary turn: one call

```sh
python caldris.py turn '{"id":"t0042","guard":GUARD,"viewer":"pc","actions":[...]}'
```

* `guard` is the latest guard from `look` or the previous `turn`. It carries the expected revision. You do not send `expected_revision` separately.
* `id` is unique per intended action. If a call is interrupted or its result is lost, send the **identical** request again. A committed request returns its original receipt (`retry: true`) and fresh context, never a new roll. A changed request under an old id is refused.
* A committed result contains `receipt`, `session`, `context` (the new scoped scene and guard; `unchanged` when the cache token you passed still matches) and `next`. Use the returned guard for the next turn. A normal turn needs no separate read before or after.
* If `committed` is true but `context` is null, the action **did happen**: the receipt is final and `reconstruct` says to call `look` for the scene. Never narrate it as failed and never send a new request for it.
* `rejected: "stale"` (exit code 1) means the world changed after your guard: another action, an arrival, a deadline. Nothing was committed. The response carries fresh `context`. Re-adjudicate the player's intent against that context (presence, consent, availability, DCs and positions may all have changed), then send a **new** request id with the new guard. Do not resend the old terms unexamined; a fresh guard is not fresh evidence.
* `rejected: "invalid"` means the request itself was refused. Nothing changed. Correct it; do not reuse the id with different content. `missing or unexpected fields` names each field. When it ends with `inside the object holding …`, the fault is in that nested object (for example one entry of `exposed`), not at the top level.
* The `viewer` is checked before anything is committed. An unknown viewer is refused with no change.
* Actions use the existing typed operations. Predeclare DCs, modifiers, stakes, feasibility, consent and harm terms before the call. Batch related actions in one turn; time-advancing actions must be last.
* DM adjudication actions (milestones, settlement, social and world operations) require `"adjudicate": true`. Use it only for genuine DM rulings, never to bypass a player-side check.

Zero calls are appropriate only for pure dialogue with current context and no due work. Anything that changes state, advances time or establishes a persistent fact is committed.

## 3. Boundaries returned in `next`

| `required` | Meaning | Action |
|---|---|---|
| `null` | Ordinary play may continue. | |
| `settle_pending` | Private work blocks time and actions. Listed by id and kind. | Read `dm-pending '{}'` for bodies, then one `settle_pending` per task with `adjudicate: true`. |
| `answer` | A public player decision is waiting. | Ask the player; commit their answer. |
| `finish_round` | An interrupted combat round. | End the round through combat actions. |

Private tasks stay private: narrate only perceptible effects. A generic answer never settles a private task.

### Migration review

A save migrated from schema 7 lists each previously delivered milestone as a `migration` task. The engine does not know whether its authored consequence was applied, and does not guess. Classify each one:

| `classification` | Use when | Required fields |
|---|---|---|
| `informational` | The event had no mechanical consequence. | `evidence`, `reviewer` |
| `previously_applied` | There is evidence the consequence was already applied. | `evidence`, `reviewer` |
| `remediate` | The consequence is still owed. It is applied now, prospectively. | `evidence`, `reviewer`, `effect` `{feature,value}` |

The original delivery time, status and history stay unchanged. The review, its reviewer, evidence and actual time are recorded separately. A review may be settled before a legacy player decision that may depend on it. A save exported by the M6 or M6.1 reader that has delivered history cannot be resumed directly: `verify-restore` refuses it and names `verify-migrate`. `verify-migrate` checks the trusted digest, migrates inside a scratch folder that it deletes, and writes only the migrated database with its review queue. Settle the reviews with `--db migrated.sqlite`, then `export` to obtain an M7 save. While any review is listed, `next` reports `settle_pending`, ahead of any waiting legacy decision, which stays unchanged; re-present that decision to the player afterwards if the review changed what they know.

`remediate` supports local feature effects only. If the owed consequence is money, items, relationships or anything else, do **not** settle it with a substitute feature: leave the review open. The save stays blocked, which is the declared M7 limitation, until a supported remediation exists or the player rules it informational.

## 4. Player views

```sh
python caldris.py views
python caldris.py view '{"view":"sheet","viewer":"pc"}'
python caldris.py --text view '{"view":"journal","viewer":"pc"}'
```

Views: sheet, market (goods for sale at the viewer's place), spellbook, inventory, journal, relationships, finances, routes, map (`args` layer and items; its text lists only disclosed names, connections and distances; `svg` is null when nothing is drawable yet, and the text still stands), calendar (`args` calendar), and creator (the viewer's own open draft, before confirmation). Each returns `data` for a rendered component and `text`, the mandatory plain-text fallback. Views are player projections of the viewer's own character and disclosed facts. Pass the player character as viewer. Offer views on request, not every turn. Perk tree and crafting queues have no projection yet; say so rather than improvise one.

A new Kindled character has spell points to spend before confirmation (`draft-view` shows `spell_points_available`). Every origin offers all tier 1 spells of the
character's own affinities, one point each: `creator-choices` lists them in `background_spell_pool`. Set them with `edit_draft` as `"changes":{"spells":[{"id":"storm.spark","version":1}]}`.

### Limited-use perks (M8.2)

The engine records each use against a native scope. A scope is a battle turn or round, the current encounter, or the actor's completed safe 8-hour rests. You never name a scope. The sheet's `limited_uses` shows each held use as available, spent, or having no current scope.

- `use_perk` (Second Wind) is an action inside an encounter.
- `meditate` (Mana Nexus) takes ten uninterrupted minutes outside combat. It is terminal, and an interruption restores nothing.
- Declare `indomitable: true` in the target's harm terms before an event's dice. Declare `hold_the_line: true` on a shove, or on a grapple that declares a pull. A declaration whose use or reaction is unavailable is refused.
- `relentless: {"reason": ...}` on a melee attack needs `adjudicate: true`: it is your ruling that the target is a hostile, meaningful threat.
- Opportunist, Refuse Death, Quick Draw and Unflagging apply automatically when the engine's own state meets their trigger.
- Restarting a battle in a continuing encounter resets no encounter use. Only ending the encounter does.

### Shops, stock and workshops

An NPC is only a description until you give that person a sheet. All of these need `adjudicate: true`, outside combat, with a recorded `basis`.

| Step | Action |
|---|---|
| Give a named NPC a simple sheet (no abilities) with opening coin | `{"op":"npc_sheet","npc":{"id":"npc.x","version":1},"place":{"id":"place.y","version":1},"copper":500,"basis":"..."}` |
| Give the player character a social record, once, before any `reputation`, `membership`, `local_case`, `remember` or `relate` that concerns them. NPCs get theirs from `introduce` | `{"op":"persona","id":"hero","sheet":"pc","profile":{"name":"…"}}` |
| Stock finite catalogue goods; `retail` (100 to 120) also puts them on sale at that percentage of catalogue price | `{"op":"npc_stock","actor":"npc.x","lines":[{"entry":{"id":"weapon.dagger","version":1},"lot":"daggers","count":3}],"retail":110,"basis":"..."}`. A line may add `"material":{"id":"material.mithril","version":1}` (see Crafting quality and materials) |
| Buy used goods from the player | `open_offer` with `side` `bid`, `channel` `merchant`, `modifier` 50 to 75 |
| Open a workshop run by that NPC, then permit the player | `introduce_facility`, then `grant_facility` |

Stock only what the shop would plausibly hold. The player sees goods for sale at their own place with the `market` view, which lists each `offer`, `seller` and `lot`. Read `market-quote` for the exact price, then commit `trade` with that `accepted_copper`. Ingredients are bought the same way. A dose whose maker fixed something needs `imprint` on its stock line: a venom family (`antivenom_basic`), a sound (`sound_bead`), a place id (`farstep`), `respiration` or `sight` (`verdant_adapt`), or the maker's INT + Alchemy as a number (`cleansing_draught`, `ward_break`). A player who makes one of the first four states it as `imprint` on `start_project`.

### Crafting quality and materials

- **Time:** superior work takes twice the recipe's time, masterwork four times. `start_project` returns `required_seconds`.
- **Another material:** add `material` to `start_project`, for example `{"id":"material.mithril","version":1}`. Metal replaces metal, wood
  replaces wood, and cloth (cotton, linen, silk, wool) replaces cloth, only for the item's main material. The maker needs that material
  instead of the usual one. The engine sets durability, weight, enchantment capacity and price; damage and armor stay the same. Such
  items are rare: stock or allow them only where the fiction supports it.

### Consumables that depend on the scene

Ordinary doses need only `use_item`. These also need `adjudicate: true` and `scene`; without it the engine refuses. You state circumstances; the engine owns the numbers, time, action and duration. Report its result, never your own numbers.

`{"op":"use_item","actor":"pc","lot":"...","public":true,"safe":true,"scene":{"basis":"...","confirmed":["the ground is wet"],"distance_m":6,"at":"The ford"}}`

- `confirmed` lists the item's authored conditions word for word, or `[]`. The refusal prints the exact list. Confirm only what is true in the fiction; otherwise the use is not possible.
- `safe` is needed only for the items marked with a time below.

| Items | Also in `scene` |
|---|---|
| `force_cell`, `frost_patch`, `root_tangle`, `smoke_veil`, `winter_seed` | `at`, `distance_m` |
| `firebreak`, `ice_bridge`, `still_dust`, `worldshade`, `resin_patch`, `sanctuary_incense`, `verdant_refuge` (10 min) | `at` |
| `monolith_seal` (10 min) | `at`, `feature`: an existing object |
| `track_chalk` (ten marks a stick), `flash_bead`, `sound_bead`, `storm_beacon`, `clear_ink`, `seed_surge`, `water_clear` | `at` |
| `arcane_step`, `farstep` (not from a battle or while held) | `distance_m` |
| `field_clot` (check, then 1 min) | `patient`, `dc`, `binary`; `injury_id` for bleeding |
| `renewal_salve` (1 h) | `patient`, `injury_id` |
| `regrowth_elixir` (heals after 24 h) | `patient`; `injury_id` if recorded |
| `cleansing_draught` | `toxin`, `dc`; `venom` or `effect` if recorded |
| `ward_break` | `effect` |
| `venom_veil` | `weapon`: its lot |

The `inventory` view lists `active_items`: every item effect on the player or placed where they are, with its `effect` or `feature` id.

- End one early when the fiction does (a double touched, incense smashed, ice broken): `end_item_effect` `{"effect","reason","public"}`, or `remove_object` with its `feature`.
- Rapidly crossing frost: `cross_ground` `{"actor","feature","reason","public"}`. Battle movement over tangled roots: `move` with `"ground":{"feature":"...","meters":3}`; those metres cost double. Flight: `move` with `"mode":"flight"`.
- Declare `sight_dependent` on attacks that rely on sight: against an invisible target they have disadvantage. Shadow body ends on an attack, grapple, shove, disarm or attacking spell; for any other hostile act end it yourself. Shadow pass does not end.
- Sanctuary incense: a creature within 3 m claims the effect id in `effects` on its resistance check.
- Smoke, dimmed light and suppressed light change nothing by themselves. Apply them through cover and `surroundings`.
- Windlift applies only to `trauma` with `"cause":"fall"`. When flight expires in the air, adjudicate the fall.

### People, rewards and loot

[ENCOUNTERS.md](ENCOUNTERS.md) has the human opponents, how hard a fight is, and what to pay in XP and coin. The actions are `spawn_creature`, `creature_reward`, `loot` and `award_coin`; all need `adjudicate: true`. Never narrate a payment or a find that was not committed.

### Creature abilities that depend on the scene

Before running a creature, read `python caldris.py dm-creature '{"actor":"wolf1"}'` (DM scope, never shown to the player). It lists the authored text, every ability name with its `needs`, and `facts` the engine leaves to you. You state circumstances; the engine owns range, mana, dice and duration.

All of these are `creature_ability` with `actor`, `ability`, `reason`, `public`. `confirmed` lists the ability's `needs` word for word; leave it out when there are none.

| Ability | Also needed |
|---|---|
| `breath` (dragons), `pressure_wave` (leviathan) | `exposed`: a list of `{"target","basis","distance_m","harm"}`, optional `resistance` and `target_reaction`; the wave also needs `displacement_feasible` |
| `teleport` | `distance_m`, `at`, `confirmed` |
| `conceal` | shade fox: `confirmed`; night court stag: `companions` `[{"target","willing":true}]`, up to two |
| `mist`, `veil`, `duplicate`, `illusion`, `freeze` | `at`; `confirmed` for `mist` and `freeze` |
| `ignite` | `at`, `confirmed`; you adjudicate what the fire does |
| `light` (lantern moth) | `lit`: true or false; no action |
| `soothe` (mercy serpent) | `target`, `distance_m` 0, `toxin`, `confirmed`; `venom` id when recorded |

- On an `attack`: `charge` `{"approach_m":6}` after that much battle movement this turn (giant boar also `outcome`: `prone` or `displaced`); `pack_ally` for a wolf whose ally is beside the target; `exposed: true` on a `called` strike you accept at the world turtle's head or limbs.
- On a battle `move`: `passage` `{"through","meters"}` with the exact text from `dm-creature` (a wraith also `clear_end: true`); `carrying` `{"target","weight_kg"}` for a giant eagle; `roots` (`within_range` or `uprooted`) on every thorn maw move.
- `creature_sense` `{"actor","target","confirmed","reason","public"}`, with `distance_m` when the sense has a range: whether echolocation, vibration, blood or a signal finds the target. Do not mark an attack guided by it `sight_dependent`.
- `see_through` `{"actor","reason","public"}` with `feature` (the sphinx's illusion), or `target` and `stationary: true` (a mimic). Touching the mirror beast's duplicate ends it: use `end_item_effect`.
- The player's views never list an illusion or duplicate. Do not reveal it, its feature id or a mimic's nature before it is discovered.
- Mist, the moth veil and moth light change nothing by themselves. Apply them through cover, `disadvantage` and `surroundings`.
- Water damage uses `trauma` with a `water` component; against the salt horror, only for sustained erosion.

### Perk techniques

State a technique in the same action as the thing it modifies. The engine checks that the perk is held, takes the cost and
refuses a second use. Never add a perk's number by hand.

| Moment | Terms |
|---|---|
| `attack` | `peerless`, `spellblade`: true · `driving_charge`: {approach_m, shove, others} · `regrip`: right, left or both · `injury_pain`: the stated penalty |
| defending an `attack` | `reaction` with `perfect_evasion`: true or `riposte`: {weapon, skill, attribute, modifier, advantage, disadvantage, harm} · `guardian`: {protector, adjacent, willing, take_place, harm} |
| target of `cast` | `dodge`: true with `dodge_mana`, `perfect_evasion`, `spellstep_m` (physical defense) · `spiritual_ward`: true (magical resistance). In an area, put them on that exposed target |
| `cast` | `overcast`: enhanced, greater or extreme; with extreme, the DM may add `overcast_control`: {dc, reason} |
| `move` | `footing`: {kind: loose_debris, mud or other, extra_m} · `iron_advance`: true |
| `maneuver` | `shield_bash` with `attack` and optional `ram` · `crush` on a held target · `clinch`: {limb} or {move_m} · `warlord`: {allies} on a shove |
| `stabilize` | `trauma_specialist`: true · `precise`: true |
| own turn | `vanish`, `command_allies` · DM: `rally` |

DM actions between fights:

- `undertake`: digging, records, rumors, planning, reform, camp, procedure or other. The first call sets `work_seconds`; later
  calls continue the same `task`.
- `prepare_perk`: spends the preparation time for a named `subject`. The later check claims the perk with the same `subject`.
- On a `character_check`: `performance` names a public show, `sanctified` names the ongoing effect being resisted, `aids`
  lists orders the character is using, and `surroundings` takes `pace` or `injury_pain` with a penalty.
- `research` with `mundane`: {topic, skill, hours} starts nonmagical research.

### Enchanted items

`use_binding`: {actor, lot, binding, reason, scene, public} uses one enchantment. The engine takes the action or time and the
charge or mana, and returns the authored effect and limits. If the conditions are wrong, the refusal lists the exact
`confirmed` text; confirm it only if it is true in the scene.

| Enchantment | Extra `scene` terms |
|---|---|
| fixed in a place | `at`: where |
| with a range | `distance_m` |
| Adaptation Cloak | `against`: heat or cold |
| Dread Seal | `target`, `distance_m`, optional `resistance` |
| Merciful Band, Physician's Rest, Restorative Reliquary | `patient`; the reliquary also takes `injury_id` |
| Furnace Scepter | `exposed`: [{target, basis, distance_m, harm, cover}] |
| Disjunction Rod | `effect`, `distance_m`, `observed`: sense or attested |
| Stasis Casket | `occupant` |
| Threshold Gate | `partner` (the other gate's lot), `distance_m`, `travellers` |
| Foundation Rune | `feature` · Tempering Frame: `project` |

- A fixture must be set down first: `move_item` to `ground/` plus the place id. Moving it ends its effect.
- A passive +2 is claimed on the check: `trait_scopes` [{source, purpose, lot}]. A place's or cloak's bonus is claimed in `effects`.
- Thermal Shunt goes inside the `harm` terms as `shunt`: {lot, binding}. The fall ring, Ghost Edge, the shield and Darkglass
  work by themselves.
- Binding a new item: learn the technique, then `start_project` at an artifice shop where the character has a grant.

### Spells that change the scene

Many spells need you to say where and on whom they work. Cast them with your DM authority: `cast` or `ritual` as usual, with no
`target`, plus `scene`. If a term is missing, the refusal lists exactly what that spell needs. The engine takes the action or
ritual time and the mana, and returns the numbers and the authored effect. Narrate from that; never add numbers.

- Most take `"scene":{"at":"the north gate"}`. On people: `"scene":{"targets":[{"target":"ID","willing":true}]}`.
- Ground that affects creatures: `"scene":{"at":"...","exposed":[{"target":"ID","basis":"standing in it"}]}`.
- Later moments use `use_working`: {action, reason, public} and the terms below. `effect` is the id the cast returned.

| `action` | Terms | When |
|---|---|---|
| `enter`, `leave` | `effect`, `exposed` or `targets` | a creature steps onto or off affected ground |
| `cross` | `effect`, `travellers` | through a gateway, either way |
| `stow`, `take` | `actor`, `effect`, `lots` | a satchel or vault; `take` works even after it closes |
| `strike` | `effect`, `target`, `harm` | a sentinel or ent, once a round |
| `oppose` | `actor`, `effect`, `circumstance` | overcoming a warded threshold or noticing a veil |
| `release` | `actor`, `effect`, `cast` | the spell stored in a matrix |
| `suspend`, `resume` | `actor`, `effect` | a mastered beast form |
| `end` | `effect` | an authored early ending |

- A bonus from a working is claimed in `effects` on the check. A stored ward is released in `target_reaction` with `relay`.
- Reading a scroll: `use_item` with `cast` holding the spell's own terms. Alarm also needs `attested` and `safe`.

### Doses, shields, second targets and moving zones

- **Dose for someone else:** `use_item` with `patient`: ID. A potion that treats an injury also takes `injury_id`.
- **Shields:** `maneuver` with `name`: `brace` (held against shoves and falls) or `take_cover` (tower shield or pavise). Each is an
  action, costs 2 stamina and lasts until that creature's next turn starts. Cover counts only on attacks marked `interceptable`: true.
- **Shield wall:** `maneuver` with `name`: `shield_wall`, `allies`: [ids of adjacent allies who hold a shield, or empty] and
  `adjacent`: true. An action, 3 stamina. The bearer and each named ally get +1 physical defense until the bearer's next turn starts.
- **Shade elemental:** it resists physical damage. When it stands in bright light, put `"bright_light": true` in the attack's `harm`.
  After radiant damage hurts it, the engine drops the resistance for one round by itself.
- **Melee reach:** `distance_m` on a melee attack is refused beyond 2 m, 3 m with reach, 5 m with extended reach.
- **Detection spheres and ritual instruments:** claim them on the check with `trait_scopes`: [{source, purpose, lot}]; the purpose
  is `magical_detection` or `ritual_control`.
- **Second creature** (mastered Courage or Misdirection): add `also`: {target, distance_m} to the cast.
- **Moving a zone** (mastered Solar Furnace, Fire Vortex, Northern Gale, Cyclone): `zone_shift` {zone, meters, to, public}.
- **Counterspell** also stops area and group casts: put the same `counter` terms on them.

### Surroundings and ancestry

You state the circumstance and its penalty; the engine decides whether the character's ancestry or an active sight salve changes it. Never apply an ancestry trait yourself as well.

- On a `character_check`, `surroundings` takes any of:
  - `passage` `{"squeezing":3,"fits":true}`: the penalty for a tight space the body and gear do fit.
  - `lighting` `{"light":"ordinary_dim","distance_m":10,"penalty":2}`: a check that also declares `sight`. The light may also be `ordinary_darkness`, `total_darkness` or `magical_darkness`.
  - `acclimation` `{"environment":"high-desert","resided_days":7,"basis":"..."}`: Human only, +2 after a week's residence, once for each environment.
- `incidental_harm` `{"actor","cause","loss","reason","public"}`: a scrape outside combat. Cause is `incidental_noncombat_abrasion` or `noncombat_rough_surface`.
- `hold_breath` `{"actor","baseline_seconds","seconds","basis","public"}`: you set the ordinary limit for the situation; the engine applies the trait and any lung tonic, and spends the time. In combat it only returns the limit.
- `breath_weapon` `{"actor","area":{"point":"...","distance_m":3,"exposed":[{"target","basis","separation_m","harm"}]},"public"}`: Draconic only, up to 5 m, once per eight-hour rest. You declare who stands in it; the engine sets the DC, dice and damage type.
- The always-on bonuses (attribute, skill, HP, resistances, movement, Lucky, claws, Relentless endurance) are applied by the engine. Never add them to a `modifier`. The sheet lists them. An attack outcome with `relentless_endurance` means the orc stayed up at 1 HP.
- Attacks take no lighting term: do not impose a dim-light penalty on an Elf attacking within 30 m in ordinary dim light.

## 5. Save

Export about every ten meaningful turns, at milestones, on request and before ending a chat:

```sh
python caldris.py export save-0007.zip
```

Give the player both the archive and its receipt, and the receipt's SHA-256 in chat. Never claim a save is stored remotely unless that operation was actually verified. If a file or tool is unavailable, stop the affected play and report the blocker.

## 6. Do not

Invent dice, results, prices, consent, or saved state. Edit the database or files directly. Use legacy bare-revision calls for production play. Reveal DM scope, private tasks, audit output, source records or secrets to the player. Activate a campaign yourself: activation is one guarded transaction carrying the exact statement the player authored (BETA-LAUNCH.md), and staging refuses play until then.
