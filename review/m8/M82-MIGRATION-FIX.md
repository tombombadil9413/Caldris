# M8.2 migration fix · issue #18 (corrected verification candidate)

This is an unapproved candidate for ChatGPT's review. It is not merged, not self-approved, and starts no campaign. #18 stays open until it is independently confirmed and a promotion is authorized.

- **Spec:** `spec/NEXT_CLAUDE_M82_MIGRATION_FIX.md` at `4d02865`.
- **Production preserved:** `786b15d1f3ca74e0f6c4f4afc5818d321af5309e`, unchanged.

## Pins

| | Commit | Build · schema | Runtime fingerprint |
|---|---|---|---|
| Previous candidate | runtime `61786cfa73cf1b60d07cbdc26900645f0995a245` | 6.0-master-M8.2 · 9 | `26a3cca4…06e3` · 45 |
| **Corrected candidate** | runtime **`e7ab3f82e5d49104328da0649364ab31d29b3328`**, followed by the docs/evidence commit | 6.0-master-M8.2 · 9 | **`304b1fb658d9ec2f419bba9d4e623d6830fcb2bf8a8ae5deef8d6f3db6d681b8`** · 45 |

## Cause and fix

**Cause.** `limited.upgrade` marks an encounter that is active in the old save as `defeats=0`, meaning its history is incomplete. `limited.end_encounter` deleted the encounter's uses and defeat rows but left `defeats=0`. The audit requires `defeats=1` outside an active encounter. So once the inherited encounter genuinely closed, `validate` and `export` refused with `incomplete defeat history outside its encounter`.

**Fix.** It is in `engine/limited.py` only. `end_encounter` now also sets `defeats=1`. It is reached only when the guard actually falls:
- the `encounter active=false` op on an active guard;
- `end_battle` without `encounter_continues`.

Re-declaring an active encounter, `end_battle` with `encounter_continues`, and restarting combat never reach it. The inherited flag holds through them, so Relentless Assault stays refused for the rest of that encounter.

**What is unchanged:**
- the audit;
- the schema, which needs no change;
- the rules;
- the Relentless refusal;
- reader rejection;
- every existing published save.

No defeat history is invented. The closed state is simply complete because no encounter is open.

## Changed files

**Runtime commit `e7ab3f8`:**
- `engine/limited.py`: 1 statement plus docstrings.
- `tests/test_m82_limited_use.py`: the `Inherited` class, 3 tests.
- `tests/m82_inherited.py`: new; builds the inputs.

**Docs/evidence commit:**
- `review/m8/migration-fix/`: `reproduce.py`, `build_kit.py`, `KIT-START-HERE.md`, `evidence/`;
- this report;
- pointers in `M82-LIMITED-USE.md` and `STATUS.md`;
- `summary.json` (pins and hashes only; `ledger.json` is byte-identical).

## Inputs (no hand-edited database)

The original M8.1 reader produced the inputs, from the frozen M8.1 perk-tranche kit (`28d1ae7a…`, runtime `994719b`):
1. it verified-restored the trusted seed `057a7600574e3eb72029e47f126c33708080db9d4d64c4f2d955fe64ab4851e8`;
2. it committed real guarded `host.turn` requests;
3. it exported each result.

| Input | M8.1 steps | Revision | Restored under M8.2 `[encounter, battle, defeats]` |
|---|---|---|---|
| active guard | `encounter active=true` | 20 | `[1,0,0]` |
| managed battle | that, then `start_battle hero+courier` (initiative faces 20, 1) | 21 | `[1,1,0]` |

The M8.2 reader verified-restores each one; the restore upgrades it to schema 9.

## Reproduction (`review/m8/migration-fix/reproduce.py`, Python 3.13.18)

| Path | Before: `4d02865` (runtime `61786cf`) | After: `e7ab3f8` |
|---|---|---|
| active: `encounter active=false` | the close commits; serial stays `[1,0,0]`; validate and export are **refused** | serial `[1,0,1]`; validate and export OK |
| battle: `end_battle` truce | the close commits; `[1,1,0]`; **refused** | `[1,1,1]`; OK |
| continued: end (continue), restart, end (continue), `encounter active=false` | `[1,2,0]`; **refused** | `[1,2,1]`; OK |

After the fix, every path also passes:
- a verified re-restore;
- an exact retry of the closing request, which returns `retry=true` with the same receipt and no new revision;
- the next encounter, at `[2,…,1]` with validate OK.

The evidence is `evidence/reproduction-before.json` and `evidence/reproduction-after.json`.

Archive digests differ from those cited in #18 because exports are not byte-deterministic (save id and archive times). The restored state is what is compared.

## Regression

**`Inherited` tests.** All three fail with the fix removed, which was checked by temporarily reverting the one statement, and pass with it:
1. **Active guard:** re-declaration doesn't reset it; a battle inside it keeps it; the Relentless refusal holds; `end_battle` with continue still leaves `defeats=0`; then the close.
2. **Managed battle:** the Relentless refusal holds; then `end_battle` without continue drops the guard.
3. **Continued:** continue, restart (`[1,2,0]`), refusal, then export and verified restore mid-encounter (refusal still holds); then continue again and an explicit close.

**After every close:**
- `defeats=1`, with no encounter, turn or round uses and no defeat rows;
- validate and export pass;
- a verified re-restore preserves the serial;
- an exact `host.turn` retry gives the same receipt and the same revision.

**The next new encounter:**
- `defeats=1`;
- a Relentless kill records the native defeat `(encounter, courier)`, spends the round use `B{n}:R1` and recovers 3 SP;
- validate and export pass.

The Relentless holder is a labelled fixture placement through the native save validator, as in the existing consumer tests: STR 5, the chain, a greatsword, and the courier at 5 HP. It writes no limited-use row.

**Full suites at `e7ab3f8`, clean checkout:**
- **3.12.3:** 480 OK (477 + 3), 0 warnings.
- **3.13.18:** 480 OK, 50 `ResourceWarning` lines. These are unclosed test-harness connections at GC; none come from the new tests, and the `61786cf` run had 52.

Logs: `evidence/full-py312.txt` and `evidence/full-py313.txt`.

**Still passing:**
- the native ordinary lifecycle, Second Wind and Quick Draw;
- the #17 controls (`test_m8_ancestry_runtime`, 11 tests);
- the frozen-seed upgrade test;
- the old-reader rejection;
- `gen_production --check`, which exits 0.

## Kit

`evidence/Caldris-M82-Migration-Fix.zip`, SHA-256 **`50ccc7b15b9af937c21ad9abf34cd2dd32d0e2bd9e645f0f754a6faa7e4699d9`**.

**Contents:**
- both reader-built inputs, with their receipts;
- the construction module;
- the M8.2 reader, which matches `e7ab3f8` byte for byte;
- `SOURCE.json`.

`build_kit.py verify` runs all three closure paths with the bundled reader and declared dice, with `--db` on every CLI call. Each path runs the close, verify, export, re-restore, exact retry and the next-encounter Relentless defeat. With `--m81-kit`, it rebuilds both inputs from the M8.1 kit and checks that they restore to the same build, revision and serial.

**Verification results:**
- 3.12.3 passed (`kit-py312.json`).
- 3.13.18 passed with the rebuild (`kit-py313.json`).

The original kit `56c18e37…` and its evidence in `review/m8/limited-use/` are untouched.

## Not done

- There is no coverage claim beyond the three inherited paths above.
- No ruling, perk tranche, promotion or M9/M10/M11 activity.
- #18 is not closed.
