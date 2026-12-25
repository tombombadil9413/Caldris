# Caldris 6.0 · M6 engineering review

**Build 6.0-master-M6.0 · schema 7 · campaign inactive**

The review baseline is M5 commit `d837fcad5cb1390a133fb254648d7d01ae1dcaa4`. The M6 review tag is `m6-review`. The distribution root includes the exact commit in REVIEW-REVISION.txt. The [approved directive](../../spec/Caldris_6.0_M5_Critique_and_Fix_Directive.md) and [decision register](../../DECISIONS.md) govern this implementation. M5 remains conditionally accepted and M6 awaits independent review.

## Handoff

* [Authoring guide](../../authoring/m6/README.md) · [dictionary](../../authoring/m6/DICTIONARY.md) · [edition schema](../../authoring/m6/world.schema.json) · [quest schema](../../authoring/m6/quest.schema.json) · [starter](../../authoring/m6/template.json) · [example](../../authoring/m6/synthetic.json) · [map](../../authoring/m6/synthetic.svg)
* [Regression output](../../evidence/m6-tests.txt) records all **181 tests passing in 64.319 seconds** on the development workspace. The suite carries forward 157 tests, adapting outdated assumptions on saturation, provenance, default authorization and schema numbers. The 24 new tests cover the correction ledger and M6 contracts. Examples are synthetic. No campaign creative work was produced.
* [Transfer evidence](../../evidence/m6-transfer.json) verifies a fresh restore, source immutability and rejection of gameplay. All 1,316 original stored M5 revisions compare equal, including the six additive retail revisions. The 110 new staged originals bring the totals to 1,240 authored IDs plus 180 derived IDs, 1,420 IDs and 1,426 revisions. The reader found zero actors, drafts, scheduled events, world editions, canon rows, quest instances, journal entries and transactions. Clock and revision remain zero.
* [Staging receipt](../../checkpoint/Caldris-6.0-master-M6-staging.receipt.json) covers the compact save. It is distinct from the development ZIP and its independent receipt. The master ZIP contains the full historical checkpoints, original creative archives and reproducible tests.

## Reproduce in a clean directory

Use Python 3.12 with the standard library. Run from the extracted master directory. Never run the commands against an active save. Output paths must be fresh.

```sh
python -m unittest discover -s tests -v
python caldris.py world-check @authoring/m6/synthetic.json
python caldris.py restore checkpoint/Caldris-6.0-master-M6-staging.zip fresh
python fresh/caldris.py --db fresh/state.sqlite verify
python review_m6.py rebuilt.zip
python benchmark_m6.py
python benchmark_m5.py
python benchmark_items.py
python benchmark_combat.py
python benchmark_characters.py
python benchmark.py
```

`review_m6.py` verifies the M5 source digest and rebuilds into a new file. ZIP timestamps may differ. For a populated schema-6 save use `python caldris.py --db old/state.sqlite migrate-m5 copy.sqlite`. The migration reads a snapshot, audits both versions, rebuilds derived cashflow from postings, orders existing influences, records the current membership baseline and preserves existing communications without inventing missing provenance. Historical transaction requests and results remain intact.

## Correction ledger

| Requirement | Changed surfaces | Executed evidence |
|---|---|---|
| M5-01 | Exact party-level deficit comparison before and after invoices. Both wallets, business and fee collectors are included. No spending against receivables. | Archived M5 engine constructs a populated fixture with twenty creditors. Six incremental sales, net fees, restoration, duplicate retry, exact spendable balance, business receipts and failed overdraft rollback. M4.1 coverage retains the 100-vendor and authorized credit cases. |
| M5-02 | Active checks require ability. Exceptional defenses, resistance and awareness require a DM context and basis. Linked targets require feasible communication. | Dying and stable Athletics, passive resistance, healthy, dead, unlinked and remote targets. Ineligible actions consume no dice. |
| M5-03 | Intended magnitude checked before independent clamping. Event ledger stores prior, intended, applied and result. Order is explicit. | Both bounds, zero changes, reversal, duplicate stimulus, corrupted ledger, restore, disguise knowledge, reported paraphrase and declared rumor distortion. |
| M5-04 | Derived cashflow by category and direction, cursor pages, optional period queries, indexed NPC memory excerpts and explicit stock owner. | Rebuild and tamper tests, period boundaries, delegated manager and single inventory, 10k and 100k own-history benchmarks. |
| M5-05 | DM settlement preview, stale-quote check, two consents, exact adjustment, ledger legs and bilateral exposure change in one transaction. | Both half ties, refusal, failed multi-action rollback, replay, more than one creditor, forgiveness and closure after settlement. |
| M5-06 | Default payments, replacement contracts, forgiveness or authorized discharge preserve unpaid counts. Joining, leaving, promotion, demotion, dismissal and expulsion are separate transitions. | No payment from an answer, partial arrears, full payment replay, replacement and restored history. Joining, leaving, rejoining, rejected unauthorized change and justified expulsion. |
| D15 | Immutable editions, stable references, local geometry, directed travel, calendar, staged original ancestry and creature records, baseline and fork. | Machine-readable schema parity, invalid references, weather and speed bounds, one-way links, escaped maps, independent identity, immutable continuation and archive tampering. |
| D16 | Two editorial passes, 33/16/17 readiness, pinned dependencies, independent stages, indexed deadlines and actor appointments, viewer observations. | All five deadline types, activation consent, offscreen resolution, same-second automatic events ahead of decisions, interrupted travel after restore, journal disclosure and scoped NPC introduction. |

See [corrective tests](../../tests/test_m5_directive.py), [world tests](../../tests/test_m6.py), [M4.1 regressions](../../tests/test_m41_directive.py) and [M5 regressions](../../tests/test_m5.py).

## Operator notes

`books` accepts viewer and key. Optional limit is 1–100. Pass before 0 for the first history page, next_before for the next page, and the returned next_due pair as after for obligations. Optional period [start,end) returns category flows over the requested interval. The current balance remains current. Historical aggregation reconstructs paid instants from the original contract interval. Actual arrears payments post when paid. Cashflow excludes capital from net. Inventory costs and accrual profit require separate valuation. Managers can open offers on behalf of the business using operator. Stock stays with the named merchant. Existing terms stay in force until explicitly closed and replaced. No roll changes a price automatically.

For DM-only `dm-settlement`, pass customer, kind (actor or account), counterparty and method (nearest or forgive). Review outstanding_copper, signed coins and adjustment. Positive coins mean the customer pays. The adjustment equals signed payment less exact outstanding balance in internal units of 10⁻¹⁴ copper. It creates no new coin denomination. To commit, supply the complete result as preview in a `final_settlement` action with customer_consent and counterparty_consent true and a documented agreement. Ordinary closure still requires zero cash, residuals and credit, plus no active offers or obligations.

`resolve_default` requires id, resolution, authority and disposition. Payment requires a debtor representative and periods. Forgive and renegotiate require creditor authority. Renegotiate additionally needs a complete new contract in replacement. Enforced_discharge requires a specific authority and adjudicated legal basis, supplied by the trusted DM. The engine cannot independently determine legal validity. A generic answer only clears a pending prompt.

## Local execution evidence

[World and history](../../evidence/m6-world.json) includes exact SQLite query plans, sample counts, payload sizes and distributions. Each case has one long-lived NPC and one operating account, plus 1,000 or 10,000 unrelated personas, accounts and open obligations. The large setting has 5,002 places, 5,001 routes, 1,001 NPCs and 1,001 narratives. Technical import took 722.574 ms. The run advanced thirty simulated years while 100,000 unrelated future events remained untouched. Every measured query plan used an indexed search. The benchmark checks for scans and temporary sorts on those queries.

| Operation | 10,000 own entries p95 ms | 100,000 own entries p95 ms | Large max bytes |
|---|---:|---:|---:|
| Books with obligations | 0.253 | 0.218 | 1,969 |
| Books with statement page | 0.363 | 0.480 | 3,620 |
| NPC with five excerpts | 0.053 | 0.076 | 542 |
| Local exits | 0.072 | 0.072 | 136 |
| Travel quote | 0.066 | 0.086 | 54 |
| Scoped quest | 0.062 | 0.073 | 1,186 |
| One year and twelve wages | 4.381 | 4.577 | 60 |

The first six rows use 200 samples per fixture. The last uses 30. Full checkpoint validation, world import, explicit period reports and archive transfers are separate operations. Default gameplay reads never rebuild the full history.

| Large fixture operation | Local p95 ms | Budget ms |
|---|---:|---:|
| [Dialogue context](../../evidence/m6-foundation.json) | 0.039 | 100 |
| [Character check with commit](../../evidence/m6-characters.json) | 5.150 | 100 |
| [Attack / Mend / attack spell](../../evidence/m6-combat.json) | 7.119 / 7.621 / 10.014 | 200 |
| [Trade with commit](../../evidence/m6-economy.json) | 9.770 | 200 |
| [Fractional purchase](../../evidence/m6-items.json) | 9.537 | 200 |
| [Thirty wage periods](../../evidence/m6-economy.json) | 5.033 | 500 |
| [Six days and three notices](../../evidence/m6-foundation.json) | 4.753 | 1,000 |

The large cold CLI p95 was 93.156 ms for context, 94.699 ms for a check, 101.457 ms for finances and 123.369 ms for Mend. Host scheduling and disk writes vary. The JSON reports include maxima. No claim is made about ChatGPT transport, narration or total user latency.

## Review boundaries

ChatGPT provides the actual geography, calendar, cultures, history, people, narrative logic and prose. The validator checks data, references and structural constraints. The DM must evaluate political and geographic plausibility, prose conditions, opportunity, visibility, consequence selection and literary quality. The renderer draws a selected scope. Travel uses authored legs, with declared weather fixed for that leg. More complex journeys need explicit legs. Persistent changes and appointments require adjudicated events. The authoring interface accepts full editions. Continuing an existing timeline prohibits replacing established records. A corrected independent baseline can be installed in a fresh database.

M7 retains cross-environment resume, fallback and player interface work. M8 retains all source-specific effect mappings, including the staged population and all deferred M3–M5 families in [the backlog](../../review/ISSUE-BACKLOG.md), [M5 review](../../M5-REVIEW.md) and [decision register](../../DECISIONS.md). Combat binding activation, trigger eligibility, duration, expiration and balance require native mappings. Banking, secured debt, property construction, insolvency, autonomous markets and jurisdiction-specific enforcement remain dependencies. M9 retains integrated campaign simulation and real host acceptance. M10 requires explicit player approval. There is no campaign activation path.
