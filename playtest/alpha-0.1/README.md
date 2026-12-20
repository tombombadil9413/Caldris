# Merewick · Controlled alpha A0.1 — artifact and verification report

**A disposable, synthetic, playable alpha on the M8 production runtime.** This is not M8 acceptance, not M9, M10 or M11, and not a campaign activation. The frozen PG-0.2, PG-0.3 and PG-0.3.1 releases and the M6.1–M7.2 checkpoints are untouched. They live on their own branches and nothing here replaces them. Everything below is for reviewers and may contain spoilers.

## Artifact

| | |
|---|---|
| Download | [`release/Caldris-Controlled-Alpha-A0.1.zip`](release/Caldris-Controlled-Alpha-A0.1.zip) |
| SHA-256 receipt | [`release/Caldris-Controlled-Alpha-A0.1.sha256.txt`](release/Caldris-Controlled-Alpha-A0.1.sha256.txt): `10123820876f31598407208939b0f25e1a01ec62e9458fa1ccf827ae7cbf7902` |
| Size | 690,529 bytes, 66 entries, with a `SHA256SUMS` covering every member |
| Engine commit | `fbe6744` on `m8-catalogues`. The bundled `engine/`, `dm/` and `caldris.py` are byte-identical to that commit; the packager asserts this member by member. |
| Build and schema | `6.0-master-M8.0`, schema 8 |
| Runtime fingerprint | v1, 42 members, `1085c2152eb83c7f07ffe9d0c92d9babf79a747e27c9011dfc808cef35690574`. The bundled reader's fingerprint equals the seed's recorded runtime. |
| Catalogue pins | Rows come from the verified M7.2 staging checkpoint `bcbf31f5dd083c1a869d9b29cc370b8f0412d998fe856646c4461443e2b78e45`. Each row's SHA-256 equals the `row_sha256` that the M8 ledger (`review/m8/ledger.json`, `813d52f2…37b8`) pins. The build asserts this. |
| Native reader | `reader/caldris.py` plus `reader/engine/`, the same runtime that restores the seed |
| Scenario state | Seed `seed.zip` `7b66564de3b61d1ab33d6de3b4888348409f56775356e76e193a0f4953a29c6a`: revision 8, second 28800 (08:00, day 1), synthetic, no pending work, 8 registered private events, 3 dormant arcs |
| Start here | [START-HERE.md](START-HERE.md) · player [QUICKSTART.md](QUICKSTART.md) · [DM-PROTOCOL.md](DM-PROTOCOL.md) · [COMMANDS.md](COMMANDS.md) · [AVAILABILITY.md](AVAILABILITY.md) · [ROWAN.md](ROWAN.md) |

**Turn workflow.** Verify the outer digest with the standard-library bootstrap in START-HERE.md, then extract.
- `pg.py start` (or `restore SAVE SHA256`) gives a verified restore and one `look`.
- Each intention is one `pg.py turn KEY STAMP VERB …`. It returns the receipt, the changed scoped context, the next boundary and a new stamp.
- An identical retry returns the original receipt. A stale stamp returns fresh context for re-adjudication.
- `save` exports a portable, digest-pinned save.

## What the kit offers

All content comes through native authoring and native actions. Nothing is offered that the M8 ledger does not credit as executable as a whole.

| Family | Full | Partial | Fixture-only | Unavailable |
|---|---:|---:|---:|---:|
| Spells (tested or reviewed, tier ≤ 3, no blocked facet) | 39 | 0 | 0 | 281 |
| Perks (only those whose every facet is executable) | 41 | 0 | 0 | 109 |
| Equipment and materials | 10 | 0 | 0 | 320 |
| Creatures (skeleton, giant rat, lynx) | 3 | 0 | 0 | 97 |
| Consumables (herbal poultice: self-use only, P3-OTHER) | 0 | 1 | 0 | 79 |
| Professions (bandage plan, synthetic workshop only) | 0 | 0 | 1 | 149 |

- **Ancestry.** `pg.human` is a legacy synthetic test profile with no traits. The ten authored ancestries are staged and are not offered.
- **Characters.** The ready-to-play character is Rowan Vale (Kindled). Native creation supports Kindled or Unkindled; `new-character.json` is a legal Unkindled template, Wren Hollis.
- **Blocked items.** Items with a blocked facet were removed from sale: the spear (reach, B-GEOMETRY) and the round shield (shield actions, B-SHIELD-ACTIONS).

## Entry checks (on the exact released bytes)

`release.py` packages the kit and bootstraps the ZIP by its digest into a fresh folder. It then runs `trial.py` from those extracted bytes in fresh processes, once on each interpreter. Reports: [`evidence/a0.1/`](evidence/a0.1/). Dice are real engine rolls, so outcomes differ between runs. Every assertion holds on any outcome, and each report records the actual rolls.

| Check | Where | Result |
|---|---|---|
| Outer digest before extraction; member digests; wrong outer digest refused | packager bootstrap; START-HERE snippet re-run by hand | pass |
| Reader fingerprint equals seed runtime; verified seed restore; sheet equals `rowan.json` | `package.py` | pass |
| Character legality: Rowan confirmed by `confirm_draft`; Unkindled native creation | `build.py`, `creation` | pass |
| Invalid claims refused: absent perk; spells on an Unkindled character; player-claimed trait scopes; casting an unknown spell; second new character per slot | `creation` | pass |
| Dialogue and check: social request, memory, story discover/accept with explicit consent; investigation check | `conversation`, `interaction` | pass |
| Weapon attack: quarterstaff with its authored proficiency; creature natural attack | `exploration` | pass |
| Spell: Mend (MP only) and Sun Dart in legal combat timing | `practice` | pass |
| Social resistance: negotiable request with a declared DC | `workshop` (persuade) | pass |
| Travel and time barrier: journey stops at a private event; blocked until it is settled; resume | `interaction`, `week` | pass |
| Purchase and inventory conservation: buyer copper and seller account move exactly; over-stock refused with nothing moved; linen 3 → 0.8 m² after the 2.2 m² debit; bandages +5 on completion | `interaction`, `workshop` | pass |
| No double spend: exact retry returns the original receipt, also after restore; a finished project cannot finish again | `interaction`, `workshop` | pass |
| Rest: a safe rest stops at three private events (warning, inspect, records); each is settled, then the rest completes at the exact second (8 h total) | `workshop` | pass |
| Project lifecycle: learn, start, work, finish; failure or near success leads to rework, then finish | `workshop` (3.12: success; 3.13: failure → rework → extraordinary success) | pass |
| Save in a consequential state (pending private event); trusted restore into a new slot; exact retry; continuation | `interaction` | pass |
| Wrong save digest refused; stale stamp refused with fresh context | `package.py`, `interaction` | pass |
| Secret-free projections: no event, creature or DM identity in `player` or receipts | `interaction`, `week`, `exploration` | pass |
| Creature corrections included: R-M8-10 (skeleton at zero HP is dead with remains `destroyed`); R-M8-08 (c) (biological wound refused on a nonliving body; destroyed body cannot rest) | `exploration` | pass |
| A week of independent events: 8 occurrences settled exactly at their instants; wage paid once; quiet week in one commit | `week`, `quiet` | pass |

**Local timing** (cold, one process per call, this container):

| | Python 3.12.3 / SQLite 3.45.1 | Python 3.13.18 / SQLite 3.53.1 |
|---|---|---|
| Interaction | 30 calls, 5.07 s | 30 calls, 4.83 s |
| Exploration | 19 calls, 3.59 s | 19 calls, 3.56 s |
| Workshop | 22 calls, 3.81 s | 26 calls, 5.09 s (rework path) |
| Quiet week | one commit, 67.9 ms | one commit, 69.1 ms |

The trial processes reported no warnings.

**Full regression** on this tree (identical engine and tests to `fbe6744`):

| Interpreter | Result | Time | Warnings |
|---|---|---|---|
| 3.12.3 | 382 tests OK | 104.7 s | none |
| 3.13.18 | 382 tests OK | 95.0 s | 46 ResourceWarnings (unclosed SQLite connections in tests; not in the runtime) |

## Engineering changes made for this alpha

1. **`fbe6744` (production).** `kernel.dm_actions()` now includes the creature DM operations: `spawn_creature`, `creature_reward` and `harvest`. The dispatcher already refused them without DM adjudication. But the CLI `adjudicate` command and the host consoles route by `dm_actions()`, so a DM could not send them at all. A test was added and the ledger regenerated.
2. **Rowan: Polearms 1 became Blunt Weapons 1.** The quarterstaff's authored proficiency is blunt. Since QA-004 the engine takes the proficiency from the held weapon, so PG-0.2's Polearms rank never applied to Rowan's only weapon.
3. **Synthetic Sewing kit** (200 c, carried by Rowan). It is a fixture workshop for the one crafting plan, because the catalogue authors no workshop records (AUTH-FACILITY).
4. **Merchants and creatures added to Merewick.** DM-PROTOCOL.md §9 lists them. Placing creatures at the Old Sluice departs from DM-HANDOFF.md's "no creature spawn" note, so it is flagged there for creative review.

## Known limitations

- **No authored ancestries** (staged), **no enchantments or bindings** (isolated candidate branch), **no authored workshops**, and only one crafting plan.
- **Spells.** 281 of the 320 spell records are absent: they need area, ritual, persistence, nonliving targeting or anti-magic families, or they carry a blocked facet.
- **Perks.** 109 of the 150 perk records are absent (pending, blocked, partial or locked).
- **Creature AI.** Creatures never act on their own: the DM adjudicates each creature turn.
- **Consumables.** Consumables cannot be administered to another creature (P3-OTHER).
- **Ordinary goods.** Eating, drinking and dressing wounds by hand are DM context (DM-CONTEXT).
- **Q-M8-12.** Outside battle, turn-bound riders last 6 s. This is a flagged reading, not an approved rule. No kit content applies such a rider outside battle.
- **Not reproducible byte for byte.** A rebuild creates a new save identity and therefore new digests. The published bytes above are the release; any later build is A0.2 or later.

## Rebuild and re-verify

```sh
python3 playtest/alpha-0.1/availability.py --check                # availability files are current
python3 -B playtest/alpha-0.1/trial.py KIT_DIR                    # entry checks against an extracted kit
cd tests && python3 -B -m unittest discover -s .                  # full regression
```

`release.py` refuses to overwrite an existing `release/` or `evidence/a0.1/`, because a published release is immutable.
