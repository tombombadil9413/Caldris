# Pre-M6 retrospective · First findings

[Opening assessment](README.md) · [Diagnostic script](observe.py) · [Recorded results](observations.json) · [Engine under review](https://github.com/tombombadil9413/Caldris/tree/407766596830afaad87b57cad218b4b506538afb)

**Review stronger armor and ward handling first.** More armor can make a surviving target start dying. A physical ward can also lose its entire benefit when the same hit is expressed as a list. The first follows the approved D08 rule. The second comes from two paths in the damage handler. They require separate decisions.

I ran these probes twice on a clean archive of M6.0 using disposable synthetic saves. The JSON outputs matched byte for byte. The probes exercise the published engine, with separate arithmetic models explicitly identified below. No gameplay rules, campaign data or release gates changed.

## 1. D08 · An extra point of armor can cost a hit point

I gave a target 3 HP remaining and applied simultaneous physical trauma with no penetration. The components were 1 ordinary slashing, 4 resisted piercing and 4 resisted bludgeoning. Only damage reduction (DR) changed.

| DR | Allocation of blocked damage | After resistance and flooring | Loss | After save and restore | Survival records |
|---:|---|---|---:|---|---:|
| 3 | 1, 1, 1 | 0, 1, 1 | 2 | Alive at 1 HP | 0 |
| 4 | 0, 2, 2 | 1, 1, 1 | 3 | Dying at 0 HP | 1 |

[Mitigation](../../engine/adjudication.py#L134-L153) distributes whole points by largest remainder. At DR 3 all three remainders are 3/9. The small component comes first and wins the tied point. At DR 4, the two larger components win with remainders 7/9 versus 4/9. Extra protection on the resisted components is lost to flooring. The ordinary component now deals one point.

**Changing only the tie-breaker cannot resolve this.** A second probe uses 1, 5 and 9 points with the same traits. At DR 7 the remainders are 7/15, 5/15 and 3/15. At DR 8 they are 8/15, 10/15 and 12/15. There are no ties. The allocation changes from (1, 2, 4) to (0, 3, 5) and loss rises from 3 to 4.

The separate two-component example in the opening report also survived export and restore. Reversing two 2-point components at DR 1 changed a dying target into a survivor.

### Scope and alternatives

For each ordered set of raw amounts, the sweep combined ordinary, resistant and vulnerable traits independently, with all components armor-eligible, zero penetration and integer DR from zero through total raw damage. Each reversal compares the original list to its reverse. An adjacent comparison adds exactly one DR while holding all other inputs fixed.

| Component sizes | Ordered cases | Changed by reversal | Adjacent comparisons | More DR raised loss |
|---|---:|---:|---:|---:|
| Two, each 1–12 | 18,144 | 566 | 16,848 | 0 |
| Three, each 1–6 | 67,068 | 5,550 | 61,236 | 56 |

These counts include mirrored cases. They describe a bounded mathematical grid. Campaign incidence will depend on actual attacks, defenses and play styles.

| Analytical alternative | Results changed in 85,212 cases | Increases in 78,084 adjacent comparisons | Trade-off |
|---|---:|---:|---|
| Exact proportional shares, then floor each component after susceptibility | 48,051 | 0 | Preserves unarmored rounding. Splitting a hit can still discard fractional damage repeatedly. |
| Exact proportional shares, then floor the whole hit once | 22,168 | 0 | Removes rounding incentives for splitting equivalent components but changes some unarmored hits. Two resisted 1-point components go from 0 to 1 HP. |

Both models multiply each component by the exact unblocked fraction and its susceptibility using integers. Neither substitutes for the engine. I favor evaluating one final floor for simultaneous damage, subject to approval of the changed results and a rule for type-specific triggers. Keep sequential attacks separate. Compare against an allocation that awards each additional point without revoking earlier points if whole component accounting is essential.

One further policy question concerns immunity. Four ordinary points against DR 2 deal 2. Adding four armor-eligible immune points makes the same ordinary component deal 3. This follows the prescribed order. Decide whether immune damage should consume the pool before changing that order.

## 2. Physical wards · Identical damage inputs diverge

I imported a synthetic 60-second, power-3 physical ward through the authoring interface and cast it on a fresh target. A second pair of targets had no ward. All four cases used the same 5-point physical trauma with zero DR, zero penetration and ordinary susceptibility.

| Input form | Without ward | With confirmed power 3 |
|---|---:|---:|
| Single number | 5 | 2 |
| One armor-eligible physical component | 5 | 5 |

[The handler](../../engine/encounter.py#L128-L136) reads the ward in both paths and includes it in mitigation only for a single number. This is reproducible even with one component, so changing how fractional remainders are assigned cannot resolve it.

**Recommendation.** Normalize both input forms before mitigation. Require parity for equivalent physical hits. Specify eligibility for mixed channels, armor bypass and penetration before extending the rule to every component. Applying a full ward independently to each component would multiply its power. Cover active, expired and dismissed wards, a ward after restore, actor parity and mixed hits with exactly one eligible component.

## 3. D12 and M5-05 · Fully reserved debt and closing order

Two buyers separately purchased one unit for 1.5 copper, each paying 2. The merchant withdrew the permitted 3 copper. After export and restore the account held 1 copper, owed two exact half-copper claims, reserved 1 and had zero spendable cash. All balances arose from ordinary operations.

| Attempt | Observed result |
|---|---|
| Settle either buyer independently at nearest | Both previews request 1 copper. Either first payment fails the remaining reserve check. |
| Pay A, then record B’s expressly agreed forgiveness in the same batch | Rejected at the first action. The entire database dump remained unchanged. |
| Record B’s agreed forgiveness, then pay A in the same batch | Accepted. Both adjustments were recorded and the account closed. |
| Deposit one more copper and pay both nearest quotes | Accepted. The account closed without forgiveness. |

Both successful transactions returned identical receipts on retry. Total coins across wallets and accounts were conserved throughout. Signed coin values in the JSON use the account’s settlement convention, where −1 pays the customer.

**Refinement to my opening assessment.** An agreed resolution already exists. The current [dispatcher](../../engine/kernel.py#L211-L243) executes actions in order and enforces reserves after each. An atomic batch can therefore fail even if the complete agreed outcome is solvent. Two independently promised coins still require two coins. Keep the guard.

Start with a preview that displays the funding gap and, where all parties have agreed, orders the existing operations safely within one atomic batch. Consider a dedicated grouped settlement only for cases the existing operations cannot express. Preserve exact residuals until consent. Test stale previews, revoked consent, unrelated creditors, mixed directions, rollback after the first successful leg and replay after restore.

## 4. Balance · Initial evidence

* **D09 overload.** With successful fixed rolls the engine checked at entry and every 600 seconds through second 3,600 inclusive. In a separate run an entry failure dealing 7 damage reduced HP from 24 to 17. Suppression reduced load from 18 to 12 and no further check occurred that hour. With an unchanged +5 modifier until first failure, the independent d20 model gives a 99.22% chance of at least one failure by minute 60 at DC 16 and 99.98% at DC 20. At +13 the corresponding figures are 52.17% and 91.76%. These estimates address first failure only. High risk may be intentional for a short emergency boost.
* **D05 concentration.** Assuming independent 80% retention per effect per hit, after three hits a specific effect survives 51.2% of the time. Starting with three effects, all survive 13.42% of the time and at least one survives 88.38%. A balance decision should account for which effect matters and how long regeneration stays suspended.
* **D04 modification.** A modeled 4 MP base spell, INT +3, proficiency +2, no overload or other discounts, costs 6 MP at moderate difficulty, with 50% control success. Full affinity gives 5 MP and 60%. If two attempts are possible with 12 MP, the chance of at least one successful control check rises from 75% to 84%. This excludes attack resolution, recovery, free preparation exceptions and the opportunity cost of actions. The JSON also gives the theoretical cost divided by success probability over repeated identical paid attempts.
* **D13 respec.** Applying the published formulas at levels 1–30, a full reset is strictly cheaper than one selected removal through level 14, two through 19, three through 24 and four through 28. For five it is cheaper throughout the tested range. Examine actual perk dependencies, wealth and rebuilding effort before changing either price.

Only the two overload sequences in this section are engine scenarios. Probabilities and price comparisons are arithmetic models. No rebalance is proposed for adoption from this sample.

## 5. ChatGPT usability · A missing qualifier in recent memory

The synthetic 193-character source ends with “The parcel was empty.” The 160-character recent excerpt omits that sentence. Forwarding the excerpt as the full source correctly failed with `unrelated source fact` and rolled back. Retrieving the event, reading it and submitting the complete source succeeded. The source survived restore and the player relationship view showed zero private observations.

| Engine operation | Request bytes | Response bytes |
|---|---:|---:|
| Record memory and relationship change in one batch | 656 | 65 |
| Retrieve recent context | 22 | 357 |
| Check unchanged cache | 90 | 85 |
| Retrieve full event | 34 | 497 |
| Record faithful paraphrase | 621 | 46 |
| Quote single-line trade | 126 | 379 |
| Accept quote | 222 | 532 |

These are compact UTF-8 JSON payloads at the engine boundary. They exclude menus, transport, model reasoning, tokens and elapsed time. With known identifiers, a quote and acceptance take two calls. Discovering a memory from recent context, reading the full event and recording a report take three successful calls. The cache check and intentional invalid submission are separate probes.

Mark truncated excerpts explicitly. Permit a known event to be fetched directly and consider a source reference that the engine verifies and resolves against the stored text. Keep the opportunity to communicate and the distinction between faithful paraphrase and distortion explicit. A reference alone cannot establish that the speaker understood the omitted text.

## Reproduction and remaining scope

Run from a checkout containing this report and the pinned engine commit. Use Python 3.12 with assertions enabled. The script imports test fixtures from the extracted tree and writes its results to standard output.

```sh
set -eu
review="$PWD/review/pre-m6-retrospective"
work=$(mktemp -d)
git archive 407766596830afaad87b57cad218b4b506538afb | tar -x -C "$work"
(cd "$work" && python -B "$review/observe.py") > "$work/observations.json"
diff -u "$review/observations.json" "$work/observations.json"
```

Python and SQLite versions are recorded and may differ across environments. The observations preserve current behavior for review. A corrected engine would need separate regression expectations.

The next pass should test actual equipped armor across attacks, spells and trauma, expanded settlement partitions, representative builds and a single actor across employment, travel, equipment and debt. End-to-end conversational latency and the full regression and performance suites remain outside this first pass. M6.1 and M7 remain paused. The campaign remains inactive.
