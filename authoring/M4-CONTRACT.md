# M4 item and production contracts

Dispatch each operation inside the existing idempotent transaction envelope. Item actions carry actor, op and public. Use an individual inventory lot ID for handling or an immutable content ID/version for catalogue identity. The inventory view supplies both. Creation-era lots default to their content ID and the carried location. A partial move needs a new lot ID. Moving or transferring an enchanted or damaged individual preserves its properties. Remote stores are addressed by category and current place ID, for example warehouse/fixture.place. An authored container has integer mass_g and volume_ml limits plus a spatial boolean. An item needs a measured exterior volume_ml to enter it.

A DM imports the intact draft with `python caldris.py --db stage.sqlite import-equipment review/Caldris-Equipment-Materials-v0.1.zip`. The embedded profile retains original material units, rarity, nullable minimum Strength/durability, reach versus range, and ammunition IDs. Each item lot has a quality. Its condition is stored in hundredths of a durability point. A wear event supplies the approved category and points. Threshold notifications are returned with the committed event.

## Production example

The following optional production object extends a normal pinned recipe. Inputs and outputs contain entry/count pairs; work_seconds, skill and facility remain on the recipe itself. This example is synthetic.

```json
{"type":"alchemy","tier":0,"attribute":"INT","base_dc":5,"quality_limit":"fine","mp":0,"severe":"lose_inputs","exceptional":"improve","extraordinary":"improve"}
```

The facility item needs a workshop object with facility, grade and batch_limit. Learning a reviewed recipe records its pinned revision and a source in the transaction. Starting work validates the facility, quality, batch size, usable materials and mana. It pays the exact initial bill once. Work can use explicit intervals or a queued worker assignment. A worker can have several paused projects and a single active assignment. At completion a separate action rolls the declared check. A recipe's improve policy raises quality one grade within its authored material limit. A partial crafting failure offers extra time or an expressly selected lower grade. Severe loss is available only under the mapped recipe outcome. Other salvage and bonus policies require additional authoring.

| Operation | Additional fields |
|---|---|
| learn_recipe | recipe, source |
| start_project | project, recipe, station, quality, batch; vessel for repair or binding |
| work_project or queue_project | project, seconds |
| pause_project or finish_project | project |
| resolve_project | project, choice (rework or lower); quality for lower |
| use_item | lot |
| move_item | lot, count, location; new_lot for splits |
| transfer_item | lot, count, target, new_lot |
| wear_item | lot, event, points |
| unbind_item | lot, binding |

For enchantment recipes type is enchant and binding pins an enchantment with matching tier. Enchanting requires an existing vessel, learned technique, Enchanting proficiency, tier INT, positive MP, time and inputs. A binding has scope, group and either attribute/bonus for a continuous wearer effect or damage_flat for an intrinsic weapon effect. An active intrinsic effect uses item capacity. A wearer effect also uses personal capacity. Alchemy can author a single-use hp, mp or sp restoration with bounded count/sides/flat, a named scalable resource and up/down rounding. An Unkindled actor can use a suitable manufactured item. A repair recipe identifies its vessel_entry and repair_points and consumes its defined materials and work.

## Combat visibility and conditions

A public combat action can carry a roll_visibility object keyed by zero-based roll index. Supported values are public, concealed, faces, secret_dc and secret_modifier. The last reveals faces only. Outcome rolls come from committed audit entries. Secret adjudications can conceal the whole action with public set to false. The private audit contains original terms. The engine's CLI is a trusted DM interface. Only selected projections are intended for delivery to players.

A release_condition request names target, condition, source and route. A grappler can release its own hold. An escape consumes the restrained actor's action. An adjacent helper can spend an action to assist. Grapples use an opposed strength/Athletics contest and ties preserve the hold. Recovery from disarm or displacement uses an action. A pinned spell with a release effect names an eligible condition kind and selects a specific condition_id. An exceptional DM removal requires the separate adjudicate entry point, a specific condition instance and a recorded reason. end_battle takes resolution (withdrawal, surrender, victory or truce) and reason. The active DM establishes those circumstances before dispatch.

The fixture builder in tests/test_m4.py contains executable examples of repair, alchemy, crafting, binding and facilities. No synthetic recipe is included in the staging checkpoint.
