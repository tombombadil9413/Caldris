# Finishing M8 · section log

Smallest section first; work stops after each section for the player.

## Section 1 · alchemy and workshops

No engine change. Evidence: `tests/test_m8_workshops.py`.

| Item | Result |
|---|---|
| Mana Elixir | made, paid and drunk end to end: 11 MP cost, 4d6 captured at its paid ceiling |
| Freeze Burst, Starfire Ampoule | thrown with their own range, radius, resistance and dice |
| Workshops | all 11 catalogue workshop types run a pinned recipe through a DM-introduced workshop and permit |
| Activated real-mode save | a workshop opens; the operator must have a sheet; work then stops at "insufficient usable ingredients" |
| Scrolls of Light, Gust and Alarm | still staged: **S1-01** below |

The ledger no longer records the workshop record as a block on recipes and formulas. It is a play-time restriction.

### Rulings (both approved 2026-12-24)

- **S1-01 · scroll inscription cost.** The scroll text says the creator pays and records the casting energy, but its
  amount is unauthored (`production_mana_cost_draft` is null). The spells for Light and Alarm are also unmapped, so
  those two scrolls wait for the spell section whatever the ruling. Gust is mapped in part.
- **S1-02 · supply in a real world.** Goods enter play only through starting gear, creature harvests and crafting.
  Every staged origin offers no starting gear, a canon NPC has no sheet, and no DM action creates stock. So nobody in an
  activated world can buy a weapon, armour, food or an ingredient. Trade itself works between sheets that own goods.

Full regression: 762 tests pass on Python 3.12 and 3.13.

## Shops (S1-02)

`npc_sheet` and `npc_stock` (DM only) and the player `market` view, in `engine/commerce.py`. No schema change.
Trade, offers, prices and workshops are the existing ones. Evidence: `RealModeShops` in `tests/test_m8_workshops.py`,
where a player buys ingredients from a canon NPC and forges a dagger at that NPC's workshop.

On a disposable activated copy of the private world (redacted counts): 170 of 170 NPCs accept a sheet, and 362 of 410
catalogue goods can be stocked. The rest are the 46 staged consumables and the two stored-mana doses, which must be made.

The scroll ruling (S1-01) is recorded. All three scrolls share one stored-spell mechanism and two need their spell
first, so they are built in the spell section.

## Section 2 · ancestries

All ten are selectable. Evidence: `tests/test_m8_ancestry_traits.py`.

| Trait | Consumer |
|---|---|
| Halfling small passage | removes a declared squeezing penalty when the body and gear fit |
| Elf twilight sight | removes a declared penalty for ordinary dim light within 30 m on a sight check |
| Human acclimation | +2 on one environmental check after a week's residence, once for each environment |
| Draconic scaled extremities | 1 HP less from incidental abrasion outside combat, never below zero |
| Riverborn breath control | doubles the DM's ordinary breath limit; the time is really spent |

Every check bonus of every ancestry is now also shown to count exactly once through the real check route.

### Interpretations for review

- **S2-01.** "At least a week" is one week of the installed calendar, or seven days where the world names no weekdays.
- **S2-04 (ruled 2026-12-24).** Ancestries now carry D&D-style bonuses; table in [DECISIONS](../../DECISIONS.md).
  Evidence: `Bonuses` in `tests/test_m8_ancestry_traits.py`. All ten are offered: on a disposable activated copy of the
  re-staged private world, 120 of 120 origin and ancestry pairs create a valid character.
- **S2-02.** "One ordinary environmental acclimation check" is read as once for each environment, not once in a lifetime.
- **S2-03.** The authored text gives no squeezing, dim-light or breath numbers, so the DM states them. None is invented.
- Attacks have no lighting term, so Twilight sight has nothing to remove there. The protocol tells the DM so.

Full regression: 780 tests pass on Python 3.12 and 3.13.
