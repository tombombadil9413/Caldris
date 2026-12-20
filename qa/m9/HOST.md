# Offline trial recorder

The tester owns these observations. Follow the frozen [PG-0.3.1 protocol](https://github.com/tombombadil9413/Caldris/blob/ed6b1d3635e57a21de08a77d7474d91f99888944/playtest/pg-0.3/HOST-TRIAL.md). Use disposable kits and keep all completed raw records, event quotes, receipts and saves outside this repository.

1. Start with [one blank line](host-template.jsonl) per player message. Require a unique session name and turn number, kit, phase (smoke, free or matched) and scenario. Fill archive filename, separately trusted SHA-256, runtime SHA-256, save ID, revisions, model and setting as observed. Use null for an unknown value. A zero means an observed zero.
2. Record sent, first substantive narration and full completion from a wall clock in ISO 8601 with UTC offset. Set calls to the total of all Python tool calls including reads and retries. Sum actual tool output in bytes only if the complete stream is observable. Record tokens only where shown. Count failures, retries, stale refusals and missing context. Record exact quotes in failure_quotes. Keep platform_notes separate from engine results. Reference actual evidence for every step. Score quality, correctness, continuity, prose and agency from 1–5 with a quality_note explaining the score.
3. Run the thirteen controlled smoke steps in protocol order. On binary retrieval failure, record the observation and use a direct user upload of the original ZIP with the independently trusted digest. Verify before extraction, check members and runtime, and use a new empty slot. Save the archive, receipt and digest separately. In a fresh chat verify the kit and restore the uploaded progress ZIP with its trusted digest. Check save/revision, pending obligations, exact retry of an earlier request and one new action. Record transfer outcome and any missing evidence. Stop affected play if the archive or verification is unavailable. Do not infer a reason for a connector failure.
4. Run ten free turns in another session. For matched comparisons start from equivalent unplayed seeds. Keep ordinary scene actions and consequential waits separate. Compare Instant first and use Medium if still unclear. Do not pool model settings, kit revisions or free play. A report with missing identity or evidence needs manual review.
5. Run locally and keep the output private.

```sh
python -B qa/m9/host_trials.py --template
python -B qa/m9/host_trials.py ../private/trials.jsonl > ../private/aggregate.json
python -B qa/m9/test_tools.py -v
```

Use the grouped metrics to fill the protocol table for each matched scenario. Report observed and missing denominators, calls per turn, medians for first and full response, observed totals for failures, stale and missing context, quality with a redacted short note. The analyzer suppresses p95 below 20 samples and excludes raw notes and save identities. Scores are subjective. Results do not establish causation. For any future approved payload study, alternate order, match model/setting, save, intentions, random draws or invariant classes, receipts, context completeness and final domain tables. Measure calls, bytes and real wall time independently. Reject comparisons that change correctness or recovery. No delta interface or real trial has been implemented here.
