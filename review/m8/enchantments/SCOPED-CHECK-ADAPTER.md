# M8D scoped-check handoff

Reviewed against `m8-catalogues@b6d701055d22691f0f16fa57a628066b1508f5a2`, [M8C shared contract](https://github.com/tombombadil9413/Caldris/blob/b6d701055d22691f0f16fa57a628066b1508f5a2/review/m8/M8C-SHARED-CONTRACT.md) §§2–3. The existing resolver accepts only held perk refs, and its generic `against="fear"` also describes circumstances that do not establish a supernatural source. It offers no equipped-item proof, craft-tool provenance, or typed environmental exposure. All 17 rows below remain staged for gameplay. The source pins and energy, load and vessel fields are in [matrix.csv](matrix.csv).

| Entry | Exact +2 circumstance | Native opportunity or missing proof |
|---|---|---|
| Briar Guard | Resistance to ordinary thorn, brush or plant abrasion | Environmental hazard identity, ordinary exposure and worn armor; no toxin or combat DR path. |
| Calm Rein | Calm a trained mount with those reins | Trained mount and specific reins-in-use proof; no control of wild animals. |
| Duskweave | Visual Stealth in partial concealment or dim light | Shared Stealth check exists; needs visual modality and verified light/cover. Attack cover or generic sight flags alone are insufficient. |
| Firesafe Apron | Environmental heat resistance | Needs mundane environmental heat event; separate incidental heat reduction lacks a value and remains unresolved even after the check facet. |
| Force Grip | Hold or manipulate small nonliving workpieces with the tool | Needs workpiece and actual tool-use proof outside the combat action economy. |
| Graft Knife | Graft viable compatible plants with the tool | Needs consequential grafting consumer and retained season, time and material constraints. |
| Herbal Lens | Identify exposed medicinal plants with the tool | Needs visible specimen and medicinal identification check; no diagnoses or unknown magical species. |
| Lens of Appraisal | Actively use the focus to identify enchantments | A Kindled actor and held compatible focus are necessary; needs an enchantment-identification check and lot provenance. |
| Mason's Measure | Fit or assess dressed stone with the tool | Needs workpiece use in the actual fitting/assessment check; material and work remain required. |
| Quiet Sole | Stealth based on footsteps on ordinary surfaces | Shared Stealth exists; needs verified footstep modality, worn footwear and ordinary surface. |
| Rime Treads | Avoid slipping on ice | Needs actual ice footing check and compatible worn footwear; no movement exemption. |
| Smith's Hand | Control heated, compatible workpieces with the tool | Production has completion checks; needs actual heat, eligible workpiece, tool and work-phase provenance. |
| Steady Heart | Resist supernatural fear | Wight's native innate fear has a pinned supernatural cause and uses `creatures.resist`. It is the first integration fixture. Ordinary fear/intimidation must refuse the claim. |
| Surefoot Sole | Maintain footing on loose earth or gravel | Needs verified relevant substrate and an actual footing check; no climbing or movement bonus. |
| Unremarkable Finish | Conceal the vessel among similar mundane objects | Existing concealable-weapon behavior cannot stand in for comparison group or vessel-specific concealment. Needs exact lot and similar objects. |
| Unyielding Shield | Resist shove, knockdown or displacement while braced | Existing forced-movement checks do not establish a normal paid brace action tied to a held shield. Needs that state before claiming. |
| Winter Lining | Resist environmental cold | Requires actual environmental cold, distinct from typed combat damage and endurance over time. |

## Shared owner proposal

Extend the existing DM-only claim with optional `lot`, preserving existing perk and ancestry claims. An item claim is `{"source":{"id":"enchant.steady_heart","version":1},"purpose":"resist_supernatural_fear","lot":"<actor lot id>"}`. The resolved check passes native cause separately from the request claim. For the first fixture, the Wight ability supplies trusted `supernatural_fear` cause; the claim cannot set that cause. Any future generic DM context needs an explicit typed declaration and the same consumer. Do not interpret free-text stakes or the name of the triggering creature.

Use `equipment.lot(actor, key)` for exact actor-owned lot, require one item and exact pinned binding ref, and verify compatible vessel and slot or trusted tool use. Reuse energized/active condition semantics and D09 load checks with the correct wearer/tool boundary. Verify Kindled-only restrictions, intact condition, instance suppression and any activation state. Compute scope only after those checks. Steady Heart's candidate scope is `purpose="resist_supernatural_fear", skills=("any",), contexts=("resistance",), attributes=None, grant="bonus", amount=2, against="fear", excludes=(), group=None` with the additional native cause requirement. No skill or attribute is inferred from the item. Verify claim before RNG and any irreversible action; share transaction rollback with the existing consumer.

Return the normal M8C scope to the same final stacking pass. Duplicate claims for the same binding/purpose cannot grant multiple bonuses, even across lots. Distinct eligible compatible sources add and their load remains independent. Keep lot identities available to the DM audit and project only the resulting modifier to player views where appropriate. The shared owner chooses the concrete call boundary in `characters.trait_checks`, the resistance entry point, and any later production check hook. No second stacking implementation is needed.

Integration controls: same checked die and DC against innate Wight fear with/without eligible gear; mundane fear and intimidation refused; wrong actor lot, stowed or wrong slot, wrong vessel, broken/suppressed or tampered/revision mismatch, Unkindled focus, second identical binding, and unrelated purpose all refused or omit the ineligible source before RNG. Assert valid compatible perk/ancestry plus item use once each, exact retry, and archive restore of active equipment. Test production tools against a workpiece actually used by the selected plan. No production patch for these hooks is included here.
