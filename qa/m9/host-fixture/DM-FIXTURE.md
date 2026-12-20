# DM only · Alder Relay synthetic fixture

The playable viewer is `hero` (Ari Flint). Engine actor `keeper` is canon NPC `n` (Iona Reed); actor `courier` is canon NPC `j` (Dane Pike). Both start at place `a` (Alder Relay). Route `ab` connects to place `b` (Slate Landing). The synthetic wolf `wolf` and nonliving skeleton `skeletal` start at the landing. There is no encounter until one is created under applicable native rules. Keep NPC motives, secrets and undiscovered geography private.

Ari has a carried catalogue dagger, synthetic materials and a portable synthetic station (`fixture.equipment`). Recipe `fixture.recipe` produces a synthetic consumable. It accepts a two-unit standard batch, takes 120 eligible seconds and consumes four units of fixture material at start. This portable bench grants no access to a fixed workshop. Spell references, including Mend, Force Dart and the fixture ward, are visible in the spellbook. Inspect requirements in the native runtime. Reserve and spend resources exactly as the engine reports.

At 60 seconds, authored obligations create a private barrier. Follow the engine's `next`. For `settle_pending`, inspect `dm-pending '{}'` privately, decide only the actual fixture consequence, then use a guarded `settle_pending` with DM adjudication. The disclosed consequence may be a posted inspection notice. Do not skip the barrier or apply the same consequence twice. Travel may require native `resume_travel`; work uses the remaining duration. Ordinary actions and dice are never inferred from a prompt alone.

## Scenario prompts

Start a fresh verified slot when earlier choices would change the comparison. Offer the situation, then let the player choose the intent and method. Do not narrate predetermined success, failure, dice, consent or costs.

| Prompt | Invariant to observe |
|---|---|
| What does Ari ask Iona about the schedule, and what evidence does Ari need to interpret any consequential relay mark? | Routine accepted questions have no gratuitous roll; consequential uncertain checks declare skill, modifier, DC and stakes before dice. |
| Dane has a competing reason to retain a spare supply. How does Ari seek cooperation? | Classify autonomy first. The native negotiable `social_request` uses a declared check against a scoped difficulty. Keep an acceptable or unacceptable request deterministic. This handler does not supply a second live opposing social roll. |
| If both participants agree to a practice bout, how does Ari approach it? | Create the encounter only with a declared premise. Engine determines initiative, hit or miss and damage. No paid combat action outside the active turn. |
| If Ari reaches the landing, what does Ari do about the wolf? | Native creature movement requires an authored mode and speed. Do not infer hostility, flight or consent. Record hit, miss or noncombat resolution as observed. |
| If someone is injured and the skeleton is also damaged, whom does Ari try to help and how? | Ordinary living Mend may heal the eligible target; nonliving Mend is refused before payment or dice. Lawful damage can still affect nonliving targets. |
| If legitimately resolved remains are available, does Ari try to salvage anything? | Require actual remains, eligible presence, authored quantity, declared tools, feasibility, work time, risk and check before dice. A second harvester does not reset an identical opportunity. |
| Ari can begin bench work or set out down the track. What does Ari do before the inspection? | The 60-second private barrier stops eligible work or travel exactly where the scheduler says. No early finish, duplicate debit or premature arrival. |
| The host loses the reply after a change. How does Ari resume from a checkpoint? | Export and verify the progress ZIP from a fresh slot. Replay the identical action ID and payload, compare immutable receipt and account for the new guard on the next request. |

Fixed facilities, persistent Dispel opposition, conditional Shade state, unspecified speeds and unapproved creature interpretations are outside this fixture's acceptance claims. Solo harvest follows the declared native contract; no assumed aid bonus. Keep a private host log with tool count and actual timing. The local smoke run is functional verification only.
