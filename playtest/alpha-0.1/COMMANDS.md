# Merewick DM console · controlled alpha A0.1 · M8 runtime

Run these from the extracted kit with Python 3.12 or later. This is a trusted DM interface: keep its JSON, files and arguments private. The player supplies free-form intent, never code or command strings. When you insert text, use a subprocess argument list. Only the `player` field and the output of `show … --text` are meant for direct player use. Even an unexplained interruption can reveal timing, so narrate only effects the character can perceive.

The console is the PG-0.3.1 console on the M8 runtime. What A0.1 adds:
- `buy ITEM COUNT TOTAL` for every offer; `price ITEM COUNT` quotes it;
- `rest SECONDS`;
- `persuade` (a contested social request);
- native character creation (`choices`, `create`);
- creature, crafting and combat templates (below).

DM-PROTOCOL.md governs how these are used.

## Read

```sh
python pg.py start                       # verified seed restore, then look
python pg.py look                        # session, scoped scene, stamp, next, dm_only
python pg.py --text show sheet           # player-safe text; also map, journal, inventory, …
python pg.py views                       # list the supported player views
python pg.py person mara                 # one NPC's knowledge (DM only)
python pg.py where bram
python pg.py event inn                   # a place's features, an arc's clues, an event's state
python pg.py event q-punch
python pg.py price 1                     # retail quote for N loaves
python pg.py price linen 3               # any offer: loaf, hardtack-ration, dagger, shortsword, leather,
                                         #   linen-bandage-roll, herbal-poultice, linen (requires co-presence)
python pg.py quote mend 0                # spell quote at distance in metres
python pg.py quote dart 3
python pg.py sheet                       # full engine sheet (DM)
python pg.py verify
```

`look` is a full reconstruction. Call it on opening, after a restore, and whenever a turn returns `context: null`. The quest keys are q-water, q-punch and q-bronze.

## Commit one intention

```sh
python pg.py turn KEY STAMP VERB ...
```

- **KEY** is a new short identifier for each new intention, for example t001.
- **STAMP** is the `stamp` from the latest `look`, `turn` or quote.

The examples below are independent of each other. They are not a playlist.

```sh
python pg.py turn t001 STAMP ask mara acceptable 'Ask for the retail price of bread'
python pg.py turn t002 STAMP buy 1 3
python pg.py turn t003 STAMP walk square-inn
python pg.py turn t004 STAMP wait 60
python pg.py turn t005 STAMP check INT Investigation 0 12 'Determine whether a mark is fresh'
python pg.py turn t006 STAMP mend rowan touch-confirmed
python pg.py turn t007 STAMP buy dagger 1 200
python pg.py turn t008 STAMP rest 28800
python pg.py turn t009 STAMP persuade linet Persuasion 13 0 'A small favour' 'Ask Linet to teach the bandage pattern'
```

`persuade TARGET SKILL DC MODIFIER STAKES REASON` is a `negotiable` social request with a declared check. Use it only when the outcome is genuinely uncertain. `mend` targets are person suffixes (rowan, mara …); with a created character, use that character's suffix.

How to read the result (the exit status is 0 only when the turn committed):

| Result | Meaning | Do next |
|---|---|---|
| `committed: true` | The receipt is final. `context` is the DM-only scene after the turn, including any private `pending` work. | Narrate from it. If `context` is null, call `look`; the commit still stands. |
| `context: {"unchanged": true}` | The scene is identical to the last one this slot returned. | Reuse that context. If you no longer have it (a new chat, say), call `look`. |
| `committed: true, retry: true` | An identical request was already committed. | Use the original receipt. Never reroll. |
| `rejected: "stale"`, `readjudicate: true` | The world changed since that stamp. Fresh `context` and a fresh stamp are included. | Decide again from the new context. Send under a **new** key. |
| `rejected: "invalid"` | The request was refused and nothing changed. | Fix the cause, then use a new key. |
| `next.required` | A boundary must be handled first: `settle_pending` (see `dm_only`), `answer` or `finish_round`. | Resolve it before any dependent action. |

Rules for specific actions:
- **Social requests.** A request is `acceptable` or `unacceptable` when the circumstances settle it. For genuine uncertainty, use a `batch` with `social_request` (feasibility `negotiable`) and a check carrying skill, dc, modifier and stakes. Declare the terms first. A request alone conveys no inventory, agreement to work, memory or evidence.
- **Buying.** Quote the exact count before a sale. `buy` needs the agreed total in copper, and it transfers stock. Eating, lodging and donations are separate. The opening retail offer is eight loaves, and no other shop is assumed.
- **Routes.** The route suffixes are square-inn, square-smith, square-chapel, square-forest, forest-ruin and chapel-inn. Travel takes time itself, and `wait` adds whole seconds. If a journey stops at a barrier, check `where rowan` and use `turn t007 STAMP resume GENERATION continue|return 'basis'`.
- **Casting.** Distances are in metres. Check the target, reach, consent or hostility, sight, gestures and focus before casting. `mend` pays MP only. Sun Dart needs attack parameters and legal combat timing (use `batch`). There is no universal casting roll.
- **Retries.** An uncertain retry repeats the original key, stamp and identical arguments, even after a restore. A changed input needs a new key.

## Other native actions

Use `batch` with one JSON list for unconditional steps. Keep DM adjudications separate from ordinary actions, and put time-consuming actions last. These examples assume the stated facts have actually happened.

```sh
python pg.py turn t008 STAMP batch '[{"op":"story","id":"pg.q-punch","transition":"discover","basis":"Heard the request"}]'
python pg.py turn t009 STAMP batch '[{"op":"story","id":"pg.q-punch","transition":"accept","participates":true,"basis":"Rowan explicitly volunteered"}]'
python pg.py turn t010 STAMP batch '[{"op":"journal_entry","viewer":"pg.rowan","id":"pg.square","observed":"A warning is on the board.","basis":"Read the posted notice"}]'
python pg.py turn t011 STAMP batch '[{"op":"travel","actor":"pg.jory","route":"pg.r-square-forest","mode":"walk","background":true}]'
```

- Keep discovery separate from acceptance.
- Use story `develop` with a real stage, or `resolve` with an authored ending once its prerequisites are met.
- Journal only observations.
- For persistent knowledge, use `remember` with an observer, a unique event and a memory object containing participants, fact, certainty, source, significance, consequences and confidential.

## Combat

The creatures are DM-placed: `pg.c-skeleton` and `pg.c-rat` at the Old Sluice, and `pg.c-lynx` in Alderbank. None of them acts by itself. You adjudicate each creature's turn, using the engine for every roll. Combat begins only from actual decisions; avoidance (`check AGI Stealth …`), withdrawal and talk stay open.

```sh
python pg.py turn c1 STAMP batch '[{"op":"move_item","actor":"pg.rowan","lot":"weapon.quarterstaff","count":1,"location":"both","public":false}]'
python pg.py turn c2 STAMP batch '[{"op":"start_battle","actors":["pg.rowan","pg.c-rat"],"public":true}]'
python pg.py turn c3 STAMP batch '[{"op":"attack","actor":"pg.rowan","target":"pg.c-rat","reason":"Quarterstaff strike","weapon":{"id":"weapon.quarterstaff","version":1},"skill":"Blunt Weapons","attribute":"STR","modifier":0,"advantage":false,"disadvantage":false,"harm":{"dr":0,"penetration":0,"susceptibility":"ordinary","wound":"acute","lethal":true,"injury_dc":15,"binary":"threshold"},"public":true}]'
python pg.py turn c4 STAMP batch '[{"op":"attack","actor":"pg.c-rat","target":"pg.rowan","reason":"The rat bites","weapon":null,"skill":"Unarmed","attribute":"STR","modifier":0,"advantage":false,"disadvantage":false,"harm":{"dr":0,"penetration":0,"susceptibility":"ordinary","wound":"acute","lethal":true,"injury_dc":15,"binary":"threshold"},"public":true}]'
python pg.py turn c5 STAMP batch '[{"op":"end_turn","actor":"pg.c-rat","public":true}]'
python pg.py turn c6 STAMP batch '[{"op":"end_battle","actor":"pg.rowan","public":true,"resolution":"withdrawal","reason":"Rowan backs out"}]'
```

- `skill` must be the held weapon's own proficiency: Blunt Weapons for a quarterstaff, Bladed Weapons for a dagger or shortsword. The engine refuses any other.
- Only the active combatant can end the battle, on its own turn.
- Declare `harm` before the dice. Against the skeleton (nonliving), `wound` must be `structural` or `catastrophic`; a biological wound is refused.
- A creature's natural attack uses `"weapon":null` and the authored skill and attribute (the rat's bite: Unarmed, STR; damage comes from its program). `python run/caldris.py --db run/state.sqlite sheet pg.c-rat` shows the DM sheet.
- Award creature XP only with `creature_reward` after a real resolution. Each creature pays at most once, within its ceiling.

## Crafting

Learn the plan from a real source, then start, work and finish it on the Sewing kit. Rowan carries the kit; a created character must acquire it first.

```sh
python pg.py turn k1 STAMP batch '[{"op":"learn_recipe","actor":"pg.rowan","recipe":{"id":"recipe.item.linen_bandage_roll","version":1},"source":"Studying a bandage roll","public":true}]'
python pg.py turn k2 STAMP batch '[{"op":"start_project","actor":"pg.rowan","project":"bandages","recipe":{"id":"recipe.item.linen_bandage_roll","version":1},"station":"pg.sewing_kit","quality":"standard","batch":1,"public":true}]'
python pg.py turn k3 STAMP batch '[{"op":"work_project","actor":"pg.rowan","project":"bandages","seconds":1800,"public":true}]'
python pg.py turn k4 STAMP batch '[{"op":"finish_project","actor":"pg.rowan","project":"bandages","public":true}]'
```

Starting the project debits 2.2 m² of linen. Finishing it rolls Tailoring and yields five rolls. The quality follows the roll, and a choice may be required (`resolve_project`). A finished project cannot be finished again.

## Characters

```sh
python pg.py --slot new start                          # a fresh slot for the new character
python pg.py --slot new create pg.wren new-character.json
python pg.py --slot new choices pg.wren                # the creator's choices for an existing draft
```

- `create` edits a draft and confirms it if it is legal. If it is not legal, the draft is kept and the reply gives the reason and the choices; edit the JSON and run `create` again.
- A slot holds one new character, who becomes that slot's player character. Rowan remains in the world.
- Only the legacy synthetic human ancestry, the synthetic origin and the rows in AVAILABILITY.md are accepted. The engine refuses anything else.

## Private scheduling

There are seven absolute intentions and one conditional intention behind private barriers. When one is due, the turn stops there, `next.required` reads `settle_pending`, and `dm_only` carries the task. A separate engine contract pays a 50 copper wage once at second 115200; never pay it manually. Day 1 midnight is second zero.

To settle a pending item after checking its conditions, use for example `turn t012 STAMP settle warning notice posted 'Edda present and available at the board'`. This writes one scoped feature with its basis. If the item has been superseded, record the supported alternative instead. Never delete an occurrence.

| Key | Due | Check before settling |
|---|---:|---|
| warning | 36000 | Notice only. No automatic closure. |
| inspect | 39600 | Jory's availability. Commit any real journey separately. |
| records | 43200 | Mutual consent and presence. Record actual communications separately. |
| salvage-approach | 64800 | Silas's opportunity and intent. No automatic journey. |
| salvage-attempt | after real arrival | Access, opportunity and custody, checked again. |
| review | 118800 | Evidence actually known. No inferred authority. |
| order | 129600 | Actual tools and supplies. |
| donations | 151200 | Verified stock only. |

Only after a settled approach, an actual journey to the ruin and continued opportunity, issue `batch '[{"op":"trigger_milestone","id":"pg.salvage-attempt","basis":"Confirmed arrival and opportunity"}]'`. A feature alone cannot move a person, convey knowledge, transfer property, close a road or pay money. The receipt, punch, plate and sack are narrative evidence only.

## Save and transfer

```sh
python pg.py save progress-1.zip                              # prints the receipt, including sha256
python pg.py --slot continued restore progress-1.zip SHA256    # verified restore into a fresh slot
python pg.py --slot continued look
```

- Give the player the archive, its receipt and the SHA-256 after each save.
- On resume, `restore` refuses a digest that does not match. `@receipt.json` is also accepted, but it only proves anything if the receipt came by a trusted route.
- Use a new save name and a fresh slot every time, and keep to one active timeline. Old stamps are unknown in a new slot; call `look` there.

The native commands also work against an active slot. Use them for unusual adjudication:

```sh
python run/caldris.py --db run/state.sqlite look '{"viewer":"pg.rowan"}'
python run/caldris.py --db run/state.sqlite dm-pending '{}'
python run/caldris.py --db run/state.sqlite audit play.t001
```
