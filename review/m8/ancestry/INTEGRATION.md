# M8C ancestry integration proposal

Branch `m8-ancestry`, directive `3cae554`, fork base `9c749fd`. Latest authority inspected is `702713b` on `m8-catalogues`. Master XIV–XV and D14/D15 govern creator boundaries. The shared contract file was absent when this proposal was prepared. This branch leaves all shared files and the independent QA branch untouched.

[Exact source and facet matrix](FACETS.md) · [Isolated program](../../../authoring/ancestry_program.py) · [Developer tests](../../../tests/test_m8_ancestry.py)

## Proposed hook points

| Native boundary | Requested hook and validation |
|---|---|
| Editable creator and choices | Permit an optional ancestry-choice document separate from culture, aptitude, allocation and origin asset selection. Legacy fixture ancestries continue with no added required field. Choices are editable in a draft. A preview should identify incomplete choices without writing an actor. On ancestry or package change, make obsolete choices visible for correction rather than silently transferring them. |
| Preview and confirmation | Pass the exact selected ancestry record and the origin’s existing ancestry allowlist into `select`. Confirm only with the existing native budget and guard checks. Persist the ancestry reference and fixed choice data in the same transaction as confirmation. The module returns an immutable normalized selection and contributes no attributes, ranks, XP/SXP, perks, affinities, resources, gear or currency. |
| Mixed heritage | Persist distinct established heritage IDs and one complete package, including that package’s normal choices. Proposed validation interprets the package as one of the selected heritages. The origin allowlist governs the top-level ancestry. No new origin restrictions on an individual heritage are inferred. Keep this reading explicit during shared contract review. |
| Audit, restore and readiness | Validate the exact ancestry and heritage source revisions and normalized persisted choices on the shared save paths. A mismatch fails closed. Consumers use the pinned revision, never the latest head in place of a saved revision. Keep staged gates until consuming hooks and required native capabilities are verified. Leave old fixture saves valid and preserve existing fingerprints/readers. |
| Shared checks and stacking | Map a native, engine-validated or scoped DM circumstance to one narrow purpose carried by the existing check contract. Pass skill and purpose to `check_contribution`. It yields ancestry provenance, scope and magnitude, or no contribution. The shared resolver owns feasibility, final totals, stacking and any competition with perks, spells, items or doses. Never accept an ancestry purpose from a player-side integer bonus or infer it from prose. |
| Player projection | Use `player_view` and `player_text` with the viewer’s validated selection. Return exact public source text and selected choices. Lean on the native draft/confirmed projection to enforce audience and scope. Do not expose raw source records or the DM’s context. |

The proposed module lives outside the `engine/*.py` export glob because the current restore reader enforces a static runtime-member list. When the shared owner approves runtime integration, install the ancestry module at the agreed runtime path and update the versioned portability contract together. Avoid publishing a bundle with an extra runtime file that its own reader would reject.

## Verification and remaining gates

The isolated developer tests cover all ten source digests, 16 positive typed scopes, multiple negative and wrong-skill controls, selected package limits, revision integrity, read-only projections, and verified restore with the current staged gate and legacy creator intact. Ancestry packages have no authored maxima or budget adjustments. No generic derived-stat modifier was added.

Native creator edits, confirmation, audit of persisted selections, action retry, stacking, source-controlled sensory/physiology consumers and a combined executable fixture depend on the shared contract. They remain pending. Independent acceptance belongs to ChatGPT; shared integration review belongs to Claude. The anatomical pre-roll correction stays with Claude. M11 remains suspended.

```sh
python -B -m unittest discover -s tests -p test_m8_ancestry.py -v
python3.13 -B -m unittest discover -s tests -p test_m8_ancestry.py -v
```

The full branch suite at this proposal passed 351 tests under Python 3.12.14 and 351 under Python 3.13.5. The 3.13 run emitted unclosed SQLite connection resource warnings in the branch suite. The ancestry-focused suite passed five methods on each version, including archive restoration and the unchanged staged creator guard. [3.12 log](tests-py312.log) · [3.13 log](tests-py313.log)

```sh
python -B -m unittest discover -s tests
python3.13 -B -m unittest discover -s tests
```
