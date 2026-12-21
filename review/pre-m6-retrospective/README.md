# Caldris 6.0 · Engineering review of the pre-M6 rulings

**For player and ChatGPT review** · Opening assessment of M2 through M5, evaluated against [M6.0, schema 7](https://github.com/tombombadil9413/Caldris/tree/407766596830afaad87b57cad218b4b506538afb).

**[Final disposition, player decisions and proposed M6.1 scope](DISPOSITION.md)** · [Focused evidence](focused-results.json)

[Response to ChatGPT and second-pass results](SECOND-PASS.md) · [Host trial protocol](HOST-TRIAL.md) · [Synthetic trial kit](Caldris-M6-synthetic-host-trial.zip)

[First findings and recommendations](FIRST-PASS.md) · [Reproduction script](observe.py) · [Raw measurements](observations.json)

**Recommendation.** Retain the approved foundations. Revisit how mixed damage is rounded and how a fully reserved debt can be closed. Test the balance of overload and respec pricing before repricing or changing risk. Measure how much work a turn requires of ChatGPT alongside mechanical execution time.

Two examples below were reproduced against the current engine. They demonstrate consequences of the approved rules and implementation choices. The proposed alternatives remain open for review. Nothing in this report changes the [decision register](../../DECISIONS.md), authorizes M6.1 or M7, or activates a campaign. The [separate M6 architectural review](../m6-assessment/README.md) and [ChatGPT response](../m6-assessment/CHATGPT-RECOMMENDATION.md) concern a different set of six findings.

## 1. Decisions worth reopening

### D08 · Shared damage reduction and rounding — high priority

**Observed.** A hit contains 2 points of an armor-eligible resisted type and 2 of an armor-eligible vulnerable type. Armor blocks one point and penetration is zero. The approved largest-remainder rule assigns the tied point to the first component. Current [mitigation](../../engine/adjudication.py) then applies susceptibility and floors each component.

| Component order | After armor | After susceptibility and flooring | HP lost |
|---|---|---|---:|
| Resisted, vulnerable | 1, 2 | 0, 3 | 3 |
| Vulnerable, resisted | 1, 2 | 1, 1 | 2 |

Pinning the order prevents reordering after a roll. It still lets the serialization of simultaneous damage affect the outcome. One point can cross an injury or incapacitation threshold.

**Recommendation.** Keep one shared armor pool and the established mitigation sequence. Compare exact proportional shares through susceptibility followed by one final HP rounding step against a canonical tie rule that preserves integer component damage. The first changes existing rounding outcomes even in some attacks without armor. The second still favors a type in equal ties. Examine immunity, ineligible types, split packets, injury thresholds and downstream effects that depend on a specific type before deciding. Preserve genuinely sequential attacks as separate events.

### D12 and M5-05 · Terminal settlement — high priority

**Observed.** A business holds 1 copper, owes each of two creditors 0.5 copper and has no authorized credit. Its total exact debt and required reserve are both 1 copper. Under the current nearest settlement convention each half rounds away from zero. Settling either creditor for 1 copper leaves the remaining 0.5 payable without its required reserve. The [guard](../../engine/liabilities.py) rejects either order.

The guard protects the second creditor. The conflict is between aggregate reservation and two separate rounding commitments. The original [M5 directive](../../spec/Caldris_6.0_M5_Critique_and_Fix_Directive.md) required agreement and exact recorded adjustments. The particular tie convention is an engineering choice. Having enough cash to cover the exact debt does not create enough cash to pay two separately rounded amounts.

**Recommendation.** Evaluate an optional atomic closing agreement that totals exact claims, proposes a deterministic whole-coin allocation and discloses each party’s adjustment. In the example, paying one creditor 1 and the other 0 requires both to accept their specific terms. Nobody loses an entitlement through automatic rounding. If any party refuses, preserve the claims and consider further trade, added funding or a separately authorized settlement. Keep ordinary bilateral invoicing, strict credit controls and separate receivables. Test creditor order, repeated closings, consent withdrawal, mixed directions, conservation, rollback and replay.

### D09 · Arcane overload — high priority for balance testing

Keep the capacity bands, full cost of energized duplicates, weapon distinction, suppression, warning and actor-local checks. The question is whether prolonged ordinary overload is meant to be sustainable for a specialist.

| Band | DC | Failure per check with total modifier +5 | At least one failure in six checks |
|---|---:|---:|---:|
| Above 150% through 200% | 16 | 50% | 98.44% |
| Above 200% | 20 | 70% | 99.93% |

These are independent d20 checks with unchanged modifiers and load until first failure. Six checks include entry and the checks through minute 50. At exactly minute 60 a seventh check can be due. A failed check may suppress a binding and reduce subsequent risk. The percentages measure first failure, not death.

**Recommendation.** Compare short combat use, travel and extended use across ordinary and specialized builds. Measure damage, time to first suppression, return to a safe band, injuries and deaths. Preserve a meaningful distinction between ordinary and critical overload. Decide on cadence or severity only after seeing those outcomes.

### D13 · Perk pricing — moderate priority

The [master specification](../../spec/CALDRIS_6_MASTER_SPEC.md) sets 50 silver per selected perk and 25 copper × level² for a complete perk reset. The M2 ruling explicitly preserved that pricing. The following comparison uses 100 copper per silver.

| Level | Remove one | Reset all perks |
|---:|---:|---:|
| 1 | 50s | 0.25s |
| 5 | 50s | 6.25s |
| 10 | 50s | 25s |
| 15 | 50s | 56.25s |
| 20 | 50s | 100s |
| 30 | 50s | 225s |

At level 1 a single removal is 200 times the reset price. At levels 1–14 the complete reset is cheaper than removing one perk. Quoting the cheaper option helps the player but still rewards rebuilding an otherwise unchanged character.

**Recommendation.** Compare a bounded fraction of the full reset price against a cap on partial reassignment. Preserve the full dependency preview, player confirmation, deliberate-removal charges and refund of all invalidated points. A full reset and targeted removal may have different consequences. Never choose one silently.

## 2. Rulings to retain while testing

### D05 · Concentration

At an independent 80% chance per maintained effect, retaining every effect after a single hit has probability 80%, 64% or 51.2% with one, two or three effects. Three effects also leave 2.4 active on average. The lower chance of keeping everything is insufficient evidence that the specialization is weak. Measure effects retained, protection of a priority effect, repeated small hits and the cost of lost regeneration. Retain independent rolls in the meantime.

### D04 · Failed creative modification

Charging the full quote protects against costless retries. It could discourage experimentation if both the action and the mana are routinely lost. Compare ordinary, affinity and hybrid casters at realistic mana budgets. Consider an explicitly declared reduced effect for near success, ordinary loss of the quoted cost on failure, and predetermined consequences for severe failure. Guard against cheap retries, unintended targeting, free mastery and recursive healing. Standard learned casting remains automatic when eligible and paid. Invalid requests spend nothing.

### M5 · NPC knowledge and communication

Preserve observer-specific knowledge, uncertainty, disguise, provenance and opportunities for actual transmission. The current implementation can demand considerable structured input for ordinary information. Distinguish consequential private reports, established public information with a scoped regional or institutional source, and incidental dialogue with no persistent effect. Public availability alone cannot imply that every NPC knows or believes a fact. Measure the cost of faithful paraphrase and rumor handling before changing the interface.

## 3. Foundations to preserve

| Area | Retain |
|---|---|
| Characters | Starting SXP at rank thresholds, clamping without free healing, complete dependency checks and refunds |
| Magic | Eligible learned spells without universal checks, exact hybrid credit, individual mastery, vitality cost and recovery ceiling, Mend and stabilization |
| Combat | Predetermined resolution terms, exceptional and decisive eligibility, injury tracking, recorded rolls and public visibility controls |
| Production and equipment | Exact fractional inputs, whole indivisible items, finite output, six revised reference prices as initial calibration, separate item and personal capacity |
| Economy and society | Aggregate liability protection, finite stock and liquidity, relationship saturation, explicit default outcomes and faction authority |
| World and narrative | Indexed due events, local retrieval, independent developments, player choice, observed-only journals and separation of creative authorship from engine development |

## 4. Retrospective plan

1. **Mechanical consistency.** Sweep mixed damage permutations and settlement partitions. Distinguish rule effects, implementation defects and cases that require additional consent.
2. **Balance.** Test overload, concentration, modification and respec with representative builds and transparent assumptions. Quantify alternatives before recommending numerical changes.
3. **Integration.** Follow a single actor through changes of ability, location, equipment, employment and debt. Check consequence ordering, rollback, restore, replay and unchanged unrelated records.
4. **ChatGPT usability.** Measure engine calls, actions per batch, required fields, input and response bytes, context retrieval, manual judgments and repeated confirmations for routine turns. A high-level action can coordinate existing mechanics in one transaction while preserving meaningful decisions. Avoid automation that chooses tactics, consent or hidden narrative outcomes for the player.

Preserve the target of one or two engine calls for ordinary play. Keep local p95 budgets of 100 ms for context and checks, 200 ms for attacks, spells and trade, 500 ms for accounting and 1,000 ms for typical extended advancement. Report cold startup, serialization, persistence and actual ChatGPT transport separately. Local execution alone cannot establish end-to-end conversational latency.

## Source record

[Master specification](../../spec/CALDRIS_6_MASTER_SPEC.md) · [M2 and later decisions](../../DECISIONS.md) · [M3 rulings](../../spec/M3-CORRECTIVE-DIRECTIVE.md) · [M4.1 corrections and pricing](../../spec/M4.1-CORRECTIVE-DIRECTIVE.md) · [M5 corrections](../../spec/Caldris_6.0_M5_Critique_and_Fix_Directive.md)
