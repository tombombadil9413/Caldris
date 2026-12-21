# M8.2 limited-use verification fixture

This is a developer candidate for review. It is not an alpha and adds no new world. Before running the bundled reader, check the outer ZIP against its separately supplied SHA-256.

The fixture starts from the native Alder Relay seed in the published M8.1 perk-tranche kit (`Caldris-M81-Perk-Tranche.zip`, SHA-256 `28d1ae7a…e9db`). That M8.1 save was restored under M8.2, upgraded to schema 9 with an empty perk-use history, and exported unchanged in play state. No perk, encounter or use is preinstalled.

Every CLI call names the database explicitly with `--db`.

```sh
python3.12 -B reader/caldris.py verify-restore M82-limited-seed.zip slot <seed sha256 from M82-limited-seed.receipt.json>
python3.12 -B reader/caldris.py --db slot/state.sqlite verify
python3.12 -B reader/caldris.py --db slot/state.sqlite look '{"viewer":"hero"}'
```

Use the latest native guard and a unique turn ID for each action.

1. **Purchases.** Buy `perk.vit.second_wind@1`, `perk.agi.quick_draw@1` and `perk.agi.precision_strike@1`. Precision Strike was locked in M8.1 behind the pending Quick Draw.
2. **No scope.** Send `{"op":"use_perk","actor":"hero","perk":{"id":"perk.vit.second_wind","version":1},"public":true}` with no encounter active. It is refused with `no current encounter scope`.
3. **Once per encounter.** Declare `encounter` active for `hero`, spend 4 SP, then use Second Wind. It recovers 4 SP. A second use is refused, and the sheet's `limited_uses` shows the use as spent.
4. **Save and replay.** Export, then verified-restore into a fresh slot. Resend the exact Second Wind request: it returns the identical receipt. A new Second Wind request is still refused.
5. **New encounter.** End the encounter and declare a new one. Second Wind is available again.

To run these steps unattended, use `review/m8/limited-use/build_kit.py verify`. `SOURCE.json` records the M8.1 reader's explicit refusals of this archive and of a schema 9 file.
