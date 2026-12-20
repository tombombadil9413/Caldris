# M8.1 item-consumer verification fixture

Check the outer ZIP against its separately supplied SHA-256 before running the bundled reader. This native synthetic fixture reuses the Alder Relay verification seed. All lesson gear is prebound. No binding technique, private campaign or new world is included.

```sh
python3.12 -B reader/caldris.py verify-restore M81-item-seed.zip item-slot @M81-item-seed.receipt.json
python3.12 -B item-slot/caldris.py verify
python3.12 -B item-slot/caldris.py look '{"viewer":"hero"}'
```

Use the latest native guard and a unique turn ID for each new action. Reuse the exact request after export and restore to check retry. Keep raw action requests, receipt details and undisclosed context in the DM view.

1. Initial item charges are zero. Advance to 86,400 seconds, resolving the existing relay inspection barrier before more time passes. This earns the band three charges and ward one charge.
2. Open a synthetic encounter, then resolve `item-wight`'s pinned `fear` ability against `hero` at visible distance 5 m in a DM-adjudicated turn. Compare control and claimed checks. The Steady Heart claim belongs in `resistance.trait_scopes` with lot `item-consumer-hero`, source `enchant.steady_heart@1`, and purpose `resist_supernatural_fear`. Expect a +2 modifier change. Ordinary fear and player-directed claims do not qualify.
3. Declare one Deflection Band reaction on a physical attack against `courier`. Set `reaction_item` to a lot of `item-consumer-courier` with binding `enchant.deflection_band@1`. Verify +2 physical Defense and one charge spent even if the attack misses.
4. Apply a synthetic lethal injury to `keeper`, with instantaneous-death/overkill terms omitted. Ward of the Last Breath on `item-consumer-keeper` spends one charge and the result is stable at zero HP with no survival timer. Export, restore in a new slot and retry the same event. Verify the receipt is identical and neither charge is spent twice.

The artifact is a local developer candidate. Thermal Shunt and binding acquisition stay staged.
