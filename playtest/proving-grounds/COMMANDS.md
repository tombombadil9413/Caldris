# Merewick DM console · schema 8

Run from the extracted kit in Python 3.12. This is a trusted DM interface. Keep its JSON, files and arguments private. The player supplies free-form intent, never code or command strings. Use an argument list with subprocess and JSON serialization when inserting text. Only the `player` projection is intended for direct player use. Even an unexplained interruption can reveal timing, so narrate only perceptible effects.

## Read before acting

```sh
python pg.py start
python pg.py verify
python pg.py view
python pg.py sheet
python pg.py dm
python pg.py person mara
python pg.py where bram
python pg.py event inn
python pg.py event q-punch
python pg.py price 1
python pg.py quote mend 0
python pg.py quote dart 3
```

Start once per fresh slot. Use `view` for concise time, money, resources, journal, current guard stamp and any private barrier. Use `dm` at scene changes for actual occupants, voices, local activity and routes. Look up a person for knowledge, a place for its features or an arc for its clues and developments. Quest keys are q-water, q-punch and q-bronze. Read more whenever the returned context is incomplete. Recheck after a restore or changed state.

## Commit one intention

Use `python pg.py turn KEY STAMP VERB ...`. Replace KEY with a unique short identifier, e.g. t001. Replace STAMP with the exact digest from the relevant view, dm or quote. Each success gives a new stamp and a receipt. Examples below are independent, never a playlist.

```sh
python pg.py turn t001 STAMP ask mara acceptable 'Ask for the retail price of bread'
python pg.py turn t002 STAMP buy 1 3
python pg.py turn t003 STAMP walk square-inn
python pg.py turn t004 STAMP wait 60
python pg.py turn t005 STAMP check INT Investigation 0 12 'Determine whether a mark is fresh'
python pg.py turn t006 STAMP mend rowan touch-confirmed
```

* A social request is acceptable or unacceptable when settled by circumstances. For genuine uncertainty use social_request with feasibility negotiable and a check containing skill, dc, modifier and stakes in a batch. Predeclare terms. A request alone conveys no inventory, agreement to work, memory or evidence.
* Quote the exact count before a sale. Buy requires the agreed total copper. It transfers stock. Eating, lodging and donations are separate. The opening retail offer has eight loaves. No other shop is assumed.
* Route suffixes are square-inn, square-smith, square-chapel, square-forest, forest-ruin and chapel-inn. Check current permissions, direction, weather and time. Travel can consume time itself. Wait takes additional whole seconds. Stop on a barrier and recompute time remaining. For a paused journey inspect `where rowan` and use e.g. `turn t007 STAMP resume 1 continue 'Lane is clear'` with its real generation, direction continue or return and basis. Check whether further advance is needed.
* Quote distance is in meters. Check living target, actual reach, consent or hostility, sight, gestures, mental focus and authored limitations before casting. Mend shorthand confirms touch and pays MP only. Reserve vitality for explicit informed decisions using the engine. Sun Dart requires attack parameters and legal combat timing. Use actual initiative, defense, mitigation, and rolls. No universal casting roll.
* An uncertain retry repeats the original key, stamp and identical arguments, even after restoration. A replay carries the original receipt alongside the current view. Changed input requires a new key and fresh preview. Never reroll a committed result. If rejected, inspect current state and cause first.

## Other native actions

Use `batch` with one JSON list argument for unconditional steps. Keep DM adjudications separate from ordinary actions. Time-consuming actions go last. The examples assume the stated facts have actually occurred.

```sh
python pg.py turn t008 STAMP batch '[{"op":"story","id":"pg.q-punch","transition":"discover","basis":"Heard the request"}]'
python pg.py turn t009 STAMP batch '[{"op":"story","id":"pg.q-punch","transition":"accept","participates":true,"basis":"Rowan explicitly volunteered"}]'
python pg.py turn t010 STAMP batch '[{"op":"journal_entry","viewer":"pg.rowan","id":"pg.square","observed":"A warning is on the board.","basis":"Read the posted notice"}]'
python pg.py turn t011 STAMP batch '[{"op":"travel","actor":"pg.jory","route":"pg.r-square-forest","mode":"walk","background":true}]'
```

Keep discovery separate from acceptance. Use story develop with a real stage or resolve with an authored ending after its prerequisites. Journal only observations. Use remember for persistent knowledge with observer, unique event and a memory object containing participants, fact, certainty, source, significance, consequences and confidential. Check actual transmission for indirect reports.

Example cast payload from a **separate practice test**. The partner does not exist in the opening seed. Replace all situational terms with verified facts. Never initiate a fight to run a test.

```json
[{"op":"cast","actor":"pg.rowan","target":"pg.practice","distance_m":3,"spell":{"id":"radiance.sun_dart","version":1},"public":true,"requirements":["somatic","mental","authored target and limitations satisfied"],"vitality":false,"harm":{"dr":0,"penetration":0,"susceptibility":"ordinary","wound":"acute","lethal":false,"injury_dc":15,"binary":"threshold"}}]
```

## Private scheduling

Follow the handoff schedule. Seven absolute intentions and one conditional intention have private barriers. A separate engine contract posts the 50 copper wage once at second 115200 from Mara's funded till to Nell's account. Never pay it manually. Day 1 midnight is second zero.

For an actual pending world/event/pg.warning, verify Edda's availability and any superseding decisions. If she posts it, use `python pg.py turn t012 STAMP settle warning notice posted 'Edda present and available at the board'`. This writes one scoped feature with its basis. If superseded, record the supported alternative outcome. Never delete an occurrence. Verify with `event warning` and `event square`. The player still needs to discover the notice.

| Key | Due | Check before settling |
|---|---:|---|
| warning | 36000 | Notice only. No automatic closure. |
| inspect | 39600 | Jory's availability. Commit any real journey separately. |
| records | 43200 | Mutual consent and presence. Record actual communications separately. |
| salvage-approach | 64800 | Silas's opportunity and intent. No automatic journey. |
| salvage-attempt | after real arrival | Check access, opportunity and custody again. |
| review | 118800 | Evidence actually known. No inferred authority. |
| order | 129600 | Actual tools and supplies. |
| donations | 151200 | Verified stock only. |

Only after a settled approach, an actual journey to the ruin and continued opportunity, issue `batch '[{"op":"trigger_milestone","id":"pg.salvage-attempt","basis":"Confirmed arrival and opportunity"}]'` using a fresh key and stamp. Resolve the pending intention privately. A feature alone cannot move a person, convey knowledge, transfer property, close a road or pay money. The receipt, punch, plate and sack are narrative evidence only. This kit has no registered lease, station or ownership rights for them. Stop unsupported mechanical consequences explicitly.

## Engine and transfer

The console delegates to the bundled kernel. For direct reads use the restored reader. Replace run with the active slot throughout.

```sh
python run/caldris.py --db run/state.sqlite dm-guard '{}'
python run/caldris.py --db run/state.sqlite dm-scope '{"viewer":"pg.rowan"}'
python run/caldris.py --db run/state.sqlite dm-world '{"key":"pg.q-punch"}'
python run/caldris.py --db run/state.sqlite dm-travel-quote '{"actor":"pg.rowan","route":"pg.r-square-inn","mode":"walk"}'
python run/caldris.py --db run/state.sqlite dm-pending '{}'
python run/caldris.py --db run/state.sqlite audit play.t001
```

For native commits pass `transact @request.json` for ordinary actions or `adjudicate @request.json` for scoped DM actions. Use a JSON object with unique id, expected_revision from the current dm-guard revision, guard equal to that whole object and actions as an array. Native market-quote and cast-quote take JSON. Console price and quote call those functions. Never bypass guards or use fixture writes.

```sh
python pg.py save progress.zip
python pg.py --slot continued restore progress.zip
python pg.py --slot continued verify
python pg.py --slot continued dm
```

Keep progress.receipt.json beside progress.zip. Compare the returned resume identity and clock before continuing. Use a fresh output name and a fresh restore folder each time. Select the intended slot on every subsequent command. Old cached views expire after restoration. Use one active timeline.
