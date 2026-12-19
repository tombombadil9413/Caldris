# Caldris 6.0 · M5 engineering review

Build **6.0-master-M5.0**, schema 6, Python standard library and SQLite. See [M5-REVIEW.md](M5-REVIEW.md) for this build, CATALOGUE-INTEGRATION.md for M4.1 and DECISIONS.md for binding rulings and remaining decisions. M2-REVIEW.md and AUDIT.md are historical milestone reports.

## Start in staging

```sh
python3 caldris.py --db staging.sqlite init
python3 caldris.py --db staging.sqlite import-dm dm/Caldris-v0.2.zip
python3 caldris.py --db staging.sqlite status
python3 caldris.py --db staging.sqlite export saved.zip
python3 caldris.py restore saved.zip restored
python3 restored/caldris.py --db restored/state.sqlite status
```

The delivered checkpoint already contains the DM-only authored catalogue and all 150 review-only perks plus the 330 draft equipment/material records. The M4.1 checkpoint adds 100 enchantments, 100 independent binding patterns, 150 manufacturing recipes, 80 consumables and 80 alchemy formulas. To stage perks on a fresh database run python3 caldris.py --db staging.sqlite import-perk-review review/Caldris-Perks-v0.1.zip. Staging refuses gameplay and has no protagonist, world or scene. There is no activation command. Use the development kit in an authorized private workspace. The owner can inspect the archive; the runtime limits what goes into player narration. Imports, entry lookups, audit records and catalogue mappings are privileged DM tools. Public scene context and an individual character's discovered spellbook are separate projections.

To copy an M2 save forward, restore it with its M2 reader first. Then run `python3 caldris.py --db old/state.sqlite migrate-m2 new.sqlite`. For M4.0 use migrate-m4. For M4.1 use migrate-m41. The M5 checkpoint adds six retail revisions and retains the original records. Source and destination must differ. The reader verifies content and character state before publication. An invalid source remains available for repair. M1 sources use migrate-m1. For M3, restore the archived checkpoint into a new directory and run the current kit’s `python3 caldris.py --db restored/state.sqlite migrate-m3 new.sqlite`. The restored M3 runtime continues to read its original database. Check the archive SHA-256 against the independent receipt before executing transferred code.

## Exercise the synthetic entry points

The example pack contains temporary fixtures for a caster, another independent actor, a versioned origin and synthetic magic. Both actors use the same dispatcher. Follow the commands in dm/EXAMPLE.md. Mechanical state changes go through transact with id, expected_revision and an actions list. Replay the exact request after interruption. Use one scene read and one batch for an ordinary turn. A pure dialogue turn can reuse its cached context.

Read-only commands include finances, relationships, market-quote, inventory, sheet, cast-quote, concentration, draft-view, creator-choices, respec-quote, status and context. Prefix a command with --text for the plain text view. DM-only commands include dm-social, entry, audit, adjudicate, import, import-dm, import-equipment and export. A concealed operation returns only a concealed marker from transact. Full structured terms and RNG remain in the private audit. Do not narrate dice or spend resources until the batch commits.

Production catalogue data and narrative prompts never execute as Python or SQL. The mechanical program uses a closed set of typed operations with bounded dice and explicit specialization. An authored record without an executable mapping is a valid staging record. A cast against such an entry fails before payment. M3-REVIEW.md and dm/EFFECT-CONTRACT.md describe the interface and limitations. Source-only tools, tests and the raw archive reside in the development kit. Portable checkpoints store all imported records in state.sqlite and include the runtime.

Run `python3 -m unittest discover -s tests -v`, `python3 benchmark_combat.py` `python3 benchmark_items.py` `python3 benchmark_m5.py` and `python3 benchmark.py` to reproduce the regression and timing workloads.

## Shared development

The milestone tags are m0-audit, m1-foundation, m2-characters, m3-review, m4-review, m4.1-catalogue-review and m5-review. They reconstruct the milestones from the verified handoff archives. The checkpoint directory includes the corresponding staging saves. The M4 checkpoint incorporates the approved M3 corrections.

Use topic branches and pull requests for proposed engine changes, independent reviews, authored catalogues, and design amendments. Reference the relevant decision IDs and include executable evidence for mechanical changes. The player approves material rule changes and campaign activation. See spec/ for the master design and catalogues/ for editable authoring sources. The development issue backlog is in review/ISSUE-BACKLOG.md.
