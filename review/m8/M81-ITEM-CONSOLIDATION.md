# M8.1 item-consumer consolidation · production baseline

2026-12-20 · Claude Code, executing phase 1 of spec/NEXT_CLAUDE_M81_PERK_TRANCHE.md (f70d85f). The authority is the player's approval in DECISIONS.md at 8066a7b. This is not M8 acceptance, formal M9/M10, M11 or campaign activation.

## Promotion

| Item | Value |
|---|---|
| Prior production | `bb704521c6d6753ed2483451b7cd5a1342ddb625`, plus approval and assignment docs `8066a7b` and `f70d85f` |
| Approved runtime | `1a5012951e366d508d88a02b4370c025d635a6e0` (Codex) |
| Reviewed delivery | `421e196d8e6e35e850c663d9481bf1a44eaf5dfc`. It adds only the report, fixture and evidence files after the runtime commit. |
| Production merge | `464d970`, a non-fast-forward merge with parents `f70d85f` and `421e196`. There were no conflicts. |
| Difference from the delivery | `DECISIONS.md` and `spec/NEXT_CLAUDE_M81_PERK_TRANCHE.md` only. `engine/`, `caldris.py`, `catalogues/` and `dm/` are byte-identical to `1a50129`. |
| Runtime identity | Build `6.0-master-M8.1`, schema 8, fingerprint `5088dbd786187b552df8bb74a119b018038a7c1d72faac46306f97288a1a9cc6`, 43 members. Matches the approved value ([runtime-identity.json](m81-items/runtime-identity.json)). |

**Same-build compatibility check.** The runtime changed while the build id `6.0-master-M8.1` stayed the same, which is the situation that produced issue #17. So I made a save on the previous M8.1 runtime `7102203` (runtime `adf7f4f8…`), with a native dwarf and a mixed-heritage orc. On the merged reader:
- it passed `verified_restore` and validated;
- a legal DM resistance check with an ancestry scope committed;
- the exact retry returned the original receipt;
- the save re-exported under `5088dbd7…`.

Existing M8.1 saves therefore remain readable. The M8.0 reader and its #17 limitation, which refuses early creature records inside an encounter, are unchanged.

## Evidence

**Reused, on the exact runtime:**
- Codex: 431 full-suite tests and 37 focused tests per interpreter, plus the packaged-kit checks ([M81-ITEM-CONSUMERS.md](M81-ITEM-CONSUMERS.md)).
- ChatGPT: 41/41 named assertions on the trusted kit ([CHATGPT-HOST-QA-M81-02.md](https://github.com/tombombadil9413/Caldris/blob/a4ed842bbd3c62371241f1ef75711cf4480089aa/review/m9-preparation/CHATGPT-HOST-QA-M81-02.md)).

**Post-merge targeted check on `464d970`.** The full suite was not rerun, because the runtime is byte-identical.

```sh
PYTHONPATH=tests python3.12 -B -m unittest -v test_m81_item_consumers test_m8_ancestry_runtime test_m8_ancestry \
  test_m8_integration test_m8_creatures test_m8_enchantments test_m8d_replay test_m8_portable test_m8_production test_m8_qa test_m7
```

| Interpreter | Result | Warnings |
|---|---|---|
| CPython 3.12.3 | 135 OK (47.7 s) | none |
| CPython 3.13.18 | 135 OK (44.1 s) | 14 ResourceWarnings (unclosed test connections) |

[focused-py312.txt](m81-items/focused-py312.txt) · [focused-py313.txt](m81-items/focused-py313.txt)

These checks cover:
- native audit;
- Steady Heart cause and duplicate lots;
- the Deflection miss spend, exact replay, the magical-resistance refusal and the reaction budget;
- the Ward lethal transition with no healing or reaction;
- charge settlement and breakage;
- the ancestry and perk resolver, and the ten earlier effects;
- QA-006 and QA-007;
- creature lifetimes, the M8.0 upgrade with its fail-closed controls, and restore with exact retry.

`gen_production.py --check` exits 0.

## Readiness (regenerated `summary.json`)

**Enchantments.**
- 13 executable on synthetic prebound gear: 7 `tested` and 6 `mapped`. The 6 are exercised, but only through short keys; see M81-CONSOLIDATION.md.
- The worn-effect vessels are fixture items: work tunic, work gloves and travel cloak.
- 87 `staged`. Thermal Shunt is among them, now marked pending `E-COMPONENT-KEY`.
- None is acquirable.

**Binding techniques:** all 100 `staged`.

**Ancestry:** unchanged (1 tested, 4 partial, 5 blocked).

**Perks:** unchanged (41 tested, 2 locked, 12 partial, 74 pending, 21 blocked).

The ledger tooling changed in one place: the obsolete Steady Heart staged note became the Thermal Shunt blocker.

## Limitations retained

- Thermal Shunt has no stable component key, and no ruling has been made on one.
- No catalogue binding acquisition, facilities or new reservoirs. Q-M8D-01–03 and Q-M8-12 remain open.
- The M8.0 active-encounter migration stays unsupported.
- Ancestry still has the A-OPPOSITION gaps and the five blocked packages.
- The kit START-HERE still omits `--db`. The published ZIPs are immutable; future kits are corrected in phase 2.

Phase 2, the original-perk tranche, proceeds on `m81-perk-tranche` from this baseline as a separate, unapproved candidate.
