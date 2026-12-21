# M8 independent personal-beta and authored-world gate

**The three prior mechanical blockers are resolved in `5316d0fd555f709d0e493504099c9bc29002ba5f`. Continue private full-world staging and compatibility preparation. Authored-world gameplay verification remains pending on AW-01 and the reviewed private world handoff.**

The personal-beta regression review used the exact integration candidate and disposable synthetic saves. The synthetic opening path passed with a fresh full-catalogue import. This verifies a representative path through the engine and its handoff tools. It leaves the actual world's content, opening dependencies, and playtest approval for the next gate.

## Mechanical acceptance retests

| Finding | Independent result |
|---|---|
| QA-P2-12 · Portable work after closure | The foreground and queued projects each earn exactly 30 seconds when their location closes at second 30. Foreground reports `stop: condition`, and later work is refused while access is closed. Fixed workshop closure and permit expiry remain correct. |
| QA-P2-15 · Harvest at the exact stop | Public and private stops at second 1,800 commit with zero draws and retain 1,800 seconds of work. Restore and exact retry preserve the pending boundary. After settlement one roll produces one yield without advancing past 1,800. Stops before and after completion preserve their respective partial and normal paths. |
| BB-03 · Private combat stop | Round 1 holds four remaining seconds at the private stop at second 2, including after restore. After settlement the host requires the round to finish and refuses premature movement. The next stop at second 4 holds two seconds. Round 2 opens at second 6 after the public answer. |

Earlier controls cover the QA-P2-01 through QA-P2-14 corrections, the four persistent effect anchors, private capture provenance, ritual and reservoir conservation, authored Keen Edge acquisition on its approved synthetic fixture, exact material debits, reported rest resources, and the historical migrations. The continued timed actions and their exact receipts survived the packaged restore path. [Independent boundary evidence](independent-evidence-authored-world/boundaries-py312.jsonl)

The newly checked current-second harvest start edge is recoverable without time or resource loss. It is recorded as BB-09. No serious save corruption or resource duplication was reproduced in the exercised cases. [Beta backlog](../BETA-BACKLOG.md)

## Authored-world compatibility

The CLI accepted a reviewed sample edition with 16 canon records and 1,461 pinned content records, using the five original authored catalogue archives plus the standard synthetic foundation. The staging database had zero actors and zero armed timers. An attempted gameplay transaction was refused as paused. A guarded staging append added a sample first tranche of 33 arcs across 64 places and 63 routes. Cyclic dependencies and stale manifest digests were refused, and the expanded staging database had no actors or armed timers. A separate synthetic fixture exercised a native Dwarf draft, canonical NPC introduction, quest acceptance and resolution, a 29-second authored route, a private combat stop followed by a public decision, and portable crafting with one output. The player journal contained the released observation and omitted the seeded private truth. Two trusted restores and receipt replays preserved the interrupted round and the final result. [World probe](independent-evidence-authored-world/authored_world_probe.py) · [Execution evidence](independent-evidence-authored-world/world-py312.jsonl)

### AW-01 · Launch readiness rejects a playable authored ancestry

The imported, pinned `ancestry.dwarf@1` succeeds in native character creation and gameplay. The same origin with the exact candidate manifest receives `unmapped starting choice` from `world-ready` in both staging and synthetic mode. A control origin using the legacy fixture ancestry passes. The unavailable Human package is rejected by the creator and should stay unavailable as a starting choice.

`engine.scope.readiness` treats the presence of `m6_source` as evidence that a starting choice is unmapped. The source field is also the provenance used by the M8 ancestry runtime to confirm an executable package. Readiness should recognize the current pinned ancestry consumer and test for eligible choices and unresolved trait blockers, while retaining the source and version checks. Regression controls should accept a supported authored package, reject a blocked or tampered one, and retain the legacy fixture path. The readiness and ancestry modules are unchanged from `ffbc461`. This is a handoff-gate failure, independent of the three corrected gameplay blockers. [Direct reproduction](independent-evidence-authored-world/world-py312.jsonl)

This verification used public synthetic sources. The reviewed private world edition is the input for the next gate. Prepare its private staging import and a minimal opening path with executable acquisition and outcome dependencies. Rerun the real launch check after AW-01 is corrected and then run the opening path against its actual routes, situations, and save. [Private handoff checklist](../AUTHORED-WORLD-BETA-INTAKE.md)

## Artifact and regression evidence

Corrected kit SHA-256 `21f0d10b8b96541bc283c6bdced7881e008b711afee1704e641c57eaabe2fb16`. Independent identity verification reconciled all 676 members, including 571 runtime files at `f22a3108da51b8476a0f539740aea043a0e41532` and 90 prior-reader files. The six earlier kit hashes, the four synthetic seed receipts, the migration inputs, and all five original catalogue archives matched. The canonical production generator and regenerated ledger passed. [Identity evidence](independent-evidence-authored-world/kit-identity.json)

| Run | Python 3.12 | Python 3.13 |
|---|---|---|
| Full discovery | 704 passed in 785.308 s. [Log](independent-evidence-authored-world/full-py312.txt) | 704 passed in 814.454 s. [Log](independent-evidence-authored-world/full-py313.txt) |
| Packaged scripted checks | 142 passed in 232.496 s. [Log](independent-evidence-authored-world/kit-py312.json) | 142 passed in 241.952 s. [Log](independent-evidence-authored-world/kit-py313.json) |
| Focused regressions and historical migrations | 24 passed in 97.466 s. [Log](independent-evidence-authored-world/focused-py312.txt) | 24 passed in 91.055 s. [Log](independent-evidence-authored-world/focused-py313.txt) |

The Python 3.13 full run emitted 27 unclosed SQLite connection warnings, tracked in BB-07. Python 3.12 emitted none. The independent blocker and authored-world probes reproduced their dispositions on both interpreters.

At 10,000 unrelated actors and 10,000 future events, local p95 was 15.397 ms for a fixed binding start and 1.140 ms for a stored-mana quote over 60 samples per operation. Unrelated actors and events remained unchanged. This run used a local synthetic fixture with concurrent tests. [Scale evidence](independent-evidence-authored-world/scale-py312.json)

## Reproduce

From the QA checkout:

```sh
export PYTHONPATH=review/m8/parallel:review/m8/parallel/independent-evidence-personal-beta:.:tests
python3.12 -B review/m8/parallel/independent-evidence-personal-beta/beta_boundaries.py
python3.12 -B review/m8/parallel/independent-evidence-authored-world/harvest_zero_boundary.py
python3.12 -B review/m8/parallel/independent-evidence-authored-world/authored_world_probe.py
python3.12 -B review/m8/parallel/independent-evidence-authored-world/kit_identity.py
python3.12 -B -m unittest discover -s tests
```
