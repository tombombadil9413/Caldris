# Caldris M8.2 migration fix: inherited encounter kit (issue #18)

Synthetic verification material only. No campaign, alpha or private content.

## What is inside

| Path | What it is |
|---|---|
| `inputs/inherited-active.zip` + `.receipt.json` | Schema 8 save with an active encounter guard (revision 20) |
| `inputs/inherited-battle.zip` + `.receipt.json` | Schema 8 save with a managed battle inside an encounter (revision 21) |
| `construct/m82_inherited.py` | How the inputs were made, for an independent rebuild |
| `reader/` | The M8.2 corrected candidate runtime, as exported |
| `SOURCE.json` | Pins: engine commit, build, runtime fingerprint, M8.1 kit and seed digests, each input's steps |

**How the inputs were made.** The original M8.1 reader shipped in the frozen M8.1 perk-tranche kit made both inputs. That kit is `Caldris-M81-Perk-Tranche.zip`, SHA-256 `28d1ae7a…e9db`; its seed is `057a7600…51e8` and its reader is runtime `994719b`. The reader:

1. verified-restored the seed;
2. committed real guarded host turns:
   - `encounter active=true`;
   - for the battle input only, `start_battle hero+courier` with initiative faces 20 and 1;
3. exported each result.

No database was edited by hand.

## Verify

Trust the kit by its SHA-256, published separately in `Caldris-M82-Migration-Fix.zip.sha256`. You need a clean checkout of the candidate at the pinned commit and Python 3.12 or 3.13. Run:

```
python3 -B review/m8/migration-fix/build_kit.py verify --engine CHECKOUT --pin COMMIT \
  --archive Caldris-M82-Migration-Fix.zip --digest SHA256 --out NEW_DIR \
  [--m81-kit Caldris-M81-Perk-Tranche.zip]
```

Each closure path runs with the bundled M8.2 reader only. CLI calls name `--db`. Dice are declared faces.

1. **Restore.** Verified restore of the input under M8.2 upgrades it to schema 9 with serial `[encounter, battle, defeats]`:
   - active input: `[1,0,0]`;
   - battle input: `[1,1,0]`.

   `defeats=0` means the inherited encounter's defeat history is incomplete. `verify` passes while that encounter is ongoing.
2. **Before the close:** Relentless Assault is refused with `this encounter's defeat history predates M8.2`. Three paths are run:
   - **active**: re-declares the encounter, which does not reset it, then starts a battle, which stays in the same encounter. It ends that battle with `encounter_continues` and closes with `encounter active=false`.
   - **battle**: closes with `end_battle` (truce, no continue).
   - **continued**: ends the battle with `encounter_continues` and restarts combat. It then exports and verified-restores mid-encounter, which still refuses Relentless. It ends the battle with continue again, then closes explicitly.
3. **Immediately after the close:**
   - `defeats=1`, with no encounter, turn or round uses and no defeat rows;
   - `verify`, then `export`, then a verified re-restore;
   - an exact retry of the closing request returns its original receipt and adds no revision.
4. **The next new encounter:**
   - it gets a new identity with complete defeat history;
   - a Relentless Assault kill records the native defeat `(encounter, courier)`, spends the round use `B{n}:R1` and recovers 3 SP;
   - `verify` and `export` pass.

   The holder is a **fixture placement**, written through the native save validator. It gives the hero STR 5, the Relentless chain and a greatsword, and sets the courier to 5 HP. It is also applied before the close so that the refusal is about history, not about holding the perk. It writes no limited-use record.

With `--m81-kit`, both inputs are also rebuilt from the M8.1 kit with `construct/m82_inherited.py`. The check is that each rebuilt input restores to the same build, revision and serial. Exports are not byte-identical (save id and archive times), so the bytes are not compared.

`NEW_DIR/verified.json` records every step's revision and serial.

## Before the fix

Runtime `61786cf`, on every path: the close commits, but `defeats` stays 0. `verify` and `export` then refuse with `incomplete defeat history outside its encounter`. See `review/m8/migration-fix/evidence/reproduction-before.json`.
