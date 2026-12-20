# Independent C1 creature audit

C1 (`bd270c0`) and the C2 plus rulings checkout (`d75e644`) each spawned all 100 archetypes through guarded engine turns. The oracle reads source rows from the original hashed archives and compares attributes, resources, defenses, base skill ranks and explicit unconditional rank overrides, natural attack terms, natural DR, movement, life status and reward ceiling. All passed. An export and verified restore preserved the authoritative tables, including all 100 creatures. This audit measures the typed sheets and clause classifications. It does not credit staged clauses as executed abilities. [C1 matrix](creatures-bd270c0/creature_audit-0/creatures.csv) · [C2 matrix](creatures-d75e644/creature_audit-0/creatures.csv)

| Check | C1 bd270c0 | Current d75e644 |
|---|---|---|
| Creature ability clauses | 84 classified as mapped, including 11 notes. 173 blocked. | 99 classified as mapped, including 11 notes. 158 blocked. |
| Authored magical natural attacks | Eight have magical attack records and are blocked at C1. | C2 implements magical resolution. The per-entry matrix retains source-specific blocks. |
| Creature entries in checked-in ledger | 100 staged despite the live sheet mapping. Confirmed stale artifact. | 100 tested at sheet scope. |
| Mixed damage against a wraith | 8 mundane slashing and 5 supernatural fire caused 13 HP loss. | 9 HP loss, as required. Only the mundane slashing is halved. |
| Prior independent QA-001–007 cases | All passed. | All passed. |
| Upstream focused M8 suite, Python 3.12 | 99 tests passed. | 103 tests passed. |

The independent reward replay refused an unresolved defeat, allowed a noncombat award, returned the same receipt after restore and exact retry, and refused both a duplicate recipient and an award across recipients above the shared creature ceiling. Contribution and future resolution-identity semantics still need targeted acceptance checks under R-M8-08(a). The mixed-damage test calls the common resolver directly in a rolled-back transaction. Upstream focused regressions also cover innate ability calls and reaction handling. [C1 focused suite](upstream-bd270c0.log) · [Current focused suite](upstream-d75e644.log)

## R-M8-08 implementation checks

- **Harvest opportunity.** A failed bear harvest yields nothing. After verified restore the same harvester is refused, but a different harvester can use identical terms and recover material from the same remains. This reproduces the per-harvester retry gap described in the approved ruling. Track the material and work opportunity on the remains and require recorded, materially different circumstances for a further attempt. Preserve valid collaboration, exact retry and the source ceiling. Use a work duration and eligibility check before crediting this facet.
- **Ordinary Mend on a nonliving creature.** An iron golem starts with 10 HP missing. Ordinary Mend spends 2 MP and restores 3 HP on both tested pins. Both the single-target and group restore paths need compatible target semantics before payment. Add controls for a living target, a nonliving target, an authored compatible repair and mixed eligible/ineligible recipients.
- **Remaining creature facets.** Keep mode-specific movement and conditional Shade incorporeality listed as unverified or blocked until the relevant native state exists. A base speed match alone cannot establish that a creature can use that speed in a particular medium.

The R-M8-08 cases are acceptance gaps against the newly approved rules. The current commit records the approval. It makes no claim that those corrections have landed. [Guarded and resolver evidence](creatures-d75e644/creature_audit-0/events.jsonl)

## Reproduce

Detach a fresh worktree at either named revision and run from the QA branch. Use a new output directory for every run. The independent command currently exits 1 for the documented gaps. The focused upstream unittest suite exits 0 on both pins.

```sh
git worktree add --detach ../m8-creature-review d75e644
rev=$(git -C ../m8-creature-review rev-parse HEAD)
python -B qa/m9/run.py --engine ../m8-creature-review --commit "$rev" \
  --scenarios creature_audit spatial transfer area weapon restraint acceptance --out ../creature-replay
(cd ../m8-creature-review && python -B -m unittest discover -s tests -p 'test_m8_*.py' -v)
```

[Historical C1 run metadata](creatures-bd270c0/summary.json) · [Current run metadata](creatures-d75e644/summary.json)
