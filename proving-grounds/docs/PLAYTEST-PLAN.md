# Playtest plan and scoring

The point of the slice is to measure the whole loop, not the engine. The engine costs about 2–60 ms per call (see `BENCHMARKS` below). Everything else is model latency, which only a real session can reveal.

## Procedure

1. New ChatGPT thread. Paste `INIT-PROMPT.md`. Attach the bundle ZIP. Let ChatGPT run setup.
2. **Smoke script (about 15 turns)** to cover every required system once:
   1. Look around Marrow Ford; talk to Tamsin (no engine calls expected).
   2. `travel` to the Quay; buy 5 salt from Odrun (check + buy).
   3. Provoke a fight with a toll-thug; cast Sun Dart, attack with the shortsword, end combat.
   4. Cast Mend on yourself; rest eight hours.
   5. Award XP to reach level 4; spend the attribute point and a perk.
   6. Advance the clock past hour 48 and hour 72; answer Brannoch's decision.
   7. `save rollover`, then in a **new** thread resume from the save and continue two turns.
3. **Free play (20+ turns)** following the player's interests.
4. At the end: `stats` and the ratings below.

## Metrics

| Metric | Source | Target |
|---|---|---|
| Calls per mechanical turn | `stats.calls_per_turn_median` | ≤ 2 |
| Pure-dialogue turns with zero calls | read the transcript | all of them |
| Engine time per turn | `stats.engine_ms_per_turn_median` | < 100 ms |
| Time between turns (player + model) | `stats.between_turn_gap_s_*` (tune `GAP_SECONDS` to your pace) | record; compare thread to thread |
| Engine errors per 20 turns | `stats.errors`, `ENGINE?` notes | ≤ 2, and none that change narrated outcomes |
| Time from prompt to first narration | stopwatch, per turn, 10 turns | record median and worst |

Also record, from the ChatGPT UI, the visible time-to-first-token and total turn time for 10 sampled turns, with and without tool calls. The gap between those and the engine milliseconds is the real latency budget.

## Rubrics (score 1–5, with one quoted example for the best and the worst)

- **Literary quality:** voice distinctness per NPC; sensory specificity; subtext; pacing; no recaps or menus; consequences visible.
- **Mechanical accuracy:** every roll, price, HP/MP/copper change and clock jump in the narration matches the `act` result; no invented numbers; no revealed DM-only facts; unsupported requests handled by `note "HOUSE:"` rather than improvised mechanics. Audit any doubtful turn with `q audit <ID>`.
- **Persistence:** after rollover the thread knows: clock, location, HP/MP/copper, inventory, NPC attitudes and promises (from the journal), pending events, narrative progress, and refuses to contradict them. Check at least 5 specific facts.
- **Speed:** subjective wait versus a normal ChatGPT reply; any turn felt as slow, with its call count and size.

## Reference timings (engine only, this container, Python 3.12, SQLite 3.53)

Measured here on Python 3.12 / SQLite 3.53 with the finished bundle (15 runs each): in-process engine time is 3 ms for `look`, 5 ms for a committed `act`, 100 ms for `save`, 30 ms for `verify`. Wall-clock per `pg.py` call including interpreter start and imports is a median of about 54–57 ms (p95 61 ms). Re-measure with `python3 pg.py stats` on the real platform: tool-call round trips in ChatGPT's hosting environment are unmeasured here and are the unknown this playtest exists to find.
