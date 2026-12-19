# Material amounts and commercial settlement

Schema 5 keeps the existing `count` field as whole **sale units**. The optional integer `micros` supplies 0 through 999999 millionths of one sale unit. A zero count requires a positive remainder. A missing remainder means zero. For example, 1.025 kg is `{"count":1,"micros":25000}`. New and older integral recipes use the same API.

| Material sale unit | One integer subunit |
|---|---|
| kg | mg |
| liter | microliter |
| m2 | square millimeter |
| m | micrometer |
| g | microgram |
| m3 | milliliter |

Sale unit comes from the pinned material profile or the optional material field `sale_unit`. A piece, sheet, vial, bundle, generic item or unclassified material requires an integer count. Unsupported precision is rejected at conversion. The source adapter parses JSON decimals directly before converting them to fixed point. All ingredient and output amounts are multiplied by batch count before inventory mutation.

`move_item` and `transfer_item` accept count and optional micros. Nested weight and volume checks aggregate exact subunits, including spatial exemptions. The inventory view exposes exact carried_micrograms and the existing whole-gram carried_g display rounded upward after summation. Encumbrance thresholds are integral grams, so this display rounding preserves their inclusive boundaries.

For a material purchase the DM requests `material-quote` with buyer, seller and lines. Each line identifies a seller lot, a new buyer lot, count and optional micros. The quote uses the standard pinned copper price per sale unit. Both participants must be at the same place, and settlement uses available physical stock and cash. Submit `purchase_materials` inside transact with actor (buyer), seller, lines, accepted_copper and public. Example quote body:

```json
{"buyer":"buyer-id","seller":"seller-id","lines":[{"lot":"steel-stock","new_lot":"steel-delivery","count":0,"micros":400000}]}
```

Exact line values in microcopper are summed. Add the previously carried balance between these two parties and round the invoice to nearest copper, halves upward in the invoice direction. Store the signed residual in microcopper for the next invoice. A reverse sale uses the opposite sign. This preserves cash and prevents repeated rounding of small lots from creating a discount. The receipt includes exact gross, whole copper settled and the residual (positive means the lexicographically first actor owes the second). No charge or rounding occurs when using ingredients in production. Market simulation, regional modifications and negotiated spreads belong to M5.

Use `migrate-m4` against a restored schema-4 database and specify a fresh destination. The upgrade preserves old actor documents including existing count, cash, pinned item prices and prior action results. New bilateral accounts start at zero. Old snapshots continue to restore with their original runtime and layout.

Use `import-enchantments` and `import-production` on staging to load the two original DM archives. Each source record retains its authored description, and embedded material bills have native fixed-point inputs. The later package's creature and ancestry sources remain in the intake archive. `binding-review ACTOR LOT ENCHANTMENT_ID` checks an owned vessel at revision one, item capacity and the technique's eligibility metadata. A generic vessel-class match cannot certify specific material restrictions or compatibility with another effect. Draft charge schedules, triggers and effect text require reviewed execution mappings. No staged scroll has an executable substitute.
