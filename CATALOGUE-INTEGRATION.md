# Caldris 6.0 M4.1 catalogue integration

The inactive schema-5 checkpoint extends the M4 review build. The 800 previous catalogue records keep their original IDs, revisions, prices and content. The campaign remains in staging.

| New database records | Count | Review status |
|---|---:|---|
| Enchantments | 100 | DM definitions with independent item capacity, potential wearer load, natural INT gate, vessel class, mode, energy supply, access and stacking declarations |
| Binding techniques | 100 | Independently referenced patterns with exact material bills and tier work time |
| Manufacturing recipes | 150 | Pinned inputs, outputs, quantities, facilities, skill and work time |
| Consumables | 80 | Original descriptions and activation terms, including the three original scrolls |
| Embedded alchemical formulas | 80 | Exact input bills, including consumed packaging, linked to their individual outputs |

A successful source import establishes these records and dependencies. The new creative entries await reviewed effect and production mappings. Existing M4 production handlers now accept exact fractional bills for all three production disciplines. Original creature and ancestry drafts remain in the previously received source archive.

## Accounting and economic review

One million integer subunits represent one commercial sale unit of a divisible material. Stocks, transfers, batches and invoices share this representation. The M4 upgrade preserves existing whole-unit balances, cash, action history and pinned records. Only a settled invoice moves copper. Commercial half-copper ties round upward in the invoice direction, with a signed remainder carried between counterparties. The full development kit includes authoring/FRACTIONAL-MATERIALS.md and the six-item review/PRODUCTION-PRICE-RECONCILIATION.md. All proposed prices await designer review.

## Enchantment and scroll boundaries

The catalogue declares nine intrinsic weapon exemptions, 22 stationary fixture exemptions and two storage-only reservoir exemptions. Other active personal bindings declare their tier load. The original catalogue has 29 passive, 22 permanent-utility, eight self-sustaining activated, 35 charged, two triggered-charged, two personal-mana-activated and two reservoir entries. A personal-mana activation excludes Unkindled users, vitality and external MP. The one additional Kindled-only focus benefit is preserved. Stored charge and stored mana remain separate concepts.

Import checks validate the binding technique, material units, spell references, tier work/DC and INT, item cost, wearer exemption, power/activation pairing, empty starting charge, sequential recharge, manual reservoir transfer and declared strongest-identical/no-overlap rule. Each authored effect retains its limitations. The DM can inspect a concrete vessel's item capacity, class and load through binding-review. Cross-source effect-family equivalence, precise material/form applicability and D09/D10 rulings still gate execution. Authored stacking keys identify individual bindings. They cannot establish that differently named effects are compatible. No catalogue text is evaluated as code.

The three scrolls remain attached to radiance.light, storm.gust and arcane.alarm at revision one. Their reviewed spell and scroll programs are outstanding. Staged scrolls cannot be chosen as starting assets, produced by an executable recipe or activated using a generic restoration effect.

## Reproduction

Run `python -m unittest discover -s tests -v`. Integration tests cover the original M4 runtime writing a populated inventory and a fresh-copy upgrade, precise acquisition and use, split/combine/return settlement, paired residuals across restore, insufficient ingredients and atomic rollback, all three production paths, catalogue semantics, idempotent import and scroll gating. Run `python benchmark_items.py`, `python benchmark_combat.py` and `python benchmark.py` for the measurements. Machine-readable timings and transfer results are in evidence/m4-integration-*. The benchmark isolates local engine work and reports cold CLI separately. ChatGPT transport and narration are outside these timings.
