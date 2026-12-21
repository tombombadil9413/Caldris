# Stream A round-two completion report (Claude)

**Spec:** `spec/M8_PARALLEL_ROUND_2.md` at `6f6bd7c`, Stream A. **Rulings:** A1–A11 at `9f13ff7`, all approved.

**Branch:** `m8-completion-claude`, continued from `271e3b7`. Not merged with Codex's branch. Production is
unchanged: M8.2 `90a73ec`. Nothing here is promoted.

**Runtime head:** `d9c49a9` (engine and tests). The documentation and evidence commit follows it.
File digests: [claude-r2-evidence/runtime-identity.json](claude-r2-evidence/runtime-identity.json).

**Layout:** one revision, schema 11, build `6.0-master-M8.4` (INTERFACES A-I5). Historical readers: `(M8.3, 10)` is
upgraded; the round-one runtime refuses schema 11 cleanly and writes nothing
([prior-reader.json](claude-r2-evidence/prior-reader.json)). Frozen inputs are unchanged: kits, `m82-holds.zip`,
checkpoints; `m83-ward.zip` (`04a4e987…`) is new, written by `271e3b7`.

## Family delta (ledger tool, scratch output; shared ledger not rewritten)

Row-level evidence, with pins, blocked facets and tests:
[claude-r2-evidence/ledger-delta.json](claude-r2-evidence/ledger-delta.json) (20 rows).

| Family | Before (`271e3b7`) | After (`d9c49a9`) |
|---|---|---|
| Spell | tested 117, ready 8, staged 195 | tested 131, ready 8, staged 181 |
| Perk | tested 73, locked 8, partial 14, pending 33, blocked 22 | tested 76, locked 5, partial 15, pending 32, blocked 22 |
| Every other family | — | unchanged |

Staged spell work groups: S-AREA 61→56, S-RITUAL 58→54, S-PERSIST 33→31, S-ANTIMAGIC 8→5; the others unchanged.

## Coverage by ruling

"Executable" means a native action consumes the pinned row with tests. "Gated" facets are refused before payment
or dice and are listed in the row's `blocked` entry.

| Ruling | Executable | Partial / gated | Commit |
|---|---|---|---|
| A1 ritual | `ritual` op (begin / continue / cancel): full pre-commencement probe, quote reserved, timed activity, revalidated completion paying once, interruption releases; battle start interrupts; kernel lock on other actions. Rows: Accelerate Recovery, Tissue Renewal, Accelerated Regeneration, Restoration | Site/material prerequisites DM-attested (`SITE`); damage does not auto-interrupt (Q-R2-02); time passing elsewhere interrupts (Q-R2-01) | `d890c5d` |
| A2 zones | `engine/zones.py`, `zone_exposure`: Firestorm, Solar Furnace, Fire Vortex, Sandstorm, Northern Gale | Geometry facets, sight, movement; Wall of Flame, Thunder Barrier, Cyclone, Crown of Tempests staged (Q-R2-11); Force Cage blocked | `728e382`, `d9c49a9` |
| A3 anti-magic | pinned `effect_basis`; Dispel (tier ≤ III), Greater Dispel (≤ V), Counterspell (validated before any RNG, both pay); one attempt per dispeller per effect until a DM-recorded change; observation by active sense or DM | Legacy effects fail closed; counter only on the single-target cast path (Q-R2-04) | `5d70ae8` |
| A4 minors | All 40 cosmetic minors in battle without consuming the action | — | `cb9dbaf` |
| A5 | Fire Shield retaliation 1d4 (refined 1d6), first qualifying hit per battle round, harm terms before RNG; Thunderclap −2 hearing for one round | Reach contact and out-of-battle retaliation gated (Q-R2-06); Flare staged (Q-R2-07) | `90f3a5e`, `4faf035` |
| A6 | Reviewed digest-pinned `ANIMAL_ELIGIBILITY` (100 rows; wolf ordinary, Elder Treant no); Animal Vigor | 30 marginal rows refused as ambiguous (Q-R2-08); Animal Scout, Beast Rapport, Calm Animal staged: no effect consumer (Q-R2-09) | `041be6e` |
| A7 | Linked-check path (subject, skill, context, non-stacking, one-use consumption); Natural Splint | Workpiece rows need Codex's production subject (A-I7) | `e387e39` |
| A8 | Rest recovery benefits reserved per uninterrupted 8 h block, dice once at completion, inside the injury limit and D02 ceiling | — | `d890c5d` |
| A9 | Restoration: one structural or catastrophic injury on typed DM feasibility (`reconstructible`) | Restoration's mastered second impairment; Regenerate (no missing-limb record); Codex items | `d890c5d` |
| A10 | Well Read ×1.25 on independent/incomplete spell study; Experimental Mind and Master Researcher acquirable through their magical facet only | Nonmagical study, Polymath scope, Perfect Understanding's recipe facet (Codex) | `cb9dbaf` |
| A11 | Already met: Glacial Spear cold only, no penetration on Ice Prison; Comfort reduces pain-related checks only | — | (no change) |

## Tests

**Focused, per family, during work:** all passing at each commit.

New or extended modules:
- `test_stream_a_rituals.py` (13);
- `test_stream_a_antimagic.py` (10, including the M8.3 fixture layout test);
- `test_stream_a_zones.py` (5);
- `test_stream_a_spells.py` (Fire Shield, Thunderclap, Natural Splint, minors in battle);
- `test_stream_a_perks.py` (A10);
- `test_m83_features.py` (A6 controls and pin coverage);
- version pins updated in `test_m83_features`, `test_m5`, `test_m7`, `test_m82_limited_use`.

## Regression

Full discovery from `tests/` on a clean worktree at `d9c49a9`:
- Python 3.13: 557 tests, OK ([full-py313.txt](claude-r2-evidence/full-py313.txt));
- Python 3.12: 557 tests, OK ([full-py312.txt](claude-r2-evidence/full-py312.txt)).

The family-boundary run at `5d70ae8` (after A3) had 5 errors, all in `test_m7` (a schema 10 connection pin and
the schema 8 simulation's table list); they were corrected in `90f3a5e`. The run at `728e382` passed (556).

## Interfaces and questions

- Interfaces: CLAUDE-INTERFACES.md A-I5 (layout), A-I6 (ritual reservation for B11 `free_mana_ceiling`), A-I7
  (linked checks and the workpiece subject), A-I8 (new action fields).
- Questions: CLAUDE-DECISIONS.md Q-R2-01 … Q-R2-11.
- Codex B11/B12 requests not yet dispositioned here: Endurance VIT reconcile, Mirror Guard disadvantage on both
  attack paths, Clear Thought reaction, kernel routing of facility DM actions, `BOUND_CHARGE_V1` terminal timing.
  These touch Stream B modules or need Codex's adapters; they are left for the consolidated integration review.

## Stop

Stopping here for the consolidated integration review. No production promotion.
