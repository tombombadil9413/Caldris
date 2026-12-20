# Caldris 6.0 · DM operating protocol (M7)

For ChatGPT, Claude and human DMs. This file ships in every portable save. It describes how to operate the engine; it adds no game rules. The engine owns facts, rules, dice, resources, the clock, scheduling, access and persistence. The DM owns intent, adjudication terms, portrayal and prose. Never narrate a roll, cost or outcome before the engine commits it. Never forward raw DM output to the player.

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
* `rejected: "invalid"` means the request itself was refused. Nothing changed. Correct it; do not reuse the id with different content.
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

Views: sheet, spellbook, inventory, journal, relationships, finances, routes, map (`args` layer and items; its text lists only disclosed names, connections and distances; `svg` is null when nothing is drawable yet, and the text still stands), calendar (`args` calendar), and creator (the viewer's own open draft, before confirmation). Each returns `data` for a rendered component and `text`, the mandatory plain-text fallback. Views are player projections of the viewer's own character and disclosed facts. Pass the player character as viewer. Offer views on request, not every turn. Perk tree and crafting queues have no projection yet; say so rather than improvise one.

### Images requested by the player

For **every** image request, automatically use [`caldris_default`](styles/caldris_default.json) for illustrations unless the player requests another treatment. This includes scenes, portraits, objects, creatures and landscapes. A request like “generate this scene as an image” needs no style clarification. Keep time, rolls, costs and canon unchanged.

1. Resolve “this” from the latest player-visible scene. Supply only observable details and established appearance. Never send private context, secrets, unrevealed map features or raw engine output to an image tool.
2. Classify the requested output. A map, diagram or UI uses its functional format by default. For a map, use the engine's player map SVG or its disclosed text directly. Preserve omissions and unknown geometry. A portrait of someone holding a map is still a portrait.
3. Run `image-prompt` with the player's request, visible scene and any explicit `style` or `format`. Specify overrides directly for any language or unusual wording. A style change replaces the entire default for one image, including its reference. Use `"style":"none"` to request no art direction. Never carry a previous override or reference forward.
4. Pass the returned `prompt` to the available renderer. When `primary_anchor` is present, attach the actual file at its `path` relative to the reader root as the **primary style reference**. Preserve character identity and composition from the scene. The style anchor contributes no people, costume, props, magic, weather or plot. A file path alone does not supply pixels.
5. If the default style has no packaged file, use the player's original chat reference and append the profile's `reference_use` when the host can pass it through. If neither source is available, use the written brief and disclose the missing visual reference. When no image renderer is available, provide the prepared prompt and identify the limitation. Never claim an attachment or render that did not happen. A checksum error requires a fresh verified copy.

```sh
python caldris.py image-prompt '{"request":"Generate this scene as an image","scene":"A boat rests against the empty quay in morning fog."}'
python caldris.py image-prompt '{"request":"Draw the same quay","style":"two-color linocut"}'
python caldris.py image-prompt '{"request":"Draw the mechanism","format":"diagram"}'
```

This command accepts JSON directly, from `@file` or stdin with `-`. It never opens a save. The required field is `request`. Optional `scene` supplies visible facts. Use `format` values `illustration`, `scene`, `portrait`, `landscape`, `item`, `creature`, `map`, `diagram` or `ui`. Explicit fields take precedence over common English shortcuts. Preserve requested cropping, lighting, viewpoint and aspect ratio independently of style. If the command is unavailable, apply the same selection rules and append the canonical JSON `brief` to the visible subject for default illustrations. Include `reference_use` when attaching the reference. Keep technical outputs legible even if the player explicitly opts into a style.

## 5. Save

Export about every ten meaningful turns, at milestones, on request and before ending a chat:

```sh
python caldris.py export save-0007.zip
```

Give the player both the archive and its receipt, and the receipt's SHA-256 in chat. Never claim a save is stored remotely unless that operation was actually verified. If a file or tool is unavailable, stop the affected play and report the blocker.

## 6. Do not

Invent dice, results, prices, consent, or saved state. Edit the database or files directly. Use legacy bare-revision calls for production play. Reveal DM scope, private tasks, audit output, source records or secrets to the player. Activate a campaign: there is no activation command, and staging refuses play.
