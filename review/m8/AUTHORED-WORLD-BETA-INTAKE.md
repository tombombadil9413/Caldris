# Beta 0.1 authored-world verification intake

Use a private staging directory for the reviewed world, its launch request, and save archives. The public example and QA probe use a disposable synthetic edition. The supported staging flow validates and pins private content while the campaign stays inactive.

## Prepare the handoff

| Input | Evidence to include |
|---|---|
| Reviewed world edition | The source JSON and revision, reference-complete geography and calendar, authored dates and trigger policies, first playable quest, and the current editorial review records. |
| Catalogue and creator choices | Exact record IDs and versions for origins, selectable ancestry packages, starting spells and gear. List any perk, recipe, binding, or spell that an opening outcome requires, with its native acquisition path and the effect or prerequisite used. Check against the current readiness ledger. |
| Opening gameplay path | A legal starting draft, chosen quest entry and resolution, travel route, scheduled interruption, and at least one attainable local market or workshop action. Expected outcomes should identify what the player can see, what remains private, and the checkpoint to restore. |
| Staging receipts | Component validation, installed edition ID, manifest digest from the intended save, launch check, and verify output. Keep the trusted export receipt with the appropriate archive through the private transfer. |

The runtime tests confirm that an imported Dwarf can be created and played. On delivery `5316d0f`, `world-ready` nevertheless rejects its origin as an unmapped starting choice. Keep that result with the handoff. Using the older fixture ancestry would pass the check while failing to verify the chosen playable origin. Track the discrepancy under AW-01 in the independent gate report.

## Validate on the pinned engine

Use fresh file paths and the intended M8 catalogue checkpoint. See the M6.1 guide for imports, exact source pins, and guarded append. The opening-path QA script builds the synthetic control with all five published source archives.

```sh
python3.12 -B caldris.py world-check @private-reviewed-edition.json
python3.12 -B caldris.py --db private-staging.sqlite world-import @private-import-envelope.json
python3.12 -B caldris.py --db private-staging.sqlite dm-manifest '{"edition":1}'
python3.12 -B caldris.py --db private-staging.sqlite world-ready @private-launch.json
python3.12 -B caldris.py --db private-staging.sqlite verify
```

Replace edition 1 and file names with the reviewed handoff values. The launch request must bind the installed manifest and reviewed origin list. A staging import and launch check leave gameplay paused. Use an authorized playtest fixture to exercise the actual opening path once readiness and access are approved.

## Verify the opening path

1. Confirm the native starting draft and check the player's sheet for the selected ancestry and exact starting inventory.
2. Accept and develop the authored opening quest. Travel using an authored route and resolve one scheduled private interruption in the correct order.
3. Exercise a real required transaction in the world. Verify availability, payment or material consumption, elapsed time, and the committed receipt.
4. Resolve the quest and check the player journal against the released observations. Compare it with the trusted DM record separately.
5. Export, close, verify and restore the checkpoint using the trusted receipt. Replay a committed request and compare its original receipt, state and output count. Exercise a second fresh request after restoring.

[M6.1 authoring guide](../../authoring/m6/M6.1.md) · [Current readiness ledger](ledger.json) · [Independent gate report](parallel/INTEGRATION-INDEPENDENT-QA-AUTHORED-WORLD.md)
