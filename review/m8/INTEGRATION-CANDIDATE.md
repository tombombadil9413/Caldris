# M8 integration candidate 2 (promoted)

> **Promoted 2026-12-20.** With the player's approval (DECISIONS.md, "M8.1 — bounded consolidation approval"), this exact candidate `7102203` was merged into `m8-catalogues` without changes to the runtime. See [M81-CONSOLIDATION.md](M81-CONSOLIDATION.md). The text below is the candidate record as reviewed.

2026-12-20 · prepared by Claude Code under spec/NEXT_CLAUDE_M8_SHARED_INTEGRATION.md (e043ad4) §1. This candidate is for independent review and a player-authorized disposition. It is **not** merged into `m8-catalogues`, and no Codex branch was altered.

## Exact composition

| Part | Commit | Notes |
|---|---|---|
| Production base | `fbe6744` on `m8-catalogues` | Candidate 1's base `0df4b50`, plus the C3b creature hardening (3a0e9bb) and the creature DM-operation classification (fbe6744). |
| Ancestry candidate | `3a47dca` (`m8-ancestry`) | Unchanged since candidate 1. |
| Enchantment candidate | `d34844d` (`m8-enchantments`) | Adds the Steady Heart scope hook (a) and the creature revision gate fix (ede0479). The latent revision conflict that candidate 1 reported is resolved by Codex. |
| Ancestry runtime, M8.1 layout, issue #17 | this commit | Described below. |

Candidate 1 (`e6d576b`) is kept in the history. The candidate merges `m8-catalogues` (19514af) and `m8-enchantments` (6391d77). Both merges were clean.

## Ancestry runtime

`engine/ancestry.py` is the runtime counterpart of Codex's `authoring/ancestry_program.py`. Its pins, lineage options, mixed-heritage rule and check scopes are the same. A test asserts that the two copies have equal `PINS`, `OPTIONS` and `CHECKS`.

| Path | Behaviour |
|---|---|
| Draft | The new optional field `ancestry_choices` must be a dict. A legacy synthetic ancestry refuses it ("legacy ancestry takes no choices"), so existing drafts confirm unchanged. |
| Confirmation | `ancestry.confirm` checks the pin and the origin allowlist, refuses a blocked package by trait name before asking for any choice, applies R-M8-11 and the lineage choices, then refuses a blocked *selected* package. It persists `ancestry_selection {package, heritages, choices}`. Ancestry changes no budget, resource, stat or copper value; a test compares each against the same draft on the legacy ancestry. |
| R-M8-11 | Mixed heritage needs two or more distinct established heritages and exactly one full package taken from them. Refused: a package outside the heritages, one heritage, duplicates, mixed heritage listed as a heritage, a blocked package, wrong package choices. |
| Blocked traits (fail closed) | draconic `scaled-extremities`, elf `twilight-sight`, halfling `small-passage`, human `acclimation`, riverborn `breath-control`. These packages cannot be confirmed, alone or as a mixed-heritage package, until each trait has a native consumer. The creator projection lists them as not selectable and names the trait. Executable today: beastkin, dwarf, fae_blooded, orc, and mixed heritage drawn from those. |
| Held-source resolver | `characters.trait_checks` resolves a claim whose source is the actor's own ancestry from the restored selection's package only. There is no cross-package stacking: the unselected heritage of a mixed character contributes nothing. A wrong skill, another package's purpose and a resistance scope in an active check are refused before any die, and the revision does not move. |
| "any" skill scopes | These are circumstance purposes (for example a scent or hearing check), not universal bonuses. **Review result:** they can be claimed only through `trait_scopes`, which `kernel.transact` already restricts to DM adjudication. A player claim is refused (tested). No further gate is needed. |
| Persistence and audit | `validate_actor` revalidates each authored selection against its pins and requires the stored form to equal the normalized one. A selection on a legacy actor is refused. Tampered choices, package or heritages, a removed selection, and an ancestry swapped to a blocked package all fail `portable.validate`. |
| Views | The player sheet shows the authored name, appearance, heritages, package, lifespan, confirmed choices, traits and limitations, as data and as plain text. No source fields leak. Legacy actors are unchanged. |

**Proposed for Codex:** retire the duplicated tables in `authoring/ancestry_program.py` and import them from `engine/ancestry.py`. The equality test guards the duplication until then. Not applied here, to respect module ownership.

## M8.1 layout and issue #17

- **Issue #17 (from Codex):** C3b (3a0e9bb) made `creature.spent` and `creature.burned` required without a build change, so the frozen M8.0 QA host seed (`m80-qa-host-seed.zip`, sha256 `56073561…`, from 80fdd4e) stopped restoring.
- **Fix: a versioned migration with strict new records.** This follows Codex's recommendation.
  - `BUILD` becomes `6.0-master-M8.1`, whose exact layout adds `engine/ancestry.py`. An M8.1 archive without it is refused.
  - M8.0 archives keep their exact M8.0 layout.
  - The M8.0 reader alone runs `creatures.upgrade_m80` before validation. It fills only the early shape, where both fields are absent, with `spent=[]` and `burned=False`.
- **Fail-closed cases** (tested):
  - The upgrade refuses if an encounter guard is active or a battle row exists ("early M8.0 creature records inside an encounter need adjudication").
  - A partial or malformed shape is left to strict validation and fails.
  - An M8.1 archive holding the early shape is refused.
- **Scope.** This is the minimum migration needed for a demonstrated case: a frozen QA fixture. It does not add legacy-migration functionality beyond that case.
- **Fixture.** The frozen seed and its receipt are copied into `tests/fixtures/`. The test restores the seed, advances the clock, validates, and re-exports under M8.1.

## Test change in Codex's file

In `tests/test_m8_ancestry.py`, the expected refusal for the elf changes from "ancestry traits await mapping" to "ancestry trait not yet executable: twilight-sight". The elf is still refused; only the reason has changed, from the staged gate to the per-trait gate. This is the only edit to a Codex-authored file.

## Regression (local container; not ChatGPT-host timing)

| Interpreter | Full suite | New `test_m8_ancestry_runtime` |
|---|---|---|
| CPython 3.12.3 | 420 OK (114.3 s) | 11 OK |
| CPython 3.13.18 | 420 OK (107.4 s), 50 ResourceWarnings (unclosed test connections) | 11 OK |

- **Focused suites, OK on both interpreters:** ancestry 6, integration 2, creatures 44, portable 2, M7 25, M8D candidates 7, M8D replay 1, enchantments 11.
- **Ledger:** `review/m8/gen_production.py --check` exits 0.
- **Mutation check.** Each of the following made the new tests fail:
  - disabling the selected-package gate;
  - disabling the early gate;
  - disabling the M8.0 upgrade.

## Shared-path review

Candidate 1's findings still apply: the pre-RNG anatomy check, the R-M8-10 terminal state, the R-M8-09 riders, per-component supernatural flags, armor resistance and persistence. One change: the latent creature-revision conflict is fixed in d34844d.

## Not yet in this candidate

- **Steady Heart hook (a).** Not yet consumed through `trait_checks` with the native cause (`supernatural_fear`).
- **Maneuver-opposition consumers.** Ancestry resistance scopes such as grounded stance and grip are not yet wired. Until they are, the resolver refuses them in active checks rather than applying them.
- **Thermal Shunt hook (b).** It needs a stable incoming component key (Codex note).
- **Blocked traits.** Each blocked trait needs a native consumer before its package can be selected.
- **Open questions.** Q-M8-12 and Q-M8D-01 to 03 are still recommendations, not approvals.

## Recommendation

Suitable for independent execution as the combined fixture. Do not merge into production until ChatGPT has executed it independently and the player authorizes the disposition. The A0.1 alpha kit is built on production `fbe6744` (M8.0) and is unaffected. A save from it restores on this candidate under the M8.0 reader.
