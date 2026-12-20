# M8 implementation support at 78a2def

All five original independent reproductions pass on the corrective commit and again on P3. Two further defects reproduce through the ordinary action interface. Fix the two damage and stacking rules before interpreting combat or consumable balance simulations. The largest immediate production gain is workshop authoring. For new engine work, prioritize scoped check modifiers and bounded sensory queries. [Issue register](issues.json) · [Per-entry dependency matrix](families-78a2def/families-0/dependencies.csv)

## Independent replay

| Finding | Original failing behavior | Corrective commit b260688 | P3 78a2def |
|---|---|---|---|
| QA-001 | Dawn Chorus heals a recipient at another place | Pass | Pass |
| QA-002 | Invalid transfer operation escapes the normal refusal envelope | Pass | Pass |
| QA-003 | An area attack hits a departing traveller at the origin | Pass | Pass |
| QA-004 | A longsword can use ranged delivery and Archery | Pass | Pass |
| QA-005 | An Arcane Snare target can walk while restrained | Pass | Pass |

These closures cover the replayed behaviors. In particular, the snare test establishes immobilization. Root Grip's half-speed movement deserves a separate travel test since sharing a blanket walk refusal could turn partial impairment into immobilization. [Earlier failing revision](retest-95d5fdf/summary.json) · [Corrective replay](retest-b260688/summary.json) · [P3 replay](retest-78a2def/summary.json)

| New finding | Evidence | Correction and regression |
|---|---|---|
| QA-006 · thrown melee damage | With a held dagger, AGI +2, an attack die of 15 and a damage die of 3, melee deals 5 and throwing deals 3. Reproduced on all three production commits. | Master VI specifies that thrown melee weapons retain applicable melee damage. Keep valid thrown delivery and proficiency checks. Calculate the damage modifier from the weapon's eligible melee attribute. Compare melee, thrown and an ordinary ranged weapon. |
| QA-007 · a weaker dose displaces an active stronger one | Stone Guard followed by Stone Skin drops physical DR from 2 to 1 while the first salve is still active. Storm Dash followed by Windstride likewise drops the ordinary speed bonus from 5 to 2. | P3's last-dose replacement conflicts directly with the authored strongest-effect wording on the two salves. Keep independently expiring sources and project the strongest eligible value in a channel. Test both orders, an exact retry and expiry after restoration. The speed pair demonstrates the same implementation behavior. Its individual entries do not repeat the salves' explicit strongest-effect wording. |

The thrown damage finding concerns damage after a successful hit. The ward result requires only two consumables and is independent of pending cross-source stacking decisions. Both use disposable characters and actual catalogue records. [P3 requests, dice and outcomes](support-78a2def/acceptance-0/events.jsonl) · [Source and reproduction details](issues.json)

## Successive production commits

| Engine commit | Independent source-to-plan comparisons | Native overlap test |
|---|---|---|
| 943f5e5 · P1 | 149 manufacturing plans | Consumable-use programs absent |
| ccfefee · P2 | 149 manufacturing plans and 75 formulas | Consumable-use programs absent |
| 78a2def · P3 | 149 manufacturing plans and 75 formulas | Both pairs reproduced QA-007 |

For each executable plan the QA oracle compares pinned ingredient totals, consumed packaging, base DC, skill and facility, then compares durations at batch sizes 1, 2 and 7. These checks inspect the actual plan returned after restore. Claude's separate production suite exercises fulfillment using synthetic facilities. Neither establishes that a campaign already contains a workshop. P3 maps self-use for 26 of 80 consumables. The other 54 remain staged. [P1](support-943f5e5/summary.json) · [P2](support-ccfefee/summary.json) · [P3](support-78a2def/summary.json) · [P3 upstream test run](upstream-78a2def.log)

## Work with the highest reuse

The matrix covers 1,240 authored heads and 180 derived heads across the five pinned archives. Each row records its source ID and revision, ledger status, direct families, prerequisite IDs, transitive family requirements, referenced lots, exclusions and source terms. A lot reference suffices for an ingredient debit. Executing the ingredient's own special ability is a different dependency. A spell with a partial mapping keeps its outstanding facets. Of 320 spells, 41 have a mapping with no ledger exclusions, 26 have partial mappings and 253 have none. [Matrix](families-78a2def/families-0/dependencies.csv) · [Computed family counts and ties](families-78a2def/families-0/leverage.json)

| Priority and shared capability | Conditional reach at P3 | Smallest useful delivery |
|---|---:|---|
| 1. Facility records and ordinary inventory lots | 149 manufacturing plans need facilities. 128 equipment/material heads need only the lot family in this classification. | Have the content author supply the nine manufacturing station types and two alchemy station types at eligible locations. Check station presence through the production entry point. Review each plain lot's authored use. The 75 standard formulas also carry R-M8-07. |
| 2. Scoped check modifiers | 29 perks with check alone, including prerequisite closure. Adding progression reaches 38. Check plus binding covers 15 enchantments, and check plus choices covers five ancestries. | Reuse the check calculation. Resolve actor, exact check purpose, source, prerequisites and expiry before adding a modifier. Carry source identity through respec and restore. Enchantments still require a valid vessel, compatible binding and applicable wearer capacity. |
| 3. Bounded sensory queries | Sense alone covers 15 unmapped spells. Sense plus visual effects covers 24. At three families, sense + visual + minor and object + visual + minor tie at 37. | Start with local queries over eligible sources. Preserve per-spell radius, barriers, contact, mastery disclosures and visibility audience. Put minor-spell limits and scene changes through their own checks. |
| 4. Administration of a dose | 17 consumables have administration as their only outstanding family in the model. Adding injury or stacking raises this to 20. | Fix QA-007 first. Reuse existing payloads. Validate recipient eligibility, application time, range and the authored delivery method before consuming a lot. |
| 5. Persistent objects, structures and recurring exposure | Object state occurs in 80 unmapped spells and 23 partial mappings. Its presence alone completes few entries. Eight authored heads need recurrence. | Give mechanically consequential objects stable IDs, material, location, expiry and provenance under R-M8-03. Add section HP/DR only where authored. For areas, key repeat protection to the cast, round and target. Track first-hit SPI separately with the authored scope. |
| Later specialist work | Biology + harvest + movement covers at most eight creatures under this grouping. Binding + check + vessel covers 15 derived techniques. | Require creature-specific eligibility and yields. Test charging, trigger windows and item/wearer limits before considering individual bindings executable. Keep derived techniques separate in totals. |

The subset search scores an entry only when all its classified families fit the selected set. The overall single-family maximum is facilities (149 authored rows). Adding lots brings the modeled total to 277, and adding material substitution brings it to 357. These are upper bounds on entries eligible for individual review. A family has no fixed engineering cost. Substitution still needs exact units, per-recipe eligibility and settlement checks. For Pottery, the three scroll spells and the two energy-reservation items, preserve the specific dependency. Leave anti-magic terms and alchemy mana, quality and qualified-source decisions with the player under R-M8-06/07. [Search output](families-78a2def/families-0/leverage.json)

## Acceptance and reproduction

The executable probes cover all available production plans, the thrown dagger and two pairs of consumables. The separate parameterized acceptance cases specify the expected behavior for sensory disclosure, section damage and expiry, recurring damage, contextual perks, workshops and overlapping doses. Cases for staged effects await a production mapping and receive no pass credit here. [Runnable probes](../../qa/m9/acceptance.py) · [Acceptance cases](../../qa/m9/catalogue-families.feature)

From the QA branch, use a fresh destination for each run. The P3 acceptance command exits nonzero when the two documented findings reproduce. The other two commands below should succeed.

```sh
git worktree add --detach ../cal-p3 78a2def791242c596a043c34a1cab15905564bdc
pin=$(git -C ../cal-p3 rev-parse HEAD)
python -B qa/m9/run.py --engine ../cal-p3 --commit "$pin" --scenarios acceptance --out ../p3-acceptance
python -B qa/m9/run.py --engine ../cal-p3 --commit "$pin" --scenarios spatial transfer area weapon restraint families --out ../p3-audit
python -B qa/m9/verify.py
```

Repeat the acceptance command in separate clean worktrees at 943f5e5 and ccfefee to reproduce the P1/P2 comparison. The corrective and P3 test logs also record the upstream M8 suite run independently against each checkout. This audit used synthetic saves and made no campaign or production changes. [Corrective upstream tests](upstream-b260688.log) · [P3 upstream tests](upstream-78a2def.log)
