# Caldris 6.0 decision register · M4 engineering review

The player approved section 3 of the M3 corrective directive during M4. Its D01, D02 and D04–D08 rulings are binding. The full wording and eligibility exceptions are in `spec/M3-CORRECTIVE-DIRECTIVE.md`. D03, D13 and D14 retain the earlier binding M2 rulings. Catalogue drafts and synthetic acceptance fixtures carry no independent design authority.

### D01 · Binary outcomes · binding M3 ruling

Use actual opposed totals, with ties to the defender. Concentration and resistance succeed on meeting DC. Natural 1 and 20 shift degree only. Standard attack criticals double base dice only on a hit. Learning retains its degree table.

### D02 · Survival and injuries · binding M3 ruling

Lethal zero HP starts an 18-second deadline. Further damaging hits shorten it by six seconds, with immediate resolution when due. Feasible nonlethal zero HP is stable. An exceptional hit declared eligible for catastrophic death must have excess damage of at least half maximum HP. Last-HP vitality casting completes and leaves the caster stable absent an independent lethal condition. Individual injuries retain anatomical information, immediate threats and structural consequences. Mend treats acute injuries and hemorrhage, stabilizes and heals within the recoverable ceiling. Death is terminal. Authored bleed intervals and simultaneous exceptional threats still need source rules.

### D03 · Resources and vitality — binding M2 ruling

A reduction in HP, MP or SP maximum clamps the current value. Increasing a maximum preserves the current amount. Adjustment emits no damage, expenditure or injury event. Unkindled has no usable personal mana. Any Kindled caster may explicitly authorize 2 HP per missing MP after the chosen reservoir and personal MP draws. The sacrifice reduces the recoverable HP ceiling. Magical healing respects that ceiling. Eight continuous hours of safe rest clears the restriction before ordinary healing. A last-HP cast completes under the binding D02 ruling. The actual payment and new ceiling are available in cast-quote.

### D04 · Cost, modification and Overcast · binding M3 ruling

Apply functional surcharges, then eligible affinity and explicit mastery/perk/focus discounts. For a paid spell apply the minimum of one, multiply by intensity and round upward once. All hybrid currents must qualify for one affinity discount. Base minor techniques remain free. Failed modifications spend the quote unless an explicit preparation rule provides an exception. Extreme control and effect scaling are source-specific. Percentage discounts and incompatible combined effect programs await authored ordering or mapping.

### D05 · Concentration and anti-magic · binding M3 ruling

After each damaging event roll separately for every maintained effect against max(10, floor(final damage / 2)), using SPI and Concentration. Each failure ends its own effect. The player chooses a dismissal at capacity. Mana regeneration resumes after the last effect ends. Counterspell interrupts a cast, dispel ends an eligible effect, and suppression temporarily disables an effect while its underlying duration elapses. Each requires specific eligibility, timing, costs and contests.

### D06 · Learning and hybrid SXP · binding M3 ruling

Exceptional learning awards three additional current SXP and extraordinary learning awards five. Ordinary successful learning has zero bonus. Split each hybrid award equally with lossless fractional credit. Individual mastery retains separate qualifying events and 0/20/60 thresholds. Preserve study, extra work, research stages, declared experimental terms and eligibility. The copy upgrade settles previously deferred learning awards once.

### D07 · Attack timing · binding M3 ruling

Heavy adds one die of base size before critical doubling. Flats are applied once. Declare reactions before incoming RNG and refresh reaction budgets at each round start. Offhand damage retains negative attributes and suppresses positive attributes. Sprint uses an action and the published stamina cost. Crossing reach creates no automatic attack. Detailed shield techniques, weapon-specific reload timing and overlapping movement penalties still require authored terms.

### D08 · Mitigation and armor · binding M3 ruling

Apply raw typed damage, penetration, shared DR, susceptibility, final component floors and total HP loss in order. Immunity prevails. Matching resistance and vulnerability cancel and duplicates do not stack. Apply the single shared DR pool proportionally across eligible components. Rank 1 or 2 Armor Handling adds one or two once on an armor-impaired check. Other rank benefits accumulate separately. For review the engine apportions residual DR points by largest fractional remainder, breaking equal remainders by the predeclared component order. With two equal physical components and one DR, the first loses one. Shield-training edge cases still await source rules.

### D09 · Personal and item capacity

Intrinsic weapon enchantments consume item capacity. Continuous alterations to the wearer count personally under the accepted explanation. For a blade with a fire edge and +STR to its holder, recommend recording the two effects independently. Classify exact percentages with integer cross-products and the inclusive upper boundaries in VIII.5. Test 100/125/150/200 percent and the first value above each. Decide whether duplicates impose load when suppressed, how overload events are scheduled, and damage/suppression/recovery order. Overload remains available as a risk.

### D10 · Enchanting and consumables

Keep item capacity, personal load, stored charge, and available personal mana distinct. Recommend explicit typed requirement, input, transfer and duration records per item or recipe. Record the source and sink of every recharge. Ask authors for rates, MP/material costs, quality scaling and failure outcomes; adjudicate overloaded items and temporary attribute eligibility before activating these entries.

### D11 · Crafting and logistics

Retain scheduled work, material limits, projects that pause/resume, and choices offered by partial failure. Recommend tracking actual consumed/reserved quantities, seconds of work, and affected batch units. Let recipes state material caps, yields, permissible quality gains, repair requirements and workshop limits. Compare durability ratios before rounding for display. Approve volume/container capacity and what a failed batch can salvage before using either mechanically.

### D12 · Market and accounts

Preserve integer copper, 100:1 denominations, finite cash/demand and the published pricing bands. Recommend pricing each quote from fixed local conditions with exact intermediate arithmetic, then rounding once to copper at settlement. Show the final price before acceptance. Record counterparties and apply their stock, cash and obligation changes atomically. Define market refresh triggers, period anchors, taxes and rounding for buy/sell lots. Verify that splitting and recombining a sale cannot generate free money while genuine production can earn a profit.

### D13 · Dependent perks — binding M2 ruling

Compute prerequisite closure until no invalid perk remains. Quote the complete removed set, points refunded and copper charge. On individual reassignment charge only the deliberately selected removals at 5,000c each. Confirm the entire quote before committing any cascading removal. Return all invalidated points, recalculate derived values and apply D03. A cheaper full perk reset price appears in the individual quote. Approved full perk, attribute and complete respec prices remain 25c, 50c and 75c respectively multiplied by level squared.

### D14 · Starting SXP — binding M2 ruling

Allocated ranks start at cumulative SXP 0, 25, 75, 175, 375, 775 and 1,575. Creation caps allocated ranks at Journeyman. Total SXP is the threshold for the stored starting rank plus subsequent earnings. The existing 3,600-unit-per-SXP representation keeps partial hours exact. M2 migration preserves earned progress and does not need a guessed opening balance. Ancestry traits, exceptional starting assets and accessible starting spell offers still come from authored content.

### D15 · World and cosmology

The eight currents are fixed; ancestry roster, calendar names and other cosmology belong to the world/catalogue author. Recommend pinned IDs for calendars, places and routes, coordinates with stated units, authored distances, and a separate field for one-way travel when needed. The prototype assumes two-way edges. World selection should explicitly distinguish a new baseline from a branch of a saved timeline, each with its own save identity. Confirm the roster and defaults with the author ahead of world creation.

### D16 · Narrative, spoilers and review

Keep the 33/16/17 narrative tranches, a fixed underlying truth, two editorial passes, and observed-only player journals. Recommend interpreting approval before activation per tranche. Save authorship stage, pinned dependencies, review notes and unresolved contradictions before pausing. Let a major change of occupation, allegiance or commitment prompt a new authoring checkpoint. Confirm who accepts each tranche. A successful structural import verifies references; ChatGPT must still judge whether clues, agency, voices and consequences work together.

### D17 · Catalogue integration — partial

All 320 DM-authored v0.2 entries have been imported with original metadata, stable IDs and pinned revisions. Eight reviewed living-target programs execute. Remaining entries are staged for effect translation or adjudication. Unsupported conditions, exact geometry, non-creature targets, ritual inputs, trigger windows, detection, area exposure, secondary effects and mixed damage each need their own handling. Preserve the original entry while adding a tested mapping. Final balance approval remains outstanding.

### D18 · Persistence and performance

The implemented engineering convention uses schema 1, canonical JSON, per-member SHA-256, a whole-archive receipt, stable save identity/revision and explicit restore into a fresh directory. Local snapshot round trips and host timings are in evidence/. The player can provide a downloaded bundle when a later session lacks the original storage. Re-run fresh transfer and UI checks in the intended ChatGPT session before release, and test migrations when a successor schema exists. Engine timings exclude the assistant's reasoning, narration and transport latency.

## M4 open decisions

- **D09.** A weapon with an intrinsic two-point binding and a separate two-point wearer binding uses four item capacity and two personal capacity. If two equipped items have the same wearer effect, should both reserve load, or only the stronger one? That ambiguous activation is blocked. Exact overload bands work. The system needs timing, severity and recovery rules for backlash, damage or suppression.
- **D10.** Exceeding a standard vessel’s capacity of six by adding a fourth two-point binding needs a declared instability or destruction outcome. Choose an authored risk program or a designer-supplied case ruling. The current handler refuses that binding before spending inputs. Entry-specific recharge rates and specialty consumable effects require sources.
- **D11.** Recipes can specify their facility, work time, inputs, yields, quality ceiling, and failure outcomes. A real composite substitution still needs component quantities. Partial salvage and spatial nesting exceptions need explicit definitions. Workshop access beyond portable fixtures needs world facilities. A normal repair preserves the durability maximum.
- **D12.** Market refresh, taxes and commercial rounding remain open for M5. Receipt of an item or completion of a project incurs no market transaction.

See `M4-REVIEW.md` for the implementation ledger and remaining dependencies. The earlier M3 review and independent corrective directive remain available as historical records.

## Binding catalogue integration rulings · M4.1

1. Divisible materials use fixed-point integers throughout possession, transfer, container checks, crafting, alchemy, enchanting and settlement. An indivisible catalogue piece, sheet, vial or bundle remains whole. Purchase price is quoted per commercial sale unit. Recipe work consumes the exact quantity without changing cash. Split and combined material sales retain the same aggregate payable amount between counterparties. Existing quantities and copper survive copy migration.
2. All six identified below-material retail prices are retained pending explicit designer review. The reconciliation uses approved wage and wholesale bands and states its assumptions about skill, overhead and margin. Viable ordinary production is a design goal. Local conditions, failed batches and poor sale terms can cause losses. See review/PRODUCTION-PRICE-RECONCILIATION.md.
3. Keep all three authored scrolls and their original revision-pinned spells. Gameplay requires the full spell effect, creator terms and activation mapping. A placeholder use effect is prohibited.
4. Import the 100 enchantment definitions for DM review. Keep intrinsic weapon and stationary effects, storage-only MP and personal alterations distinct. Binding knowledge is independent of spell inspiration. Validate form, item capacity, personal load, proposed energy supply and activation mode separately. D09 duplicate wearer load and effect-family compatibility, and D10 payment/recharge timing and source-specific potency are still open where the catalogue describes provisional values.
