# M8.1 consolidation · the shared production baseline

2026-12-20 · Claude Code, executing spec/NEXT_CLAUDE_M81_CONSOLIDATION.md (85af2fc) under the player's approval in DECISIONS.md, "M8.1 — bounded consolidation approval and sequential development" (22b9200). This baseline is not M8 acceptance, formal M9/M10, M11, or campaign activation.

## 1. Promotion

| Item | Value |
|---|---|
| Prior production | `fbe67448a782baf2eb52989e0cd785230fa38815`, plus approval and assignment docs `22b9200`, `85af2fc` |
| Approved candidate | `710220324f0fe82dc4937451566adf61d05d7c84`, containing ancestry `3a47dca` and enchantments `d34844d` |
| Production merge | `f66a656c55143370c2f9391fd272bd56e335910f`, a non-fast-forward merge with parents `85af2fc` and `7102203`; no conflicts |
| Difference from the candidate | `DECISIONS.md` and `spec/NEXT_CLAUDE_M81_CONSOLIDATION.md` only. These are documentation; neither is a fingerprinted member. |
| Runtime identity | Build `6.0-master-M8.1`, schema 8, fingerprint `adf7f4f866c787edb56220f5448ab7b52c39164248c2a20b9188b5f71b247d91`, 43 members. Matches the approved value. See [runtime-identity.json](m81/runtime-identity.json), from a native export of a fresh synthetic database at the merge. |

No unreviewed branch tip was merged, and no mechanic was changed. Nothing was force-pushed or deleted. The published verification ZIP, alpha archives and PG archives were not touched.

The commit that contains this report changes only review tooling and documents:
- `review/m8/ledger.py`
- `ledger.json`
- `summary.json`
- `STATUS.md`
- `INTEGRATION-CANDIDATE.md`
- `M8D-SHARED-CONTRACT.md`
- this report and `m81/`

## 2. Evidence

**Reused, on the exact approved runtime `7102203`:**
- Claude: full suite, 420 OK on CPython 3.12.3 and 420 OK on 3.13.18 (developer evidence).
- Codex: 124 focused tests OK per interpreter, plus the packaged-kit checks, Merewick A0.1 save migration, M7.2 control and QA-006/007 replay ([M81-CANDIDATE-VERIFICATION.md](https://github.com/tombombadil9413/Caldris/blob/fa6000a305b36d8bdee07c7a4b6e5cef8ed4a61b/review/m9-preparation/M81-CANDIDATE-VERIFICATION.md)).
- ChatGPT: 53/53 named assertions on the trusted uploaded kit ([CHATGPT-HOST-QA-M81-01.md](https://github.com/tombombadil9413/Caldris/blob/1877d928004719fe1a103d5e02d4269085b11b3d/review/m9-preparation/CHATGPT-HOST-QA-M81-01.md)).

**Post-merge targeted check, on production `f66a656`.** The full suite was not rerun, because the runtime is byte-identical.

```sh
PYTHONPATH=tests python3.12 -B -m unittest -v test_m8_ancestry_runtime test_m8_ancestry test_m8_integration \
  test_m8_creatures test_m8_enchantments test_m8d_replay test_m8_portable test_m8_production test_m8_qa test_m7
# the same with python3.13
```

| Interpreter | Result | Warnings |
|---|---|---|
| CPython 3.12.3 | 124 OK (41.3 s) | none |
| CPython 3.13.18 | 124 OK (39.7 s) | 14 ResourceWarnings (unclosed SQLite connections in tests; a test-hygiene item) |

Outputs: [focused-py312.txt](m81/focused-py312.txt) · [focused-py313.txt](m81/focused-py313.txt).

These checks cover:
- native audit;
- legal ancestry creation and R-M8-11;
- combined trait use;
- bound gear, the terminal state and exact retry;
- the frozen M8.0 seed migration, with the active-encounter, partial-shape and current-build controls failing closed;
- exact replay;
- QA-006 (`test_qa006_thrown_melee_weapons_keep_melee_damage`) and QA-007 (`test_qa007_a_weaker_dose_never_displaces_a_stronger_active_one`, `test_resistance_ward_stride_and_no_stacking`);
- DM creature operations, finite harvest, nonliving recovery refusal, encounter continuity, venom and fractional movement.

`review/m8/gen_production.py --check` exits 0.

## 3. Readiness (regenerated ledger)

`review/m8/ledger.py` remains the reproducible source of truth: it restores the pinned M7.2 checkpoint and classifies every content row. The original catalogue and source pins are unchanged (1,426 records, 1,420 identities).

**Tooling gap closed without runtime changes.** The ledger used to show ancestries and enchantments as "staged: family triage pending". It now classifies them from `engine/ancestry.py` and `engine/bindings.py`, crediting only rows whose pinned source digest matches. It also adds three fields:

| Field | Values |
|---|---|
| `executable` | whether a native program consumes the row |
| `acquisition` | `creator`, or `none` |
| `evidence` | `native`, or `synthetic prebound` |

| Family | Counts |
|---|---|
| Ancestry (10) | **5 creator-selectable.** Beastkin is `tested`. Dwarf, Fae-blooded, Orc and Mixed heritage are `partial`: their resistance scopes run in a DM-adjudicated resistance check, but engine-generated opposition does not consult them (`A-OPPOSITION`, 6 traits); mixed heritage inherits its selected package's gaps. **5 `blocked`:** draconic `scaled-extremities`, elf `twilight-sight`, halfling `small-passage`, human `acclimation` and riverborn `breath-control` (`A-TRAIT`). |
| Enchantment (100) | **10 executable on synthetic prebound gear** (4 `tested` and 6 `mapped`; see the tooling note below). None is acquirable (`B-ACQUIRE`). **90 `staged`**, Steady Heart among them: its hook (a) is present but its consumer is unwired (`E-HOOK-A`). |
| Binding technique (100) | All `staged`, none acquirable. |
| Perk (150) | 43 mechanically complete: 41 purchasable when eligible (`tested`) and 2 `locked` by prerequisites. 12 `partial`, 74 `pending`, 21 `blocked`. |
| Spell (320) | 8 `ready`, 59 `tested`, 253 `staged` |
| Creature (100) | 100 `tested` (sheets), with the per-entry blocked facets listed |
| Equipment and materials (336) | 336 `tested` (profiles) |
| Recipe (150) | 150 `tested` |
| Alchemical formula (80) | 75 `tested`, 5 `staged` |
| Consumable (80) | 26 `tested`, 54 `staged` |

**Tooling note.** "Tested" requires a test that names the full entry id literally. Codex's enchantment tests exercise all ten mapped effects through short keys (`"ember_edge"`) and a table assertion (`test_m8_enchantments.py`, line 80). So consecrated, ember, force, piercing, thunder and winter read as `mapped` although they are exercised. I left the tests unchanged (Codex's module) and did not relax the ledger rule.

## 4. Issue dispositions

| Issue | Disposition |
|---|---|
| #15 QA-006, thrown melee modifier | Close: verified fixed at production `f66a656` (`test_qa006…` on both interpreters; Codex's independent replay matched the 5-damage melee baseline). |
| #16 QA-007, a weaker dose replacing a stronger one | Close: verified fixed at production `f66a656` (`test_qa007…` on both interpreters; Codex's replay showed powers 2 → 1 → 0 and 5 → 2 → 0 with separate expiry). |
| #17 M8.0 seed rejected after C3b | Close for the demonstrated out-of-encounter migration only. Retained limitation: early M8.0 creature records inside an active encounter guard or battle fail closed and need adjudication. That migration is not supported. |

No other issue or ruling was closed.

## 5. Outstanding limitations

- Five blocked ancestry packages.
- Engine-generated opposition consumers for ancestry resistance scopes.
- The Steady Heart item-scope consumer.
- 90 staged enchantment effects, and all 100 binding techniques staged. No catalogue binding acquisition exists.
- No fixed facilities. Their layout revision was not part of M8.1 (see M8D-SHARED-CONTRACT.md v2).
- Reservoir policy is pending under Q-M8D-01/02, and facility access under Q-M8D-03.
- The non-venom turn-rider timing reading is pending under Q-M8-12.
- Historical active-encounter M8.0 migration is unsupported.
- Duplicate ancestry tables: `authoring/ancestry_program.py` and `engine/ancestry.py`, guarded by an equality test. One source of truth is recommended as a separately assigned change.
- Startup documentation: the published independent kit's START-HERE omits `--db`. Production README.md and dm/PROTOCOL.md already use the explicit form after `verify-restore`, `python slot/caldris.py --db slot/state.sqlite look '{"viewer":"pc"}'`, or a run from inside the restored slot. The published kit is immutable; a corrected kit belongs to its next build.

## 6. The baseline from here

Future Claude and Codex tasks start from this production baseline (`m8-catalogues` at the head that contains this report) and use the shared-interface contract as amended in v2. Assignments are sequential, one developer at a time, issued by ChatGPT after reviewing the delivered work.

The historical branches stay as they are, and their integrated commits are already incorporated: they are not future cherry-pick work. These branches are:
- `m8-ancestry`
- `m8-enchantments`
- `m8-integration-candidate`
- `m9-qa-preparation`
- `codex/m8-alpha-verification`

This assignment started no new perk, spell or facility tranche, no alpha, and no new reservoir or rider decision.
