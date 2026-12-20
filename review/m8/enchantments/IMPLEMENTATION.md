# M8D enchantments and binding techniques · first tranche

Branch `m8-enchantments`, forked at M8 `e898920`. The original enchantment archive is unchanged. Its SHA-256 is `4bcbafc024208f264c088ed9b286430131d8a39dd44624c28ead1c93ab0efcd7`. The generated matrix accounts for all 100 authored effects and all 100 derived techniques. Each row includes the canonical source digest, exact bill, tier, vessel category, work, DC, costs, energy, Unkindled policy, effect and limitations. [Per-row catalogue and dependency matrix](matrix.csv)

## Native effect consumers

| Effect | Executed behavior |
|---|---|
| Keen Edge | +1 flat physical damage with a compatible edged weapon. Reviewed compatibility uses slashing or piercing with Bladed Weapons or Polearms; archery launchers and blunt profiles are refused. The flat bonus is outside critical doubling. |
| Piercing Point | +1 penetration on the physical weapon hit, through existing D08 mitigation. The armor reduction remains bounded by DR. |
| Ember Edge, Winter Edge, Thunder Edge, Force Edge | One separate 1d4 component of the corresponding type on a hit. A miss draws no rider dice. Critical hits double base dice only. D08 settles the hit once. The base keeps its original mundane or supernatural origin and the rider is supernatural, so Radiant Ward cannot absorb the mundane share. |
| Reinforced Harness | +1 DR through the primary armor path while the bound armor is worn and intact. Native penetration still applies; storage and suppression stop the benefit. |
| Glacial Plate | Cold resistance while the bound armor is worn and active, projected as the existing D08 resistance trait. An identical resistance does not halve the damage twice. |

Existing item capacity and binding compatibility checks apply before a project debit. Both armor effects reserve their full authored wearer load when energized. Intrinsic weapon effects reserve zero personal load. The code adds typed catalogue lookups to existing binding and equipment paths and reuses the original attack, reaction, mitigation, inventory, suppression and archive flow. Legacy fixture bindings retain their existing program representation. No database schema or archive layout changed.

The native project test uses a **separately authored synthetic bench and technique** referencing the real Keen Edge row. It uses the exact source bill and work terms. The native path enforces known technique, 0.050000 kg of quartz, 2 MP paid once and 7,200 seconds of work. A wrong bill refuses at authoring. The work result installs one bound item effect; an exact completion retry repeats the receipt with no further material or MP debit. This verifies the production machinery with synthetic terms. The catalogue's 100 derived techniques retain their staged facility and eligibility gate. The M8D source supplies vessel categories, bill, work and DC, while the reviewed station/access and item-specific procedure remain dependencies. No existing save gains items, techniques or effects merely by loading the revised runtime.

## Handoff and next native dependencies

- **Claude’s shared effect contract:** reviewed at `b6d7010`. Its `trait_scopes` claim currently resolves held perks, with ancestry integration proposed. Add verified equipped-lot provenance before an item can participate in that contract. Wire item-scoped modifiers through the existing typed purpose and stacking rules. Require a specific active vessel and predeclared eligible circumstance. `bindings.definition` exposes exact reviewed effects for currently installed records. Extend this route with the shared owner. The combat consumer patch on this isolated branch is based on `e898920`; review its D08 and equipment hooks against Claude’s current changes before integration.
- **Charge and personal activation:** the legacy controls verify zero initial charge, sequential intact/inactive recharge, paused recharge while active, reload after restore, and personal-MP-only activation without vitality or reservoirs. The 47 charged, triggered, activated and mana-activated rows still need native target/reaction timing, duration, invocation or another effect-specific mechanic. Keep on-hit bonuses separate from standalone activations, and keep charge expiry and availability tied to the particular lot.
- **Reservoir I/II:** the current engine stores MP by focus lot and validates its cap from the underlying focus record. Bound reservoirs need a single effective capacity/rate lookup consumed by charge, spend, transfer, unbinding and saved-character audit. Review the base-focus/strongest-binding interaction and donor compatibility with Claude before wiring this shared path. Both rows retain separate storage-only accounting and no natural recharge.
- **Release sequencing:** follow the matrix for contextual checks, physiology, private sensory state, persistent objects, spatial compartments and paired fixed gates. The 54 remaining consumable effects and fixed workshops are later work. Workshops also gate catalogue-stage binding production, so the next useful facility exercise is one reviewed accessible station and one exact native binding plan, with an interrupted save/retry and conservation check.

M11 remains suspended. This branch is an isolated production candidate for review. [Audit generator](audit.py) · [Developer tests](../../../tests/test_m8_enchantments.py)

```sh
PYTHONPATH=. python -B review/m8/enchantments/audit.py > /tmp/caldris-m8d-matrix.csv
diff -u review/m8/enchantments/matrix.csv /tmp/caldris-m8d-matrix.csv
python -B -m unittest discover -s tests -p test_m8_enchantments.py -v
PYTHONPATH=tests python -B -m unittest test_m8_enchantments test_m41_directive.Capacity \
  test_m41_directive.BindingWork test_catalogue_integration test_m4 -v
```

## Verification

- Python 3.12.14 passed 60 tests in 52.934 seconds, covering the eight mapped effects, native binding work, capacity, save restoration, and the existing activation and recharge paths. [Test output](test-results-py312.txt)
- Python 3.13.5 passed all seven M8D tests in 10.128 seconds. [Test output](test-results-py313.txt)
- Regenerating the 100-row matrix reproduced the committed CSV byte for byte.
