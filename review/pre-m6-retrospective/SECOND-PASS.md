# Speed, quality and the cost of a Caldris turn

**Engineering response to [ChatGPT’s proposal](CHATGPT-SPEED-AND-QUALITY.md)** · Independent retrospective on [M6.0, schema 7](https://github.com/tombombadil9413/Caldris/tree/407766596830afaad87b57cad218b4b506538afb). This is a review and a set of disposable experiments. No implementation milestone, mechanic, campaign, acceptance contract or release is authorized here.

**I support measuring DM workload at the M6.1 review.** I would make correctness and the ability to assemble a bounded, current scene the immediate gate. I would defer a hard call-count gate on a production interface until an authorized host adapter exists. I would treat the proposed 3–30 second ranges as hypotheses for paired host trials. We have zero real ChatGPT gameplay timing samples in this review. Nothing here establishes an improvement over the player’s reported 1–3 minute simple turns and 5–10 minute updates.

**My first priority is safe context reuse.** A restore followed by a different choice can make both public and DM cache checks accept the abandoned choice as current. The most useful optimization is to make one relevant, trustworthy read sufficient for a decision. Shaving bytes from every action is less valuable.

## 1. What a turn currently costs

[Turn scripts](turns.py) · [Full per-command measurements](turn-results.json) · [Portable host trial](HOST-TRIAL.md)

I exercised 16 scripts on separate copies of one initial state per scenario. The 93 command invocations across both path sets ran 50 times each, for 4,650 timed invocations. All [181 existing tests passed](second-pass-suite.txt) on the pinned build. The newly reproduced defects sit outside those assertions. **Prepared** means prior identifiers, terms and relevant context are known. **Lookup** includes the reads listed in the results, starting from fixture handles. These are measured example paths, not proofs about minimum calls. **Goal** is my proposed count of external engine invocations after scoped reads and projections exist. It is an estimate, with each real choice or creative intervention counted separately. A transaction that returns too little data to narrate safely does not qualify.

| Scenario | Calls | Goal | Fields | Bytes in / out | Warm ms | Fresh process ms |
|---|---:|---:|---:|---:|---:|---:|
| dialogue | 0 / 1 | 0–1 | 1 | 22 / 337 | 1.7 / 3.3 | 165.3 / 335.4 |
| new npc | 2 / 4 | 1–2 | 6 | 99 / 885 | 10.5 / 14.3 | 568.4 / 629.7 |
| walk | 1 / 5 | 1 | 12 | 176 / 2372 | 16.3 / 24.7 | 671.4 / 921.0 |
| transition | 2 / 6 | 1–2 | 13 | 187 / 2657 | 15.2 / 23.8 | 810.0 / 928.0 |
| check | 1 / 3 | 1 | 11 | 184 / 2227 | 8.3 / 12.9 | 404.7 / 443.7 |
| spell | 1 / 5 | 1 | 25 | 429 / 3684 | 20.4 / 30.6 | 666.7 / 1100.9 |
| modified | 1 / 5 | 1–2 | 28 | 494 / 3831 | 15.6 / 22.1 | 637.8 / 674.6 |
| combat | 1 / 4 | 1–2 | 25 | 415 / 4324 | 11.2 / 13.7 | 502.6 / 539.4 |
| trade | 1 / 4 | 1–2 | 20 | 352 / 2002 | 10.2 / 14.2 | 592.3 / 1177.9 |
| memory | 1 / 4 | 1–2 | 21 | 663 / 969 | 14.0 / 18.3 | 506.9 / 803.0 |
| day | 1 / 2 | 1 | 4 | 82 / 205 | 3.5 / 5.0 | 315.8 / 353.9 |
| week | 1 / 2 | 1 | 4 | 83 / 206 | 3.6 / 4.7 | 308.4 / 322.9 |
| busy week | 4 / 5 | 1–2 + decisions | 7 | 107 / 2286 | 8.3 / 11.6 | 1242.7 / 1348.6 |
| interrupted | 2 / 6 | stop + review | 13 | 187 / 3112 | 8.5 / 10.7 | 777.0 / 940.3 |
| retry | 2 / 4 | 2–3 | 13 | 201 / 4965 | 25.2 / 38.2 | 575.4 / 634.0 |
| reconstruct | 6 / 6 | 1–2 after restore | 6 | 78 / 2774 | 6.2 / 8.5 | 790.4 / 894.3 |

Pairs in the calls column are prepared / lookup. Timings, bytes and fields are for the lookup path. Input and output count compact UTF-8 payloads, excluding command names, database flags, shell quoting, local archive bytes and transport. Fields count supplied argument leaves including metadata, empty containers and optional terms. The JSON lists their paths, every command, individual request and response sizes, read response bytes, repeated string values, retry count and net changed rows by table. Repeats count identical string literals after their first occurrence. Rows are compared by rowid and stored values across all user tables outside timing. This detects logical changes, not physical writes or rows examined internally.

Timings are **local milliseconds**, median / nearest-rank p95. Each nonempty path ran 30 times with the Python modules loaded and 20 times with a new interpreter per invocation. Both use the published CLI parser, a fresh connection per command, serialization and real file-backed commits. Fresh-process timing includes subprocess startup, argument transfer and captured output. It does not flush the OS cache. Fixture setup, cloning and diagnostics are excluded. Restore is included in the retry row. Reconstruction starts from an available database. See JSON for prepared timing, platform and maxima. The shared runner also performed other diagnostics during portions of the run. Small samples and process contention limit timing comparisons.

The benchmark used controlled test dice, identical initial snapshots and equal serialized responses within each path. Both paths produced the same complete final database rows in all 16 cases. The branch probes checked a failed paid modification, restored retry without another die, seven rent periods, a deadline, a neutral pause and physical arrival. These assertions preserve existing behavior, including known gaps. A separate smoke test restored and exercised all 16 lookup cards through the normal CLI without substituting a dice source.

### Which work is actually required

| Case | Work that can be combined | Keep explicit |
|---|---|---|
| Dialogue and introduction | Reuse current voice, knowledge and scoped agenda. Return the profile with introduction. | Zero calls only for a verified, unchanged scene with no due work, persistent fact or time passage. The DM chooses portrayal and whether a new fact matters. |
| Walk and transition | Resolve the known exit, weather and actual arrival. Return destination changes and relevant people on success. | These two scripts use the same short 100 m route. Walk assumes destination context is known. Ambiguous destinations, risk and interruption can require another decision. |
| Check, known spell and modification | Fetch eligible terms from current actor and pinned definitions. Retain actual rolls and costs. | The DM specifies stakes, DC and situational terms. The player chooses target and payment authority. The failed modification uses a reviewed variant. A novel modification needs prior adjudication. |
| Combat | Batch the declared strike and end of turn when both are unconditional. | No automatic turn ending, defense, reaction or follow-up that depends on a hit. |
| Trade | Return a quote with pinned lots, customer and price. Accept it by reference. | Keep price consent and recheck stock, terms and liquidity. One call requires existing authorization. The measured success uses legacy locations. |
| Memory | Return the full relevant claim when available and bind the source by reference. | Keep speaker, recipient, actual opportunity, certainty and paraphrase or distortion. Never infer comprehension from an excerpt. |
| Day and week | Settle eligible work through the next barrier. Return the consequential deltas. | The busy week has explicit registrations, seven payments, a deadline and a milestone. Its log does not establish applied narrative consequences. |
| Interrupted trip, recovery and reconstruction | Include the authoritative stopping point, relevant pending work, recent changes and retry receipt. | Stop at a genuine decision. Recover a committed response by its original request. Restore, retries and all extra reads count. |

**Cold discovery remains incomplete.** Fixture identifiers are supplied by the scripts. A status read has no protagonist directory. In the base seed the scene is null even though the actor has a location. The legacy inventory view cannot discover the live offer ID, the location record cannot identify every present person, and the social excerpt can omit the decisive final sentence. The six-call reconstruction is a partial reconstruction with hints. An unassisted fresh host lacks the full directory. Counting that as a successful six-call cold resume would overstate coverage.

## 2. Broader mechanical and persistence findings

[Cross-system probes](depth.py) · [Results](depth-results.json)

**Restore can preserve the wrong answer in a cache.** I saved at revision 16, recorded “Accepted” in a public observation and private memory, restored the save and recorded “Refused” instead. Both current records were correct when fetched directly. Both old cache tokens compared equal and both checks returned unchanged. [Public context](../../engine/kernel.py) and [DM context](../../engine/social.py) use the preserved save identity and scope revision. Divergent continuations can reuse both.

Invalidate host caches on every restore, import and timeline selection. Bind each cache to a restore session and a stamp for the precise dependency set, including audience, viewer, edition, presence, knowledge, active appointments and disclosure policy. Across stateless clients a session reset alone is insufficient. Give changed scopes fresh persisted version identities or compare a fingerprint of their bounded dependencies. A repeated integer revision is insufficient. Preserve save identity and transaction replay. Test two divergent restores, an unchanged reload, an unrelated actor change, identical retry, viewer switch and a stale pending decision. A decision must bind the state it was previewed against.

**Armor depends on the input path.** I equipped real torso armor with DR 3 and varied the declared DR independently. The attack and trauma use 4 raw points. The synthetic spell has 5 points on the physical channel.

| Equipped / declared DR | Scalar trauma | Typed bludgeoning trauma | Unarmed hit | Spell |
|---|---:|---:|---:|---:|
| 0 / 0 | 4 | 4 | 4 | 5 |
| 0 / 3 | 1 | 1 | 1 | 2 |
| 3 / 0 | 4 | 1 | 1 | 5 |
| 3 / 3 | 1 | 1 | 1 | 2 |

The typed hit and ordinary attack consult equipped armor. Scalar trauma and the spell rely on supplied terms. This compounds the [ward discrepancy](FIRST-PASS.md). Preserve explicit non-armor protection and authored bypass. Resolve applicable equipment once from a defined source and distinguish situational protection from an asserted total. Do not assume every spell is armor-eligible. The meaning of the synthetic physical channel needs a source ruling before treating spell damage as mechanically wrong.

**A private stop has no safe general representation yet.** An unprompted milestone at second 60 logged privately and the 288-second walk completed. With a prompt a separate ordinary advance displayed the exact supplied test marker and stopped. A neutral public decision persisted through restore. Prompt text is explicitly public in this path. The test did not demonstrate an automatic leak of private canon. It demonstrates why private mandatory adjudication cannot use this field. Add separate private pending work, affected scope and durable continuation. Unknown impact blocks further dependent work at the occurrence time.

**A traveler can earn unavailable work.** The same actor started a stationary alchemy project, departed, queued 200 seconds of production and restored mid-trip at second 150. At second 300 the actor was at B with 200 credited seconds, 13 material units left and exactly three rent periods totaling 15 copper. Replaying the continuation returned the same receipt. Correct bookkeeping can preserve a physically impossible outcome. Revalidate effective presence at assignment and each settlement boundary. A legacy offer also failed with both actors at canonical A and rolled back. Preserve the original offer’s location and explicitly resolve typed geographic identity.

**Settlement order still matters.** Ordinary half-copper claims for 2, 3, 4, 5 and 8 buyers left exactly the rounded-up aggregate reserve. With individually agreed adjustments, paying first failed and rolled back in every group. Recording all agreed waivers first succeeded in every group and replay after restore changed no rows. Keep the reserve. Preview the funding gap and proposed safe order within a single authorized transaction. Reject changed terms and never generate consent. Mixed-direction debts, refusal and non-half residuals need additional coverage.

## 3. Where more data matters

[Scaling probes](scale.py) · [Distributions and SQLite instruction counts](scale-results.json)

* **Sparse exits.** The current player query found the one known route at the end of 25 exits. At 10,000 exits it returned an empty list in 0.61 ms p95. A test query beginning with the viewer’s known items found the correct final exit in 0.018 ms p95 and matched a targeted reference read. Filtering after the raw limit discards the route. The experimental query assumes an already authorized origin and existing discovery semantics. It does not implement the proposed fact-specific permissions or safe pagination. A widely traveled character with many unrelated discoveries can make that query expensive. Compare a visible-exit index keyed by viewer and origin against it before choosing.
* **Unrelated population and append-only history.** Adding 10,000 unrelated people left the full world read at about 250 SQLite instructions. With 100,000 local chronicle rows and 100,000 witness memories, bounded reads took about 330 and 110 instructions respectively. Preserve these indexed paths.
* **Local agenda.** Returning ten upcoming appointments required about 190 instructions in isolation, 170,020 with 10,000 pending, and 800,190 with 100,000 completed and ten pending. In the last case full world context reached 89.7 ms p95, close to the 100 ms local target. A scratch table keyed by subject, due time and event returned the identical ten appointments in roughly 100 instructions and 0.017 ms p95 for the agenda alone. This excludes construction, storage and maintenance. A persisted index must be updated on commitment, cancellation, settlement, correction, migration and fork. Rebuild it from authoritative commitments at checkpoints and test equivalence.
* **Due work.** The isolated weekly advance took 0.78 ms p95 with an empty queue, 0.63 ms with 100,000 later events, 0.92 ms with ten due and 10.14 ms with 1,000 due. All future events remained pending, and all due events resolved. The small difference between quiet runs is timing noise. These are generic silent events on in-memory snapshots, excluding copy time and disk durability. The file-backed busy week separately verified seven payments totaling 14 copper, an expired deadline and a milestone. It wrote one aggregated payment row. Neither experiment measures creative judgment.

Thirty reads per case and twenty advances per queue size. The hub came through the regular authored import. The local index stress test bulk-loads synthetic database rows, including placeholder parent references outside the 10,000-per-kind authoring limit. It isolates query cost and is deliberately unsuitable for gameplay, migration or checkpoint claims. The 100,000 completed appointments are a stress case. Instruction counts are approximate to ten steps. No production index, command or schema was changed.

## 4. Proposed turn contract and trade-offs

**Choose scoped reads and typed actions on the existing transaction dispatcher.** Begin with an explicit viewer, actor, timeline/session, state revision and relevant context stamp. Reuse a stable intent ID on retries. Limit each action to its specific choices and reviewed terms. A compact response should return the committed revision, elapsed time, public outcome, relevant resource and scene changes, scoped invalidations and whether work remains. Keep private effects in an independently authorized projection and retain detailed rolls, terms and receipts in the audit. Enforce role boundaries server-side even when a host bundles several reads. A DM-only lookup never becomes a public field by default.

| Option | Benefit | Risk and disposition |
|---|---|---|
| Bundle existing reads and batch writes | Minimal migration. Good first comparison. | Extra data and stale snapshots remain possible. Use one consistent read snapshot and fail stale commits. |
| Typed requests with optional contextual results | Can replace status, sheet and definition rereads on common turns. Maintains existing mechanical handlers. | Needs dependency tracking and tests for missing qualifiers. Preferred after correctness fixes. |
| General free-form dispatcher | Short apparent requests. | Creates an implicit second adjudicator for ambiguous intent, prices and tactics. Leave interpretation with ChatGPT. |
| New command per scenario | Easy to optimize one workflow. | Multiplies validation paths, replay formats and migration obligations. Reserve for a demonstrated bottleneck. |

**Measured comparison.** The prepared spell removed four lookup invocations, with 324 input bytes versus 429. The prepared check used 182 versus 184 bytes despite removing two calls. The trade took one commit with prior consent and a known quote. A real quote and later approval require two distinct operations. These examples show why eliminating repeated reads matters more than compressing already short commands. The prepared variants depend on previous knowledge. They do not prove a new context API works.

[Offline comparisons](paired.py) reconstructed seven full requests byte for byte. Replacing a previously confirmed block with a 32-character reference reduced spell input from 324 to 241 bytes, modification from 367 to 284, combat from 410 to 327, memory from 607 to 440 and trade from 223 to 182. Check and walk stayed at 182 and 105. [Results](paired-results.json) exclude issuing the reference. These are size estimates for the final commit only. No production resolver or extra model step was simulated. For an unfamiliar claim, send the complete relevant source first. The assumed harm block is reusable only when its actual source, eligibility, target and situational terms match. Never reuse mutable DR blindly.

**Decision boundaries.** Before rolling or paying, validate the actor and every participant, presence, available terms, commitments, quote and explicit choices. Return a narrow missing-term response for an unresolved choice. If time has already advanced to a genuine barrier, commit only the settled prefix and a durable continuation. A retry returns the same pending state or receipt. Revalidate dependencies at continuation. Return only the player-visible prompt to the player. Do not batch a discretionary action after hidden information that could change the decision. Distinguish current context from a historical receipt when a later transaction has already committed.

**Persistence.** Keep atomic SQLite commits on each change and the approved portable cadence of about ten meaningful turns plus milestones, manual saves and thread transitions. In 20 trials the verified export p50/p95 was 81/97 ms on the small synthetic save and 1,036/1,092 ms on a copy of the inactive full staging checkpoint. Separate restore was 31/36 ms and 469/547 ms respectively. The staging copy contains catalogue content and no campaign history. These are local snapshot operations, excluding external transfer. [The current exporter](../../engine/portable.py) validates the snapshot and independently restores the artifact. Preserve the independent check. Reuse immutable file metadata when safely pinned, measure any actual savings and report any export failure separately from a committed action. Never retry an action to retry its export. Assume no background worker or guaranteed durable host storage.

**Migration.** Keep old transaction requests and results immutable. Store expanded, versioned terms with any new request for exact replay. Scope new tokens to a current session and discard incompatible tokens on restore. Build pending indexes from validated active records on a copy. Old records missing commitment, place or travel facts require explicit resolution before dependent play. Never infer a narrative consequence from a historical log or fabricate movement from current weather.

## 5. Recommended gates

| Review | Evidence to require |
|---|---|
| M6.1, if authorized | Identity, presence, disclosure, explicit commitments, private barriers, scoped invalidation and divergent-restore tests. Prove sparse exits, local agendas, checkpoint equivalence and correct continuation. Publish per-turn read and decision budgets, together with misses. |
| M7, still on hold | Compare a working scoped interface to this baseline. Include cold directory discovery, spoiler-safe deltas, actual invocation counts, errors, portable transfer and plain text fallback. |
| M8 | Validate source-specific damage eligibility, approved mechanical mappings and typed reusable terms before removing any DM fields. |
| M9 | Collect actual ChatGPT host first-substantive and complete response distributions, failures, paired quality reviews and recovery evidence. |
| M10 | Player assesses the evidence and decides on release. No campaign activation follows from this report. |

Retain the existing local p95 targets of 100 ms for context and checks, 200 ms for attacks, spells and trade, 500 ms for accounting and 1,000 ms for typical extended advancement. Warm lookup paths were below 40 ms p95 here. The six-call scene transition took 928 ms p95 with fresh processes, and the five-call busy week took 1,349 ms, exceeding a 1,000 ms budget if applied to the complete cold sequence. These measure different boundaries. The local fixtures cannot certify a live service objective. Require both performance and correctness. The missing route illustrates why a short duration alone cannot pass.

**Remaining review.** Test high-discovery viewers, same-timestamp dependencies and cancellation, settlement refusals with mixed credits, broader character builds and equipment changes during employment. No host runner, live model timings or literary scores were fabricated. See the [host protocol](HOST-TRIAL.md), [synthetic kit](Caldris-M6-synthetic-host-trial.zip), [archive checksum](Caldris-M6-synthetic-host-trial.sha256) and [blank trial log](samples.csv).

## Reproduction

From the repository root with Python 3.12 and assertions enabled, run the commands below. Results stay in a temporary directory. Timings and regenerated archive identities vary. The host kit generator exercises each lookup card through its restored CLI. The ordinary benchmark uses fixed test faces for repeatability. No production dice source was edited.

```sh
set -eu
review="$PWD/review/pre-m6-retrospective"
work=$(mktemp -d)
git archive 407766596830afaad87b57cad218b4b506538afb | tar -x -C "$work"
cd "$work"
python -B "$review/turns.py" 30 20 > turn-results.json
python -B "$review/depth.py" > depth-results.json
python -B "$review/scale.py" > scale-results.json
python -B "$review/paired.py" > paired-results.json
python -B "$review/host_kit.py" "$work/trial.zip"
python -B -m unittest discover -s tests
```
