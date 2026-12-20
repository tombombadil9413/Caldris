# M8 corrective tranche · independent QA findings QA-001 to QA-005

Source: Codex's register at `ecc1f8a` (`review/m9-preparation/issues.json`, read only, not merged) and ChatGPT's disposition in [CHATGPT-QA-DISPOSITION.md](CHATGPT-QA-DISPOSITION.md). Each finding was reproduced here before it was fixed.

[tests/test_m8_qa.py](../../tests/test_m8_qa.py) holds eight tests. Against the engine before this tranche (engine changes stashed), seven fail and one passes, the legitimate fellow-traveller control. With the tranche the full suite runs 296 tests, exit 0, on Python 3.13.18 and 3.12.3.

**Status:** all five findings stay open until Codex's pinned retest. This document does not close them.

| ID | Cause | Correction | Tests |
|---|---|---|---|
| QA-001 | `check_action` enforced effective presence only for a single `target`. Group casts carry `targets`, so a claimed distance stood in for presence. | Every group recipient must pass `atlas.together` with the caster before payment or rolls. The legitimate case stays allowed: one travel party with an identical journey state. | Remote recipient alone and in a mixed group: refused, no MP, HP or revision change. Local group: succeeds. Fellow travellers: succeed. |
| QA-003 | Same gap for `exposed`. `cast_area` compared the stored sheet place, which a background traveller keeps until arrival. | Every exposed creature passes `atlas.together` before payment. A third-party reaction caster (`reaction_spell` or `target_reaction`) must also be with the defender. The stored-place check stays as a second guard. | Fireball at 260 of the journey's seconds: refused, nothing changed. The local target alone: hits. A remote Mastered Radiant Ward caster: refused. |
| QA-004 | The attack request chose the skill, and Archery meant "ranged". Thrown weapons had no delivery mode of their own, so the only ranged path was "Archery with any weapon". | The proficiency comes from the held weapon's authored `profile.skill`. A request naming another skill is refused, and so is a weapon with no authored proficiency (fail closed). The new optional `thrown` delivery requires a weapon authored `thrown` with an effective range, plus a declared distance. Unarmed stays the only weaponless proficiency. | Longsword with Archery, and longsword thrown: refused, nothing changed. Longsword with Bladed Weapons: hits. Dagger thrown with Bladed Weapons at 8 m: hits; at 21 m: beyond maximum range; with no distance: refused. Dagger finesse melee: hits. Unarmed: hits. |
| QA-005 | Only battle movement checked restraint. Travel departure and resumption ignored it. | One check, `movement_held`, at `travel` and `resume_travel`. A hold (spell or grapple) applied to someone already walking pauses the journey through the existing `pause`. Carriage is distinct: a held creature may travel by wagon or vessel as a declared `passenger`. | Restrained foreground and background walks: refused, no journey row. Wagon without a declared passenger: refused; with one: departs. Walking after expiry: allowed. A snare on a fellow traveller pauses the journey; resuming while held is refused; after escape it resumes with no distance accrued. |
| QA-002 | `unique_award` let SQLite's uniqueness error escape. | The same keys are checked first, per actor and track (bonus-perk sources across actors), and refused with "award source already used". The table constraints remain. | The host turn returns `committed: false, rejected: "invalid"`. XP and award rows are unchanged. An exact retry of the original returns the original. A new source commits. |

## Interpretations to review

These follow existing rules, but reviewers should challenge them if they disagree.

1. **Hampered travel.** Hampered halves movement. Journeys have no half-pace mode, so a hampered walker is refused rather than allowed at full pace. Carriage stays allowed. The alternative would be a half-pace journey: a feature, not a correction.
2. **Thrown attacks.** The thrown mode keeps the engine's existing ranged arithmetic: AGI, no attribute damage bonus, and the authored range with disadvantage beyond it and a maximum of twice the range. Only the skill changed, from Archery to the weapon's own. The master spec defines no thrown attribute or damage rule; that remains an authoring question.
3. **Thrown weapons are not consumed.** Removing a thrown weapon from the hand and placing it at the target is unmodelled and recorded as such. Ammunition remains Archery-only, as authored.
4. **Synthetic fixture weapon.** The test fixture weapon now carries `profile.skill = bladed`, as catalogue weapons do. Three tests that clone it under a new id or version keep the profile's identity in step.
5. **Frozen releases.** QA-004 also reproduces on M7.2 and the PG releases. Those artifacts are frozen and unchanged, so it remains a known defect there.

## Pins for retest

The commit carrying this file. Rerun Codex's `spatial`, `area`, `weapon`, `restraint` and `transfer` scenarios, together with their positive eligibility controls.
