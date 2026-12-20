# Unsupported and limited mechanics

Honest limits of the Proving Grounds slice on the **M4.1 engine** (build `6.0-master-M4.1`, schema 5). Each item says what happens if the DM tries it and what to do instead. "Harness" means the `pg.py` layer in this bundle, not the engine.

## Engine premise

The request referred to an "M6.0 engine". The repository contains M0–M4.1 only; M5 (economy, social) and M6 (world, narrative, geography) are not implemented. This slice therefore runs on M4.1 and shows exactly where M5/M6 would be needed. Nothing in `engine/` or `caldris.py` is modified (verified by `tests/test_proving_grounds.py::test_engine_unchanged_since_m4_1`). The engine permits play only in its `synthetic` mode, which is what makes this state disposable. There is no campaign activation path and none is added.

## Not available in the engine

| Area | Limit | DM action |
|---|---|---|
| Spells | 8 catalogue spells have executable programs (single living target). The other 312 are authored records with no mapping; casting one fails **before** payment. No area, multi-target, summoning, utility or detection effects. | Narrate non-mechanical magic as flavor, or `check`. |
| Spell learning | `study_spell` and `research` exist in the engine but are untested here. | Do not promise new spells; `note "HOUSE:"` any ruling. |
| Perks | The 150-perk catalogue is review-only and cannot be bought. Three test perks (`pg.perk.hardy`, `attuned`, `light_foot`) exist so `buy_perk` can be exercised; they are not campaign content. | |
| Commerce | Material lots only (80 materials). No weapons, armor, potions or services for sale. No haggling, price variation, taxes or market refresh (decision D12 is open). Selling to NPCs is untested. | A `check` may flavor haggling; price stays at list. |
| Production | Crafting, alchemy, enchanting, binding, scrolls and consumables are not imported into this slice. | |
| NPC behavior | NPCs and foes never act, move or decide on their own. The DM plays every turn in combat. | |
| World simulation | Scheduled events are timed notices and player decisions only. They apply no mechanical effect. No faction simulation, rumor spread, market or weather. | Apply consequences with `act` when `notices`/`dm_fired` arrive; use `note`. |
| Reputation, factions, quests, knowledge | Authored as reference records. The engine does not track standing, quest stage or who-knows-what (M5/M6). | Track in `note`. |
| Locations of actors | The engine has **no operation that changes an actor's place**. | Harness shim, below. |
| Stealth, detection, light, weather, hazards, mounts, vehicles | None. | `check` or fiction. |
| Injury detail | Wound classes, 18-second death window, stabilization and Mend follow ruling D02. Authored bleed intervals and simultaneous catastrophic injuries are open. Shield techniques, reload timing and overlapping movement penalties are open (D07). | |
| Capacity and enchantment overload | D09/D10 open. | |
| New actors in play | Possible only through the two-step draft/confirm creation flow with origin-restricted gear and spells. Too costly for live play. | Reuse the four foes; resolve minor opposition with `check`. |
| Choices to decisions | The answer to a scheduled decision is stored only in the transaction log. | `note` it. |

## Harness behaviors that are not engine rules

| Behavior | Detail |
|---|---|
| Travel | `travel` is a harness command. It uses the engine's route preview for the distance, **advances the engine clock** at a house speed of 0.9 s/m on foot (0.45 s/m by cart), then records arrival through the engine's `enter` operation and **edits the PC's `place` field directly** because no engine operation exists. The edit is written inside one transaction with the same revision and log bookkeeping as the engine, so exports verify and restore. Only the PC moves. NPCs stay at their home place. Retries are safe. |
| Interrupted journeys | A scheduled decision stops travel on the spot. Progress is stored as a private journal record. `travel` with no arguments continues after the decision is answered. |
| Macros | `{"x":...}` actions expand to the exact engine action. The expanded action is what the engine logs and audits. Defaults are house choices: the target's primary armor DR is used as typed DR for physical and spell damage; weapon "penetration-N" properties set penetration; `injury_dc` 15; wound class `acute`; lethal. Override with `dr`, `pen`, `dc`, `lethal`, `wound`. Whether magical damage should ignore armor DR is not settled by the rules (D08 is silent): the default is a playtest choice. |
| Clock labels | Engine second 0 is 06:00 on day 1 of Greenmonth; months are treated as 30 days. This is presentation only. |
| Diagnostics | `diagnostics.jsonl` is a harness file beside the save, not part of the engine's portable save. The harness copies it next to each `save` and `resume` takes it back. |
| Replay detection | The harness stores a digest of each compact request in the diagnostics log. If that log is lost, a replayed ID returns the engine's stored result without a request comparison. |
