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

## Section 3 · consumables

43 of the 46 staged consumables now execute. The three scrolls wait for the spell section, as ruled. Evidence:
`tests/test_m8_consumables.py`. No schema change and no new engine file.

| Group | How it works |
|---|---|
| States on the body | a timed effect the existing consumers read: sight penalties, held breath, falls, movement, attacks by sight, claimed check bonuses |
| Effects placed in the scene | a record fixed to that place with its own lifetime; a force barrier can be broken, a stone seal adds DR to a named object |
| Treatments | field clot, renewal salve and regrowth elixir act on a present patient and one recorded injury |
| The maker's record | a dose carries what its maker chose (venom family, sound, anchor, adaptation) or their INT + Alchemy |
| Uses the DM frames | `use_item` takes a DM-only `scene`; the item's authored conditions are confirmed word for word |

On a disposable activated copy of the private world, 405 of 410 catalogue goods can be stocked (362 before). The rest are
the three scrolls and the two stored-mana doses, which must be made.

### Interpretations for review

- **S3-01.** Cleanser is authored as instant with a limit of "1 minute". Read as: the +1 applies to the next Medicine check within one minute.
- **S3-02.** Field clot rolls its check before the minute's dressing, because a dying patient's window is shorter than a minute.
- **S3-03.** An invisible creature gives disadvantage to attacks declared as relying on sight, as Blur already does. No other combat bonus is inferred.
- **S3-04.** "Hostile action" ends shadow body on an attack, grapple, shove, disarm, attacking spell, thrown burst or breath weapon. The DM ends it for anything else.
- **S3-05.** Ward break uses the existing dispel contest, so a tie keeps the spell.
- **S3-06.** Venom veil's disadvantage lapses unused when the coating's own ten minutes would have ended.
- **S3-07.** Farstep cannot be used from a battle order or while held. The authored text covers neither case.
- **S3-08.** The verdant sight adaptation covers ordinary dim light and ordinary darkness, both within 30 m.

### Limits

- The engine has no map. Distances, who stands in smoke, wet ground, a clear landing point and similar facts are the DM's to state; the engine checks only the authored limits.
- Smoke, dimmed light, animal speech, underwater breathing, insect repelling, warmth and shelter are recorded, timed and shown, but have no automatic effect. The DM applies them.
- A character who trips on their own ice is reported prone without a stored condition, because that condition must name another creature as its source.
- These doses are taken by the user, except the three treatments. Giving a drink to someone else is still not supported.

Full regression: 801 tests pass on Python 3.12 and 3.13.

## Section 4 · creatures

47 of the 48 creatures with unfinished abilities now have every authored clause accounted for. The shade elemental's
"while incorporeal" stays out under approved decision A4. Evidence: `tests/test_m8_creature_scenes.py`. No schema change
and no new engine file. Every judgement is in [RULINGS-TO-REVIEW](RULINGS-TO-REVIEW.md).

| Group | Creatures | How it works |
|---|---|---|
| Breath and pressure areas | 3 dragons, abyssal leviathan | the DM declares who is exposed; own resistance roll, own dice, half on a success |
| Teleports | arcane elemental, astral colossus, folding hound, prism gecko | range, mana and the action are enforced |
| Charges and pack | boar, bison, stone ram, giant boar, wolf | terms on the ordinary attack; the run is checked against real battle movement |
| Concealment | shade fox, night court stag | the existing invisibility, ended by a hostile act |
| Effects in the scene | mist stag, moth swarm, mirror beast, mirror sphinx, frost hare | records fixed to the place with their own lifetime; illusions are never listed to the player |
| Senses | bat, wyrm, ray, shark, clockwork hound, owl, eagle, fox | locate a target inside the authored range, or help a check |
| Passage and carrying | rat, wraith, stone and frost elementals, thorn maw, mule, giant eagle | terms on battle movement; an authored pack capacity |
| Other | giant elk, world turtle, mercy serpent, lantern moth, flame elemental, paper familiar, salt horror | reach, exposed parts, held-back poison, light, fire, water |
| Already resolved | ember hound, thunderhawk | revision 2 (A5); the ledger now reports the revision that new spawns use |
| Left to the DM | horse, giant lizard | their text carries no number; `dm-creature` shows it |

`dm-creature` is a new DM query: one creature's authored text and every term the engine applies.
Declared targets of creature abilities must now be present, as spell targets already had to be.

### Limits

- The engine has no map, so the DM states distances, who is caught in a breath, adjacency and landing points.
- Mist, the moth veil and illusions are recorded and timed. They change no roll by themselves.
- Outside battle nothing counts metres, so passage costs and carrying apply only to battle movement.

Full regression: 826 tests pass on Python 3.12 and 3.13. On a disposable activated copy of the private world, all 100
creatures spawn and can be read with `dm-creature`, and the save validates.

## Section 5 · perks

All 150 perks are executable and purchasable; none is partial, pending or locked. Evidence:
`tests/test_m8_perk_techniques.py`, and `test_m8_perks.py` buys every perk through its real prerequisites.

| Group | How it works |
|---|---|
| Reactions, attacks, shields, grapples | extra terms on the ordinary attack, cast, move and maneuver; new maneuvers `shield_bash` and `crush` |
| Orders and rally | `command_allies`, `rally`; the bonus is a stored effect that ends when used or at the turn's end |
| Stealth | `vanish` |
| Overcast | works on every catalogue spell of tier I or higher that rolls damage, healing or absorption |
| Extended work | `undertake`, sized by the DM, kept between sittings |
| Prepared or once-only social perks | `prepare_perk`, then a named subject on the check |
| Study, research, crafting, rituals | rates and check bonuses on the existing activities |

`engine/techniques.py` is new, so the build label is now `6.0-master-M8.5`. The database schema is unchanged (11) and
M8.4 saves still open. Judgements are S5-01 to S5-21 in [RULINGS-TO-REVIEW](RULINGS-TO-REVIEW.md); S5-15 changes
ordinary spell research and deserves a look.

Full regression: 857 tests pass on Python 3.12 and 3.13.

## Section 6 · enchantments

All 100 enchantments have their effect and all 100 binding techniques can be worked. Evidence: `tests/test_m8_enchanting.py`
uses each new effect through a real save and works every technique from its own bill to a bound item.

| Group | Rows | How it works |
|---|---|---|
| Check bonuses | 15 | claimed on the check, through the shared trait resolver |
| Applied by the engine | 7 | Darkglass, Ghost Edge, Unyielding Shield, Fallcatch, Thermal Shunt, the two spatial containers |
| No number of their own | 30 | `use_binding` checks conditions, time and charges, and returns the authored text |
| On the wearer or another creature | 12 | timed effects, healing, a cone, a dispel |
| Fixed in a place | 14 | recorded like a placed potion, with their own lifetime |
| Special | 4 | stasis, linked gates, reinforcement, tempering |
| Mapped earlier | 18 | unchanged, now with a working technique |

`engine/enchanting.py` is new (build label unchanged). The old gated scope candidates in `bindings.py` are gone, replaced by
the working versions. Judgements are S6-01 to S6-19 in [RULINGS-TO-REVIEW](RULINGS-TO-REVIEW.md).

Full regression: 876 tests pass on Python 3.12 and 3.13.

## Section 7 · spells and scrolls

All 320 catalogue spells are executable, and so are the last three consumables, the scrolls of Light, Gust and Alarm, with
their formulas. Evidence: `tests/test_m8_workings.py` casts every new spell at Learned, Refined and Mastered through a real
save, and checks each number against the authored row.

| Group | Rows | How it works |
|---|---|---|
| Scene spells | 175 | `cast` or `ritual` with a `scene` the DM declares; `engine/workings.py` holds the reviewed table |
| Damaging areas | 6 | the existing area and zone rules, with split damage, push and prone |
| First bolts and Mend | 8 | worked before; now tested one by one |
| Scrolls | 3 | the maker must know the spell and pays its mana once; the scroll is read once, for free |

Each scene spell is pinned to its exact authored text, so a changed row is refused. The save check recomputes every number a
working left behind. A refusal now lists the exact `scene` terms and conditions a spell needs. Judgements are S7-01 to S7-24 in
[RULINGS-TO-REVIEW](RULINGS-TO-REVIEW.md).

Full regression: 923 tests pass on Python 3.12 and 3.13.

## Section 8 · the last partial rules

Every catalogue row was already usable; this section closed the parts of rows that were not. Evidence: `tests/test_m8_facets.py`.

- **Now in the engine:** giving a dose to someone else (76 consumables), three potions that also treat injuries, Brace and Take
  Cover, melee reach, detection and ritual foci, a second target for Courage and Misdirection, moving four mastered zones, and
  counterspells against area and group casts.
- **Left to the DM by design:** what a spell does to scenery, and what an ordinary tool is good for. The ledger lists these as
  `dm_frames`, apart from `blocked`.
- **Waiting for your decision:** the shade's incorporeal state, Shield Wall, and gear made from other materials.
- **Limits written in the rules, not gaps:** dispels do not undo permanent changes, Greater Mend does not cure a catastrophic
  injury, and Animal Vigor works on ordinary animals only.

Judgements are S8-02 to S8-10 in [RULINGS-TO-REVIEW](RULINGS-TO-REVIEW.md).

Full regression: 934 tests pass on Python 3.12 and 3.13.

## Balance matrix

[BALANCE.md](BALANCE.md): 9,600 seeded fights through the real engine, exact spell, check and crafting tables, and ten exploit
attempts. No number was changed. Two suggestions are in RULINGS-TO-REVIEW as B-1 and B-4.

## Packaging and gate

Host candidate 7 and its trial are in [launch-4](../beta/launch-4/REPORT.md). The gate document is [M8-REVIEW](../../M8-REVIEW.md).
