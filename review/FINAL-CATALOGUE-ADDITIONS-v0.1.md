# DM catalogue intake following M4 review

The received archive is retained verbatim. SHA-256 is `d504bbcd47d019febaba19346d43f3d18aec042339d048d7c7c845821e4d4bf7`. All 12 manifest digests and archive CRCs verified. This report compares the authored JSON with the 800 records in the m4-review staging checkpoint.

| Authored family | Entries | Intake finding |
|---|---:|---|
| Consumables | 80 | Each has an embedded production formula. Three scrolls reference existing spells of the matching tier. All three spells still await executable mappings. |
| Standalone recipes | 150 | All outputs resolve to existing equipment. Six bills of materials cost more than their outputs’ reference retail before labor. |
| Creature archetypes | 100 | Harvest material references and sale units resolve. Entry-specific abilities, biological versus nonliving outcomes, and finite harvests need reviewed mappings. |
| Ancestries | 10 | All leave natural attributes, starting budgets and affinity grants empty. Situational traits and mixed heritage need creation and persistence tests. |

All 340 top-level IDs and 80 embedded recipe IDs are distinct and clear of the checkpoint IDs. Ingredient quantities were positive, and their IDs and units matched the M4 material catalogue. Packaging references resolved. These are source checks. The package supplied zero enchantment records and introduced zero executable entries at intake. The M4 review checkpoint remains the baseline.

## First M4 adapter decision

134 standalone recipes and 41 alchemical formulas require fractional kg, liter or m2. M4 takes integer counts of catalogue sale units. Represent material balances and debits in exact subunits while retaining the sale unit for price and display. Test split lots, interrupted work, retries, conservation and legacy inventory conversion before mapping these formulas. Keep indivisible items in whole units.

Independent recomputation against M4 prices reproduced the six input-cost flags: smokestone sphere, aquamarine sphere, resonant sphere, arcane lens sphere, crystal binding lattice and barrel. Input cost exceeding retail can be a legitimate economic choice. Review the six as a group before changing any prices or ingredients.

Mana products require reviewed reserve and settlement rules, including a quality change at completion. Scrolls require creator-bound effects and spell programs. Keep these as mapping dependencies. Creature-specific HP and proposed ancestry traits belong in the design review before use. The player-facing ancestry guide can be reviewed separately from the DM catalogue.
