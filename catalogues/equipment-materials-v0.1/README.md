# Caldris 6.0 — Equipment and materials authoring catalogue v0.1

DM-only authoring data. Do not expose catalogue listings to the player outside discovery or appropriate accessible shop inventory. Prepared against master specification VIII, IX, X and XIX. No active campaign state or old campaign migration.

## Contents
- weapons.json: 40 standard weapon templates, including all 23 approved baseline templates.
- armor.json: 22 primary armor templates including the 8 approved baselines.
- shields.json: 8 shield templates including the 4 approved profiles.
- focuses.json: 30 unenchanted focus templates.
- mundane_items.json: 150 mundane items and ammunition, including consumable mundane provisions; separate alchemical catalogue remains pending.
- materials.json: 80 material/resource records, with pricing units and draft substitution properties.
- validation.json: structural authoring tests, not M4 engine tests.

## Import contract and limitations
These are creative authoring records, not a claim of compatibility with Codex's final engine schema. Map skill names, properties, focus check categories and IDs through an explicit importer. Quality, material, rarity, durability, physical handling, personal capacity and item capacity use approved global rules. Do not implement independent stacking or grant effects simply because an item description contains an evocative word. All currency values are integer copper. Prices denote standard-quality reference prices before applicable market and quality adjustments. Weights are complete standard templates, except raw materials which use weight per declared unit. A weapon's range is its effective projectile/thrown range, not its melee reach; reach is an independent property. Ammo IDs are per unit. Hand requirements are per active use; physically necessary loading and other requirements still apply. Armor is one primary profile; descriptive garments do not stack DR. Alternate shield models use the approved shield profile, including directional constraints. No magical abilities are innate to these focus templates. Focus quality applies only to the designated check where compatible and actively used; an empty grimoire is not a spell-learning source and a focus must not create a check for automatic casting. No ordinary focus changes the caster's innate affinity or natural attribute eligibility. Different focus functions are not a blanket stacking permission. Material capacity adjustments are draft item-vessel adjustments, not personal capacity; apply once only to a compatible vessel, not for each component. Material multipliers describe relative properties for suitable substitutions; composite item weight/cost changes need component-aware recipes, not blindly multiplying complete item mass or price. No automatic extra damage, resistance, mana or spell access from a raw material. Non-equipment resources do not acquire equipment modifiers just because they have a material record. Nullable durability fields are intentionally unresolved/nonapplicable; never treat null as zero/broken. Suggested storage volumes are draft descriptive data requiring M4 container schemas.

## Decisions made within delegated authoring scope
Additional weapon/armor profiles reuse approved properties and combat rules; tradeoffs include weight, cost, reach, damage type and availability. Dagger/spear/handaxe/trident throwing ranges, nonmetal weapon durability, armor variant prices/weights, focus specializations, material prices/units/substitution modifiers and mundane item prices/weights/volumes are new catalogue proposals, not previously approved universal rules. Default primary materials are approximate for composite items; actual bill of materials to be authored with recipes. Quality is standard by default. Material prices and capacity modifiers are deliberately provisional pending cost/benefit and production testing. No recipes, enchantments, reservoirs, legendary artifacts, creature loot tables or regional distribution have been authored in this package. No mechanics beyond existing approved framework are intended.

## M4 acceptance tasks
- Map all records to schema and validate references, legal equip positions, ammo compatibility, quality and material eligibility, price/weight units and integer copper arithmetic.
- Test full attack/damage/penetration and armor/shield resolution; verify nonmetal durability baseline and heavy/versatile/reach property compatibility.
- Test that the mundane focus bonus is applied once to its designated existing check and never produces free mana or stacking loopholes. Finalize passive enchantment and active focus differentiation separately.
- Test that alternate materials affect only compatible components and capacity adjustments apply once; no free material upgrades by repeated substitution.
- Reconcile finished prices with actual material quantities, wages, crafting time and buy/sell spreads when recipes are available; correct profitable infinite loops, not legitimate production margins.
- Confirm container, food, ammunition, tool, repair and transport accounting; distinguish descriptive notes from executable rules. Explicitly resolve any ambiguity; do not silently invent universal mechanics.

Validation here is limited to counts, references, uniqueness, bounds, approved baseline dice/armor profiles, shield mapping and nonmagical focus restrictions. No engine integration or balance benchmark has been executed.
