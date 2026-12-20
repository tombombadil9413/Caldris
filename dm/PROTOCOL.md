# Caldris 6.0 · DM operating protocol (M7)

For the trusted DM: ChatGPT, or a person running the engine. This file ships in every portable save. It describes how to operate the engine; it adds no game rules. The engine owns facts, rules, dice, resources, the clock, scheduling, access and persistence. The DM owns intent, adjudication terms, portrayal and prose. Never narrate a roll, cost or outcome before the engine commits it. Never forward raw DM output to the player.

## 1. Resume

Resume only from an archive whose SHA-256 you trust because it reached you separately from the archive: the player's saved receipt, a published checksum, or a digest you recorded at export. A receipt that arrived inside the same message or download as the archive is only as trustworthy as that channel. This is integrity against a trusted digest, not a signature.

```sh
python caldris.py verify-restore save.zip slot SHA256      # or @save.receipt.json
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
* The result contains `receipt`, `context` (the new scoped scene and guard; `unchanged` when the cache token you passed still matches) and `next`. Use the returned guard for the next turn. A normal turn needs no separate read before or after.
* A rejected turn (`committed: false`, exit code 1) changes nothing and returns the current guard and `next`. Correct the request; do not retry the same id with different content.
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

The original delivery time, status and history stay unchanged. The review, its reviewer, evidence and actual time are recorded separately. Effects that are not a local feature (money, inventory, relationships) are applied afterwards through their normal operations. A review may be settled before a legacy player decision that may depend on it. A schema-8 save migrated by the M6.1 reader lacks this queue and fails verification; run `migrate-m61` into a fresh file.

## 4. Player views

```sh
python caldris.py views
python caldris.py view '{"view":"sheet","viewer":"pc"}'
python caldris.py --text view '{"view":"journal","viewer":"pc"}'
```

Views: sheet, spellbook, inventory, journal, relationships, finances, routes, map (`args` layer and items), calendar (`args` calendar). Each returns `data` for a rendered component and `text`, the mandatory plain-text fallback. Views are player projections of the viewer's own character and disclosed facts. Pass the player character as viewer. Offer views on request, not every turn. Perk tree and crafting queues have no projection yet; say so rather than improvise one.

## 5. Save

Export about every ten meaningful turns, at milestones, on request and before ending a chat:

```sh
python caldris.py export save-0007.zip
```

Give the player both the archive and its receipt, and the receipt's SHA-256 in chat. Never claim a save is stored remotely unless that operation was actually verified. If a file or tool is unavailable, stop the affected play and report the blocker.

## 6. Do not

Invent dice, results, prices, consent, or saved state. Edit the database or files directly. Use legacy bare-revision calls for production play. Reveal DM scope, private tasks, audit output, source records or secrets to the player. Activate a campaign: there is no activation command, and staging refuses play.
