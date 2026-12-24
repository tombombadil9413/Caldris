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

### Open for the player

- **S1-01 · scroll inscription cost.** The scroll text says the creator pays and records the casting energy, but its
  amount is unauthored (`production_mana_cost_draft` is null). The spells for Light and Alarm are also unmapped, so
  those two scrolls wait for the spell section whatever the ruling. Gust is mapped in part.
- **S1-02 · supply in a real world.** Goods enter play only through starting gear, creature harvests and crafting.
  Every staged origin offers no starting gear, a canon NPC has no sheet, and no DM action creates stock. So nobody in an
  activated world can buy a weapon, armour, food or an ingredient. Trade itself works between sheets that own goods.

Full regression: 762 tests pass on Python 3.12 and 3.13.
