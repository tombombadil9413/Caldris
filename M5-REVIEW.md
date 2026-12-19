# Caldris 6.0 M5 economy and social review

Build **6.0-master-M5.0** uses schema 6. The checkpoint is paused in staging at revision zero. The implementation extends M4.1 at 5daa561. The player's approval covers the rulings and reference prices in [the independent directive](spec/M4.1-CORRECTIVE-DIRECTIVE.md). The test executions below are Codex engineering evidence. Independent runtime sign-off is pending.

## Review and reproduction

Run from the development package with Python 3.12 or later.

```sh
python -m unittest discover -s tests -v
python benchmark_m5.py
python benchmark_items.py
python benchmark_combat.py
python benchmark.py
python caldris.py restore checkpoint/Caldris-6.0-master-M5-staging.zip fresh
python fresh/caldris.py --db fresh/state.sqlite status
```

Use `python caldris.py --db old/state.sqlite migrate-m41 copy.sqlite` for a restored schema-5 database. The copy retains actor records, inventory, bilateral signed microcopper, transactional results and pending deadlines. It constructs indexed credit exposure before any further spending, schedules overload checks for affected legacy actors and adds the six immutable retail revisions. A prior liability that exceeds available cash remains outstanding. Additional spending requires enough funds to cover the resulting reserve or an authorized credit facility.

## Correction ledger

| Requirement | Behavior | Regression evidence |
|---|---|---|
| M4.1-01 | Ordinary damage and every incapacitating life transition share an idempotent interruption handler. A damaged workshop or vessel can also interrupt. Ineligible assignments fail validation and due processing. | Interruptions and BindingWork in tests/test_m41_directive.py. A 600-second queue stops at 120, retains progress and ingredient costs across retry and restore. |
| M4.1-02 | The primary Armor Handling check uses skill proficiency once. Other impaired skills retain up to two points. Rank-six conversion leaves independent disadvantage intact. | Interruptions tests ranks 0, 1, 2, 6. Original movement, SP and armor regressions remain. |
| M4.1-03 and D12 | Every pair has one signed residual. Exposure sums positive payables separately from receivables. Cash reservation applies after settlement to both parties, including company accounts. | Liability tests use 100 vendors at 0.49c, zero cash, reversal, exact ties, unrelated receivables, credit limits, closure, aggregate resale, copy migration and restored replay. |
| D08 | Stable largest-remainder DR allocation preserves declared component order. | Existing Directive and M4 combat regressions. |
| D09 | All energized personal copies reserve load. Group, scope, attribute and operation determine equivalent effects. Highest eligible contribution applies. Overload damage uses arcane protection and ordinary injury, concentration and survival. | Capacity tests cover warning, timed interruption, ward, lethal injury, save, suppression and reactivation. BindingWork exercises two weapons. Prior tests cover band boundaries and exempt catalogue classes. |
| D10 | Binding MP uses 1/2/4/7/11/16 once per project. A mapped energy program can recharge sequentially and pay for an attempted activation. A reviewed overbinding procedure requires a particular vessel, excess, consequence and affirmative consent. | BindingWork and M4 reservoir tests. The synthetic tier-I project and its cost assertion were updated from 3 MP to the approved 2 MP. |
| D11 | Compound inputs specify physical components, amounts, properties and quality. Salvage is bounded by the recipe's actual consumed inputs. Containment trees move atomically between actors. | BindingWork and the retained fractional material and M4 production tests. |
| Prices | Retail v2 values in copper are 2,700, 4,580, 3,920, 3,560, 7,190 and 460 in directive order. Previous revisions and recipe inputs remain pinned. | test_six_price_revisions_are_additive_and_idempotent and evidence/m5-transfer.json. |

For exact material sales one copper comprises 1,000,000 microcopper. Four integer percent factors can introduce eight additional decimal places. Settlement uses integers throughout, rounds only the invoice total to the nearest copper, with half ties in the invoice direction, and preserves the exact signed balance. The player sees copper decimals for liabilities and conventional coins for tender. A credit limit covers residual exposure up to the authorized whole-copper ceiling. It grants no cash. Uncollected credits confer no spending power. Market fees are explicit fixed charges per distinct quoted offer on an invoice. Other taxes or payments require authored terms.

## Economy and social entry points

Use synthetic databases for tests. Each mutating command takes an idempotency key, expected revision and actions. `adjudicate` accepts DM operations and `transact` handles ordinary actions. Both share the transaction dispatcher. The tests in the full development kit provide executable examples of all contracts. The provided commands assume a trusted DM selects the authorized character and audience.

- **Markets** use `open_offer` and `close_offer`. Replace terms in a single batch on an established local supply, demand or period change. An ask sells merchant inventory to a customer. A bid buys from the customer. Quoting via `market-quote` pins the seller, buyer, revision, factors, price and any fees. Submit `trade` with the same lines and the accepted copper and fee amounts. Remaining demand or supply and physical stock are separate limits. A merchant with registered terms cannot bypass them through the original standard-material path. Special lots require an explicit appraisal.
- **Books** use `open_account`, `assign_manager`, `book_transfer`, `authorize_credit` and `close_account`. Owners use `deposit`, `withdraw` and `finances ACTOR [ACCOUNT]`. Funding and withdrawals are capital movements. Business net is operating receipts less operating outflows. Commercial stock is held by the designated merchant actor. A business requiring separately owned inventory needs its own merchant actor. Balances use integer copper with decimal string storage for unrestricted account totals.
- **Obligations and property** use `contract`, `resolve_default`, `register_property`, `lease_property`, `end_lease` and `transfer_title`. Each agreement supplies its first due second, interval, count, amount, consequence and optional public decision notice. Automatic settlement aggregates through the next competing event or first unfunded due date. Equal-time automatic events precede decisions. Defaults suspend collection until adjudicated. Title sales transfer money and ownership atomically. Inheritance is separately authorized.
- **Social state** uses `persona`, `remember`, `relate`, `social_request`, `faction`, `membership`, `reputation` and `local_case`. Persona records can expand from a name and link to a full actor. A witness remembers only their own evidence. Explicit transmission can use a known source. Give repeat gifts and compliments a stable stimulus key. Accepted or impossible requests resolve directly. Negotiable requests require declared stakes and an engine check. The DM adjudicates concessions and autonomy. Numeric standings, confidential facts and the private dice audit stay in scoped DM queries. The DM authors qualitative `social_observation` entries from observed evidence for `relationships ACTOR`. Use `dm-social` for an observer, particular memory, faction membership, regional or professional reputation or local case.
- **Equipment** uses `accept_hazard` for a voluntary band increase. Entry checks resolve in the triggering batch. Later checks run at 600-second intervals. A timed action by that actor returns at the check boundary so elapsed progress and resulting damage both persist. Use `set_binding` for permitted toggles and deliberate reactivation and `activate_binding` for paid mappings. Passive item capacity stays occupied. Natural recharge is evaluated from the last eligible timestamp on demand. Unmapped source text is inert. `damage_item` applies adjudicated condition loss. Experimental procedures require `accept_risk`. The DM can inspect overload rolls by action via `audit`.

## Scope carried forward

The 1,310 current IDs consist of 1,130 original authored entries and 180 derived technique/formula records. Six extra price revisions bring the stored total to 1,316. The separate source archive holds the remaining 100 creature and 10 ancestry drafts for M6/M8. The full source count is 1,240 unique authored entries. The three scrolls keep their original spell references. The 100 authored enchantments, manufacturing recipes, consumable effects and formulae remain staged pending reviewed mappings. Energy, salvage, experimental and activation handlers are exercised with synthetic definitions. The deferred M3 spell families and source-specific compatibility work remain in DECISIONS.md.

The current scope supports specified contracts and ledger movements. Specialized credit instruments, collateral seizure, insolvency, foreign exchange, investment returns, construction projects, jurisdiction-specific enforcement, bespoke workshop access and autonomous commercial policies still need dedicated procedures or authored local terms. Faction compatibility, information transmission, appointments and law enforcement require explicit DM events. The engine cannot infer the plausibility of testimony or guarantee secrecy if the DM puts secrets into a public text field. Ordinary reputation and personal relationship data stay separate from that projection. Full campaign acceptance and ChatGPT client timing remain later gates.

## Executed regressions

All **157 tests passed in 40.287 seconds** on this workspace. The suite retains 111 previous cases and adds 16 M5 economy and social tests plus 30 directive tests. These include a real populated schema-5 fixture created by the archived M4.1 engine, migration of a signed residual, replay after migration, experimental destruction, collateral-free credit authorization and refusal to close an indebted account.

## Local benchmark results

The standard library harness ran under Python 3.12.14 and SQLite 3.53.1 on Linux x86-64. The M5 synthetic fixtures each contained the stated number of unrelated actors, personas, businesses, offers, account residuals and future events. Fixture setup was outside the timed region. Verification confirmed unrelated balances, signed residuals, inventory documents, profiles, supply and event states were unchanged. The raw reports include sample counts, maxima, medians, payload sizes and SQL query plans.

| Operation | Samples per size | p95 at 20 (ms) | p95 at 10,000 (ms) |
|---|---:|---:|---:|
| Merchant quote | 100 | 0.219 | 0.281 |
| Trade including SQLite commit | 100 | 8.996 | 8.902 |
| Thirty wage periods in one committed advance | 80 | 3.562 | 3.543 |
| Scoped business books | 100 | 0.226 | 0.141 |
| NPC memory context | 120 | 0.041 | 0.041 |
| Cached NPC context | 120 | 0.018 | 0.027 |
| Fresh process including CLI and JSON for books | 12 | 78.332 | 93.073 |
| Standard attack | 150 | 6.740 | 5.380 |
| Learned Mend | 150 | 7.173 | 4.964 |
| Spell attack | 150 | 6.788 | 4.760 |
| Direct fractional material purchase | 100 | 6.450 | 8.819 |

The benchmark checks one aggregate posting per thirty wage periods. Distinct obligations with interfering deadlines run in chronological order. Combat and inventory benchmarks use the same counts of background actors and scheduled events. The separate foundation workload at 25,000 observations and future events measured 3.044 ms p95 for committed checks and 3.527 ms for six days with three due notices. ChatGPT transport and narration are outside these timings.

See `evidence/m5-tests.txt`, `evidence/m5-economy.json`, `evidence/m5-items.json`, `evidence/m5-combat.json`, `evidence/m5-foundation.json` and `evidence/m5-transfer.json` in the source package.
