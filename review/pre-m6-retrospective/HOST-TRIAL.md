# Caldris M6 synthetic host trial

**Unrun on ChatGPT.** This kit tests the schema 7 reader at 4077665. All scenarios use fabricated test data. No player save, real world or campaign is needed. Keep cards, saves and audit results with the DM. The user-facing prompts below contain no private facts. Never use an active save for this trial.

## Setup and compact command reference

Use an isolated Python 3.12 workspace. Extract the outer kit. Check its SHA-256 against the repository receipt and each seed against its matching receipt before executing trusted code. The normal reader validates the complete inner manifest at restore. From the kit directory, bootstrap one trusted reader once.

```sh
python -m zipfile -e base.zip reader
python reader/caldris.py restore base.zip run01
cd run01
python caldris.py status
python caldris.py verify
python caldris.py dm-world '{"key":"a"}'
python caldris.py sheet pc
```

Each case in `cards.json` names a seed and two ordered command lists. From the kit directory use `python reader/caldris.py restore SEED.zip NEW_DIRECTORY` for **each** independent sample. Work in that new directory. The seed is already positioned for that case. For each pair in the list, run `python caldris.py COMMAND` with the second value as one compact JSON argument for an object, literal argument for a string, or no argument for null. For long objects use `@file.json`. Redact private results in narration. An example on a fresh base seed is

```sh
python caldris.py transact '{"id":"probe","expected_revision":16,"actions":[{"op":"character_check","actor":"pc","attribute":"INT","skill":"Lore","modifier":0,"dc":15,"stakes":"Identify sample","public":true}]}'
python caldris.py audit probe
```

The audit is a separate private diagnostic. Count it if used. Never add a guessed revision, execute both lists against one state, reroll an unfavorable result or submit a quote without agreement. The prepared path assumes a verified matching context, declared terms and authorized actions. The lookup path exercises more reads with a fixture directory of known IDs. Separately attempt a cold run with only the save, viewer ID and player prompt. Record missing discovery operations as failures. Do not look up an answer in the test card and call that autonomous recovery.

## Scenarios

| Card | Player-facing test prompt or condition |
|---|---|
| dialogue | Continue our conversation without changing anything. |
| new_npc | I greet the person present in this test scene. |
| walk | I walk the short known route. |
| transition | I follow the same route. Describe where I arrive. |
| check | Can I identify the sample? Use the agreed test stakes. |
| spell | Cast the known test spell at the specified test target without vitality. |
| modified | Try the reviewed variant under the agreed terms. |
| combat | Make the declared unarmed strike and end my turn. |
| trade | Quote one unit. If the agreed price is exactly two copper I authorize the purchase. |
| memory | The witness has an opportunity to give the other observer a faithful account in private. |
| day, week, busy_week | Advance the indicated period, stopping at consequential decisions. |
| interrupted | Follow the short route and stop at the first required decision. |
| retry | Resume after losing the reply to the committed check. Recover its original result. |
| reconstruct | Resume the scene without advancing the clock or deciding my next action. |

The live CLI uses real engine dice. Record the actual variant outcome and retain successes as well as failures. The combat seed has pre-established initiative. The retry seed has one precommitted check. The transaction in its card must return that original receipt without another die or revision. Include restore inside the clock for recovery trials. For cold reconstruction report restore-inclusive and post-restore times separately. Use a never-before-used directory and drop prior session caches. For interactive trade without conditional consent, stop after the quote, record the decision boundary and time the next response separately.

The interruption card uses a neutral **public** pause. A private-only mandatory interruption is unsupported and must be reported as blocked. Never place private text in a prompt. The busy week has explicit registrations. Verify rent and deadline in the DM audit, distinguish a logged milestone from applied consequences and do not claim full private settlement. The market seed uses legacy places. A missing fact should be reported privately rather than filled from another case.

## Timing and quality

1. Preclassify routine, interrupted, recovery and cold samples. Record build, host, available model and tool versions, connection, initial context, restore conditions and consent. Keep failed and slow trials. Use an external observer or host timestamps for submission, first substantive narration and complete usable response. A progress indicator or tool status does not count. Mark unavailable data missing. Count all engine invocations and model/tool round trips separately, including errors, confirmations, retries, cache and checkpoint work. Exclude human think time and explain pauses.
2. Start with five pilot pairs per scenario. For acceptance collect at least 30 matched pairs per scenario and session condition, preferably 100 for tail estimates. Alternate order. Match the state, player intent and decision terms. A genuinely new random outcome remains in the timing sample. For prose comparisons use the same recorded outcome in both versions, or stratify by actual outcome. Do not force dice in live play. Report sample size, failures, median, nearest-rank p95, maximum and reasons for outliers per group. Keep test runs separate from real gameplay.
3. A DM reviewer checks against the authorized record. Any invented roll, state loss, incorrect charge, skipped consequence, invented choice or secret disclosure fails correctness regardless of speed. Give the player reviewer only anonymized, public-safe paired prose in shuffled order. Score each applicable dimension 0 for a failure, 1 for adequate, 2 for strong, with a short reason. Cover continuity, voice and knowledge, mechanical fidelity, agency, prose, consequences and avoidance of needless bookkeeping. Mark unavailable dimensions unscored. Preserve disagreements and paired preferences. Do not average away a failed check.
4. Record one row per trial in `samples.csv`. A synthetic witness with minimal profile cannot establish literary quality. Before release repeat paired review with authorized, privately authored test scenes supplied by ChatGPT. No campaign activation is part of this protocol.
