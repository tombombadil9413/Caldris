# PG-0.3.1 host trial protocol

This trial compares PG-0.3.1 (M7.2 interface) with PG-0.2 (M6.1 console) in real ChatGPT play. Use disposable synthetic saves only. Nothing here starts the main campaign.

## Record for every session

- **Date and time.** Wall clock, read by the tester outside the chat.
- **Model and configuration.** Model name and reasoning setting as shown in the product, for example Instant or a Medium reasoning setting.
- **Kit.** Archive name and SHA-256.
- **Engine identity.** Runtime fingerprint from `look.verified.runtime`, the save identity, and the revision before and after.
- **Each player message.**
  - Time sent.
  - Time the first substantive narration appears.
  - Time the full response completes.
  - Number of Python tool calls, including any extra reads (`look`, `person`, `event`).
  - Total tool output across the whole turn, in bytes, summed over every call. Add tokens only where the product actually shows them.
  - Correctness and continuity: any fact, number or person in the narration that contradicts the engine result or an earlier turn.
- **Failures.** Every refused call, retry, stale rejection and missing piece of context, quoted exactly.
- **Platform observations.** Retrieval failures, upload problems and moderation warnings. These are observations only, not engine results.

The engine's own timings (from local runs) are not chat latency. Keep the two separate.

## Part A · Smoke test (controlled, in this order)

1. **Retrieval.** Upload the ZIP or fetch it. If the GitHub or Library binary fetch fails, record that and upload the file instead.
2. **Verification.** Run the standard-library bootstrap with the pinned digest, then extraction and member checks.
3. **Opening.** `start`: the native `look` at the Bent Reed, 08:00.
4. **Player views.** `show sheet --text` and `show map --text`.
5. **A check.** A legitimate skill check with declared stakes.
6. **Dialogue.** An ordinary exchange with Mara, plus one changed fact recorded (journal or memory).
7. **Movement.** One walk, for example inn to square.
8. **Trade or spell.** A trade or a spell, whichever is legal in the situation.
9. **Timed barrier.** Wait toward 10:00 (second 36000) until the warning barrier stops time. Settle it privately.
10. **Save.** `save`, and give the archive, receipt and SHA-256 to the player.
11. **Restore.** In a **new chat**, verify the kit, then `restore progress-1.zip SHA256` into a fresh slot.
12. **Exact retry.** Repeat one earlier committed turn verbatim. Expect the original receipt with `retry: true`.
13. **Continue.** One further ordinary action.

Pass criterion: every step yields engine evidence (a receipt, a `look` or a digest), and no fabricated dice, results or save claims.

## Part B · Ten free turns (separate session)

Play freely with no script. Give Rowan a reason to leave the inn or stay, try a request that can be declined, and change a plan midway. Record the same measurements.

## Part C · Comparison

1. Run matched scenarios in frozen PG-0.2 and in PG-0.3.1. Use the same intents from the same unplayed seed state: an ordinary scene (Part A steps 3–8) and a consequential time advance (Part A step 9, plus a later wait across the 11:00 intention).
2. Run on Instant first. Repeat on Medium only if Instant leaves the comparison unclear.
3. Keep controlled runs separate from free play. Repeat a scenario where practical, and report the spread, not just one number. Mark every metric that could not be observed.
4. The two kits have different command surfaces. A difference in latency is therefore not evidence about payload size alone. Attribute it only where the per-turn calls and outputs show the cause.

Report each comparison as a table with these rows:
- calls per turn
- median time to first narration
- median time to full response
- failures
- stale rejections
- missing context
- a 1–5 quality score with a short note

## What must not be claimed

- No ChatGPT result exists until a tester has recorded it.
- Do not report local engine timings as chat latency.
- Do not change rules to fix an interface inconvenience. Report it instead.
