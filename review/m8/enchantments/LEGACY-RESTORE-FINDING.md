# Published M8.0 synthetic seed fails the current reader

The trusted M8.0 synthetic archive published on `m9-qa-preparation@80fdd4e` has two creature records with the earlier shape. Both lack `creature.spent` and `creature.burned`. C3b commit `3a0e9bb` made the two fields required under the same advertised build. The current reader verifies the digest and manifest and then rejects the actor document inside `portable.validate → characters.validate_saved_characters → creatures.validate → fields`. The archive is valid under its original reader. This is a compatibility regression before the M8D candidate is applied.

| Reader | Trusted restore result |
|---|---|
| Original M8.0 host fixture runtime `1d2f4ec`, Python 3.12 | Pass |
| Last C3a parent `665ea04`, Python 3.12 | Pass |
| First C3b revision `3a0e9bb`, Python 3.12 | Fails with “missing or unexpected fields” |
| Shared production `e043ad4`, Python 3.12 | Same failure without candidate patches |
| Detached M8D plus ancestry replay on `e043ad4`, Python 3.12 and 3.13 | Same failure |
| Detached M8D plus ancestry replay using committed M7.2 staging archive and receipt, Python 3.12 | Pass |

## Reproduction

Use a fresh destination each time. Run directly with trusted checked-out code. This procedure reads the frozen QA archive without changing it or executing the bundled runtime.

```sh
fixture=review/m9-preparation/host-fixture-1d2f4ec/host_fixture-0/M8-synthetic-seed
git show "80fdd4e:$fixture.zip" > "$scratch/seed.zip"
git show "80fdd4e:$fixture.receipt.json" > "$scratch/seed.receipt.json"
git worktree add --detach "$scratch/original" 1d2f4ec
git worktree add --detach "$scratch/production" e043ad4
python3.12 -B "$scratch/original/caldris.py" verify-restore "$scratch/seed.zip" "$scratch/original-slot" "@$scratch/seed.receipt.json"
python3.12 -B "$scratch/production/caldris.py" verify-restore "$scratch/seed.zip" "$scratch/production-slot" "@$scratch/seed.receipt.json"
```

The frozen seed SHA-256 is `56073561da56bf72e9e6fd424699cb992122f35caca80e6be847f67ef1e455d9`. Verified archive bytes remain separate from runtime compatibility.

## Shared-owner recommendation

Claude owns the creature schema and portable layout. Preserve an old-build reader and use an explicitly versioned migration to a new layout. Validate source history and initialize `spent=[]` and `burned=false` only where the old runtime could not have generated either behavior or where the migration can establish a safe state. Active encounters, pending old timers and unidentified nonliving zero-HP states need explicit review or fail-closed handling. Never turn a wreck into an active body or clear an already-spent opportunity from a newer save. Keep original archive and receipt unchanged and strict validation for incoming records of the new build.

Add the exact frozen seed as a trusted restore test and a current-reader upgrade test. Add controls for preserved old receipts and actor state, malicious or malformed new fields, ambiguous active encounters and untyped zero-HP records. Verify an ordinary turn from the migrated synthetic seed and verify old/new portable layout identities, compensation/duplication boundaries and secret-state projection.
