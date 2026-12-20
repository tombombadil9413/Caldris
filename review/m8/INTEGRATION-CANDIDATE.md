# M8 integration candidate 1 (detached, not production)

2026-12-20 · prepared by Claude Code under spec/NEXT_CLAUDE_M8_SHARED_INTEGRATION.md (e043ad4) §1. This candidate is for independent review and a player-authorized disposition. It is **not** merged into `m8-catalogues`, and neither Codex branch was altered.

## Exact composition

| Part | Commit | Notes |
|---|---|---|
| Production base | `0df4b50` on `m8-catalogues` | Includes R-M8-09 (3f9fa16, 5b494fb), R-M8-10 (48dfee1), the §1 follow-ups and the A1/A3/A5 amendments (649db2f), and the ChatGPT alpha-track decision (2e405b0). |
| Ancestry candidate | `3a47dca` (`m8-ancestry`) | Merged without textual conflict; isolated under `authoring/`, not exported. |
| Enchantment candidate | `af0488a` (`m8-enchantments`; native code `dc1b836`) | Merged without textual conflict; touches the shared `encounter`, `equipment`, `bindings`, `professions` and `catalogue_integration` modules. |
| Integration tests | this commit | `tests/test_m8_integration.py` (2 tests), developer evidence only. |

The newer `m8-enchantments` head `bd626f4` adds only the tranche-3 directive, so the code is identical to `af0488a`.

## Regression (local container; not ChatGPT-host timing)

| Interpreter | Full suite before the integration file | Focused: integration / enchantments / ancestry |
|---|---|---|
| CPython 3.12.3 | 395 OK (107.2 s) | 2 / 9 / 6 OK |
| CPython 3.13.18 | 395 OK (107.5 s) | 2 / 9 / 6 OK |

Production alone runs 380 tests, OK on both. On 3.13 there are ResourceWarnings for SQLite connections that tests leave unclosed: 48 on production and 54 on the candidate. There are none on 3.12 and no failures.

## Shared-path review against current production

| Path | Finding |
|---|---|
| Pre-RNG anatomy (08(c), e898920) | Preserved. `harm_for` still runs before `consume_turn`. Binding components share the declared harm terms, so an acute wound on a nonliving body is still refused before any die (Codex's Consecrated Edge test). |
| R-M8-10 terminal state | Preserved. A bound radiant component on the final hit reaches `destroyed` with no survival row, and a further attack on the remains is refused before any roll (`test_bound_component_reaches_the_typed_terminal_state_and_stops_there`). |
| R-M8-09 riders, venom, movement | No overlap: the enchantment code does not touch `on_hit`, rider lifetimes, venom or `move`. Its `physical()` edits sit between the attack roll and `damage()`. |
| Per-component supernatural flags and D08 | `supernatural` becomes a per-component list when binding components exist, as R-M8-04's contract expects. Mundane protection is preserved (Codex's wraith test). |
| `damage()` armor resistance | `primary_armor` returns `{}` without torso armor, so creature targets are safe. A bound armor resistance and a P3 resistance effect both add the one D08 `resistant` trait, which never stacks. |
| **Latent conflict: amended creature revisions** | `equipment.weapon_target_family` returns None for any creature revision other than 1. Today this changes nothing: the four reviewed revision-2 rows keep v1's category, life and intelligence, and none is wildlife, giant fauna or undead (`test_amended_creatures_classify_by_their_pinned_category`). A future reviewed amendment would silently lose its family, though. **Proposed resolution (Codex's module):** drop the `version != 1` gate and rely on `creatures.source`, which already accepts only pinned v1 rows and pinned reviewed amendments. Not applied here, to respect module ownership. |
| Perk resolver | Unaffected. No enchantment path calls `trait_checks`. Scoped item claims wait for M8D-SHARED-CONTRACT.md. |
| Persistence | Restore and audit tests pass on both interpreters. No runtime file is added, so the layout is unchanged. |

## Not yet in this candidate

- **Ancestry runtime integration.** This is the creator choice, native confirmation, the persisted selection, the held-source resolver, views and audit. It needs the layout revision that adds `engine/ancestry.py`, and is next, as a separate commit on this candidate.
- **Scoped item claims, facility and reservoir hooks.** Their contract is in `review/m8/M8D-SHARED-CONTRACT.md` on `m8-catalogues`.

## Recommendation

Suitable for independent execution as a combined fixture once the ancestry runtime commit lands. Do not merge into production until ChatGPT has executed it independently and the player authorizes the disposition. The latent revision gate should be fixed on `m8-enchantments` first.
