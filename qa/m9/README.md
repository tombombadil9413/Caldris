# Caldris independent QA

Run from this branch with Python 3.12 and Git. Use clean detached trees, separate outputs and no optimization. From the repository root run

```sh
B=ee255f4f1225bdea94d02277a9d158aa5d25fe72
M=c2a0e144d610adba50599483b5315f3957565fc4
git worktree add --detach ../cal-72 "$B"
git worktree add --detach ../cal-8 "$M"
python -B qa/m9/run.py --engine ../cal-72 --commit "$B" --scenarios baseline --out ../qa-pin
```

Use --seed 907 --repetitions 1 --size 20 --mode smoke by default. Each repeat increments the seed. Modes mixed and stress request longer runs. Arguments select source and fixture scale. Reproduction uses the same source, seed, suite version and scenario. Generated identities, session stamps, elapsed timings and archive bytes can vary. Never use a live game directory. The runner refuses existing output destinations and dirty or mismatched engines. JSONL logs contain synthetic DM requests. Keep them apart from player-facing summaries. Inventory and blocked cases are not passes. Failures result in nonzero exit. No dependencies outside the standard library and the pinned checkout.

## Replay

Use the two worktrees above and add the A1 and R1 snapshots below. If needed, fetch the repository's m8-catalogues ref first. All destinations must be fresh. The optional --checkpoint path accepts another copy of the exact pinned M7.2 staging ZIP for baseline, catalogue or performance. Always use a trusted source tree for the reader, including with an external checkpoint. Run one process per pin.

```sh
A=d5fab402aeaeb14559d5306962e00cede91ac4ae
R=105853c89680fa6cbd6adb299eaec8b4a492af10
git worktree add --detach ../cal-a1 "$A"
git worktree add --detach ../cal-r1 "$R"
python -B qa/m9/run.py --engine ../cal-72 --commit "$B" --scenarios campaign --mode smoke --out ../qa-small
python -B qa/m9/run.py --engine ../cal-72 --commit "$B" --scenarios campaign --mode stress --out ../qa-long
python -B qa/m9/run.py --engine ../cal-8 --commit "$M" --scenarios campaign catalogue --mode mixed --out ../qa-s5
python -B qa/m9/run.py --engine ../cal-a1 --commit "$A" --scenarios catalogue balance --size 100 --out ../qa-a1
python -B qa/m9/run.py --engine ../cal-r1 --commit "$R" --scenarios properties campaign balance --mode mixed --size 100 --out ../qa-invariants
python -B qa/m9/run.py --engine ../cal-r1 --commit "$R" --scenarios catalogue restraint area spatial weapon transfer --out ../qa-defects
```

The last command should exit 1 at R1. Each failure must match a numbered issue, not an exception. Check the logs before interpreting any nonzero exit. For a regression check after an engine fix, use a new detached checkout and its full commit in the same command. Omit --scenarios for every installed case. A successful process may include explicit blocked capabilities. An event is a logged observation, not a count of independent tests. The properties suite uses native synthetic imports, boundary oracles and some in-memory projections. No projected sheet is persisted. Fixed Faces streams in specific probes isolate thresholds. The simulator uses independent seeded streams for choices and engine draws. Portable CLI probes check invariants or exact retries.

For the performance matrix, set E and P to each checkout and matching SHA. The historical workload needs a nonexistent scratch directory. Use different paths per run. The commands below assume the repository root and its sibling worktrees.

```sh
E=../cal-r1
P=$R
python -B qa/m9/run.py --engine "$E" --commit "$P" --scenarios performance --size 25 --out ../qa-speed-r1
python -B qa/m9/run.py --engine "$E" --commit "$P" --scenarios actions --size 25 --out ../qa-actions-r1
(cd "$E" && python -B -m unittest discover -s tests -v)
(cd "$E" && python -B -m unittest discover -s tests -p 'test_m8*.py' -v)
(cd ../cal-72 && python -B benchmark_m61.py)
(cd ../cal-72 && python -B review/m7/workload.py ../cold-control-72 3)
python -B qa/m9/test_tools.py -v
python -B qa/m9/verify.py
```

Use size for timing repetitions and 100 × size trials per balance row. The campaign modes select 12, 300 or 1,050 choices after the directed sequence. The two upstream benchmarks were replayed on M7.2 and A1. The shipped reader and fault probes are local tests. See the [offline host instructions](HOST.md) for real conversation transfer and trial data. [Published evidence](../../review/m9-preparation/STATUS.md) includes the implementation history. Summary files pin the Python module hashes for each run. Use the tooling from the commit introducing each summary if the exact historical harness is required.
