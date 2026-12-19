# Caldris 6.0 · Retrospective disposition and bounded M6.1 proposal

[ChatGPT response](CHATGPT-SECOND-PASS-RESPONSE.md) · [First pass](FIRST-PASS.md) · [Second pass](SECOND-PASS.md) · [Final probes](focused.py) · [Results](focused-results.json)

**Recommendation to the player and ChatGPT.** Close this investigation and retain the staged acceptance plan. Prioritize trustworthy state after restore and correct settlement at time boundaries. Keep balance values unchanged. Resolve the three gameplay questions below before changing their respective outcomes. The engine remains at [M6.0, schema 7](https://github.com/tombombadil9413/Caldris/tree/407766596830afaad87b57cad218b4b506538afb). This review does not authorize M6.1, M7 or an active campaign.

## Decisions for the player

1. **Simultaneous damage.** I recommend replacing D08’s whole-point largest-remainder allocation and per-component floors with exact proportional protection, then applying susceptibility and flooring once per simultaneous hit. Two resisted one-point components would cause 1 HP together and 0 HP as separate attacks. Keep exact per-type contributions for source-specific triggers. Never award a full point to each fractional component. This changes an approved rule and some outcomes even without armor.
2. **Immune components.** I recommend excluding fully immune components from shared protection allocation. Four ordinary points against DR 2 should still deal 2 if four immune points are added. The present sequence raises that loss to 3. Keeping immune components in the pool preserves that behavior. This is a separate gameplay choice from rounding.
3. **Funds arriving at the same instant as a bill.** I recommend counting already funded, unconditional receipts that settle at that instant before testing dependent payments. Honor explicit priorities and reserves. Where competing payments cannot all be covered and no priority exists, pause the affected settlement for a ruling. Never create credit, reuse the same coin twice or let circular promises fund themselves. The stricter alternative requires cash before that instant and can produce more defaults.

No change to overload risk, concentration, failed modification cost, reset pricing, spell eligibility or debt forgiveness is requested. Approval of the review would leave the separate campaign release decision untouched.

## Priorities and ownership

| Priority | Classification | Disposition |
|---|---|---|
| P0 | State and disclosure defects | In M6.1 fix divergent-restore cache reuse, stale authority, private barriers, route disclosure and lost exits. Preserve immutable receipts and revalidate current permissions separately. |
| P0 | Scheduling and physical presence | In M6.1 remove identifier-dependent economic outcomes, enforce prerequisite order, stop impossible work during travel, preserve interrupted journeys and validate all participants before costs or dice. The same-time funding policy above requires a ruling. |
| P1 | Identity, integration and persistence | In M6.1 bind canonical references, offers, origins, NPC overlays, property and access consistently. Preserve existing editions, calendar anchors, historical balances and pending work through migration, restore and fork. |
| P1 | Damage implementation defect | Include one narrow parity regression and correction for genuinely equivalent physical hits, including wards and equipped armor. Apply protection once. Keep the D08 rule change separate and conditional on approval. Defer ambiguous source-specific effects to M8. |
| P1 | Scale and operating contract | In M6.1 maintain indexed pending agendas and visible exits. Prove bounded scoped reads and document the transaction contract. A measured cold-resume interface belongs to M7. |
| P2 | Usability and balance | Retain D12 reserves and consent, D13 pricing, D04, D05 and D09. In M7 show settlement shortfalls, a safe order for agreed legs, cheaper reset alternatives and complete claims. No new group ledger or numerical rebalance. |
| Later | Host and content work | M7 adapter and portable workflow, M8 reviewed mappings, M9 paired live trials and literary assessment, M10 player release decision. Preserve ChatGPT creative authorship. |

## What the focused tests established

### Same-second payments, cancellation and equipment

The business began with zero cash. A funded payer owed it 100 copper for services and it owed a separate employee 100 copper in wages. Both contracts were due at second 60. I restored before advancing and retried the completed request with identical results.

| Change from baseline | Employee received | Business retained | Result |
|---|---:|---:|---|
| Wage contract ID `rent`, category wages | 100 | 0 | Paid |
| Reverse registration order | 100 | 0 | Paid |
| Rename only the wage ID to `wages` | 0 | 100 | Default at second 60 |
| Same renamed ID, receipt at second 59 | 100 | 0 | Paid |

[The scheduler](../../engine/kernel.py) orders equal-time automatic events by ID. [The account handler](../../engine/accounts.py) derives that key from contract identity, time and decision status. It checks available funds when that individual event runs. The failure occurs before the receipt posts. The later receipt does not reverse the default. Stable sorting makes the outcome repeatable but gives the identifier financial significance.

Index the due group, follow declared prerequisites and inspect only accounts sharing the contested funds. Use stable IDs to order independent work. Preserve explicit unresolved conflicts as private pending work with no partial payment. Regress renamed contracts, permutation, competing creditors, cycles, interrupted settlement, duplicate callbacks and restoration. No global account scan.

**Controls passed.** Resolving an arc at second 59 canceled its second-60 expiry. Leaving it open produced the expiry before the same-second public decision. Each case logged exactly one resolution through restore and rejected a repeated close. Breaking the workstation or enchanting vessel at second 120 stopped work at 120 seconds. Minor wear permitted all 600 seconds. Pausing then requeuing at second 120 credited 720 seconds by second 720 without duplicate credit at the prior deadline. Each independent unconditional 80-copper wage posted. These cases establish behavior for fixed contracts. They do not authorize piecework wages or imply an employment simulation.

### Settlement and credit controls

Two sales at 1.76 and 2.26 copper settled for two coins each. The account owed 0.24 and was owed 0.26. It correctly reserved one coin. Either party’s refusal on the second settlement leg preserved all database rows. Explicit one-coin credit permitted withdrawal of the reserved coin. Revocation failed until the account was funded. Another sale changed the payable to 0.48 and a stale second leg rolled back the first. After restore, fresh mutually accepted terms cleared both fractions, preserved three coins and replayed without mutation. This supports a preview and ordering improvement. No evidence here supports relaxing the reserve.

### Discovery at a large hub

A 10,000-exit hub with only the final exit known still returned zero routes. When all 10,000 were known the first 25 were correct. I compared two experimental ID queries under the same existing visibility assumptions. Both produced the expected page. Starting with all discoveries took about 40 SQLite instructions for the sparse viewer and about 50,020 after adding 9,998 unrelated locations. The per-viewer, per-origin projection stayed under 30 in those two cases. With 20,000 total discoveries the two approaches took about 50,450 and 140 instructions respectively.

The temporary projection went stale after granting another discovery until updated in the same transaction. Rollback restored both views. Prefer a maintained index for high-discovery viewers. Include changes to destination knowledge, viewer permissions and edition, stable pagination, cancellation, deletion and rebuild equivalence. The experimental projection selects IDs only. Its timings exclude creation, maintenance, full fact permissions and rendering. Use the [raw observations](focused-results.json) for 30-read distributions.


### Damage and balance evidence

The D08 alternative ran 36,000 combinations per immunity policy. For two components of 1–5 raw points I varied susceptibility, eligibility of the second component, DR 0–4, ward 0–2 and penetration 0–2. With a common eligible protection pool, both policies passed reversal, increasing protection, increasing penetration and equivalent component splitting checks. The immune policy changed 1,900 outcomes. This is a bounded arithmetic comparison. It cannot decide which wards are penetrable or map particular spell triggers. The original [armor paradox and rounding changes](FIRST-PASS.md) remain reproducible on the unmodified engine.

Five synthetic character snapshots used engine-derived resources and actual modification and reset quotes. The probabilities below come from enumerating independent dice under the published rules. These are selected attribute and proficiency profiles, not estimates of how frequently players choose them. Snapshot construction bypasses progression time. The full release balance matrix remains later work.

| Level | HP / MP | Minor control, stable / unstable | Keep one effect through 3 DC 10 hits, stable / strained | Critical overload entry failure | Acute injury at full HP | Dying at full / 8 HP |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 24 / 12 | 65 / 42.25% | 16.64 / 9.11% | 95% | 50.59% | 0.073 / 92.43% |
| 4 | 32 / 20 | 55 / 30.25% | 42.19 / 27.46% | 80% | 16.11% | 0 / 77.84% |
| 10 | 20 / 28 | 100 / 100% | 72.90 / 51.20% | 60% | 40.63% | 3.24 / 58.38% |
| 20 | 40 / 32 | 90 / 81% | 100 / 85.74% | 50% | 1.35% | 0 / 48.65% |
| 30 | 36 / 40 | 100 / 100% | 100 / 100% | 30% | 2.62% | 0 / 29.19% |

* The quoted variant costs 2 MP with affinity and 3 without. Disadvantage affects the DC 12 control check. Injuries and interruption of concentration matter independently. The concentration column assumes nonlethal hits, no other bonuses and an unchanged band.
* Critical overload uses DC 20 and 4d6 without protection. Injury includes the probability of failing the VIT check when triggered. Dying and injury can overlap. An actual fixed-roll control brought a 24 HP actor to zero. After restore, no aid led to death at second 18. Timely stabilization left the same fixture stable. Neither control estimates mortality during normal play. The JSON also reports DC 16 and first failure through minute 60.
* Removing one parent also refunded a dependent and left one independent perk intact. Resetting all three required rebuilding that independent choice. With 4,370 spendable copper only the complete reset was affordable at levels 1, 4 and 10. Neither was affordable at 20 or 30. At 5,000 copper targeted removal was affordable at every tested level. At 25,000 both options were affordable throughout. The targeted price equals 25–50 days of gross skilled wages at 100–200 copper per day. These are sensitivity tests, with no inference about campaign income or living costs.

## Bounded M6.1 review gate, subject to authorization

Preserve the [six agreed work areas and integrated regression](../m6-assessment/CHATGPT-RECOMMENDATION.md). Require a fresh-copy migration, immutable source and receipt history, exact ledger reconciliation, original catalogue pins, indexed hot paths, one interrupted end-to-end journey with consequential settlement, restore, retry and divergent fork. Add the following acceptance conditions.

1. Restore invalidates session caches. Persist scope identities that distinguish divergent histories at the same integer revision. Test unrelated changes, viewer changes, stale approvals, identical retry and historical receipts separately.
2. A scoped read starts with the known viewer and save. It identifies the active actor, time, effective location, relevant people and claims, pending obligations, action terms, audience and dependency stamp. Omitted content is marked. A typed commit carries an idempotency key, expected revision, relevant pins and explicit choices. It returns the outcome, changed scope and next required decision. No implicit consent or dice before validation. This is a contract proposal only.
3. Renaming a contract cannot change economic results. Test cancellation, same-time arrivals and incapacity, equipment loss, stale work callbacks and the difference between private settlement and public prompts.
4. Verify positive replacements for the diagnostic failures, retain existing regressions and report local p95, query work and payloads separately. Preserve the 100/200/500/1,000 ms budgets for context and checks, combat/spells/trade, accounting and ordinary extended advancement. Keep full audits at checkpoints. Report adapter and real-host performance only when measured.

**Evidence boundary.** The final probes ran twice with matching non-performance outcomes. The [181-test run](second-pass-suite.txt) belongs to the second pass on the identical engine. No new campaign or host session was run. To reproduce from the repository root with Python 3.12 and assertions enabled, use

```sh
set -eu
review="$PWD/review/pre-m6-retrospective"
work=$(mktemp -d)
git archive 407766596830afaad87b57cad218b4b506538afb | tar -x -C "$work"
(cd "$work" && python -B "$review/focused.py") > "$work/focused-results.json"
```
