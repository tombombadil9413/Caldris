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
