# Merewick DM console · PG-0.3.1 · M7.2

Run these from the extracted kit with Python 3.12 or later. This is a trusted DM interface: keep its JSON, files and arguments private. The player supplies free-form intent, never code or command strings. When you insert text, use a subprocess argument list. Only the `player` field and the output of `show … --text` are meant for direct player use. Even an unexplained interruption can reveal timing, so narrate only effects the character can perceive.

What changed from PG-0.2:
- `view` plus `dm` became one `look`.
- Every `turn` now returns the changed scene (`context`), the next boundary (`next`) and a new stamp, so no read is needed after a commit.
- Restores require a trusted digest.
- Player views (`show`) have plain-text fallbacks.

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
```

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

The native M7 commands also work against an active slot. Use them for unusual adjudication:

```sh
python run/caldris.py --db run/state.sqlite look '{"viewer":"pg.rowan"}'
python run/caldris.py --db run/state.sqlite dm-pending '{}'
python run/caldris.py --db run/state.sqlite audit play.t001
```
