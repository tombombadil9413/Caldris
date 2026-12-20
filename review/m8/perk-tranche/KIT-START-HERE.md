# M8.1 perk-tranche verification fixture

This is a developer candidate for review. It is not an alpha, and it adds no new world. Check the outer ZIP against its separately supplied SHA-256 before running the bundled reader.

The fixture is the native Alder Relay seed from the published M8.1 item-consumer kit (`Caldris-M81-Item-Consumers.zip`, SHA-256 `2ef69437…2c35`). It adds three native changes:

- `hero` reaches level 7 through `award_xp`.
- `hero` raises AGI and VIT by 3 points each through `raise_attribute`.
- `hero` gets a shortbow and six arrows, then stows the dagger and readies the bow in both hands with native `move_item` turns.

No tranche perk is preinstalled. Buy each one yourself through the native purchase path.

Each CLI call names the database explicitly with `--db`. Alternatively, run from inside the restored slot.

```sh
python3.12 -B reader/caldris.py verify-restore M81-perk-seed.zip perk-slot <seed sha256 from M81-perk-seed.receipt.json>
python3.12 -B reader/caldris.py --db perk-slot/state.sqlite verify
python3.12 -B reader/caldris.py --db perk-slot/state.sqlite look '{"viewer":"hero"}'
```

Use the latest native guard and a unique turn ID for each new action.

1. **Purchase refusals.** Buying `perk.str.heavy_hitter@1` is refused because the natural STR 1 minimum is unmet. Buying `perk.agi.dual_weapon_expert@1` is refused because it is locked behind `perk.agi.quick_draw`, which is still pending.
2. **Control shot.** `hero` makes a shortbow attack on `courier` at 20 m with partial cover. The attack DC includes +2 for cover.
3. **Legal purchases.** Buy `perk.vit.deep_reserves`, `perk.vit.efficient_exertion`, `perk.agi.marksmans_eye` and `perk.agi.deadeye`, in that order.
4. **Deadeye.** Repeat the shot as a new turn. The DC is now 2 lower: partial cover's bonus is gone. This holds whatever the die shows.
5. **Efficient Exertion.** First advance to 120 s, settling the seed's existing relay milestone at 60 s as in the item-consumer kit; otherwise the rest stops at that barrier. Then spend 3 SP and rest safely for 300 s. SP is back to its maximum.
6. **Export and retry.** Export, verified-restore into a fresh slot, then resend the exact Deadeye request. The response is a retry with the identical receipt.

`review/m8/perk-tranche/build_kit.py verify` runs these steps unattended.
