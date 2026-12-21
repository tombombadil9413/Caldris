# M8 parallel integration gate, independent Phase 2 QA

**Disposition: hold for correction.** Phase 2 stopped after reproducing two high-severity findings. Acceptance review should use a corrected pin and independently rerun the blocked checks.

| Identity | Observed value |
|---|---|
| Governing directive | `652c020`, Phase 2 |
| Tested combined delivery | `c489119bec2e7993f5c48a35f4f7dcb9d84d0d53`, matched the published branch |
| Runtime | `bba82fa47ffbdea0b19f589e3544b6e352d56dd8`, the report's last engine commit |
| Histories | Both `86bf124d58dd0bc4edf94737e265ee8401f8d86f` and `c482aa37bb76512f95a04f86cb7679161e369a0f` are ancestors. Their common base is `8d5e4b90328de7d43299d6b83750a85ab3ad021b`. |
| Immutable outer ZIP | SHA-256 verified against the published digest `c59018a6bba5229beff25d8dc00bac7bfd8a56d1a66b5e979cbb2f297ec4e5c4`. |

## QA-P2-01 · High · Counterspell and Dispel bypass effective presence

**Expected.** R-M8-06 and the Phase 1 gate require actual observation, reach and legal targets before either side spends or rolls. A declared distance cannot establish physical co-presence. In particular a local active sense cannot observe an ongoing effect at a different place.

**Observed.** The actors occupied distinct pinned places, `fixture.place` and `fixture.place-b`. A manifested Counterspell with claimed distance 1 succeeded from the remote place via ordinary `kernel.transact`, drew two dice and spent 1 MP from the interrupted caster and 3 MP from the remote counterspeller. In a separate trial an Arcane mage activated Detect Magic in the remote place, used sight mode `sense` and claimed distance 1. Dispel drew two dice, spent 3 MP, and removed the other place's Barkskin. Both trials committed a new revision. Fixture setup established the two locations. The actions, payment, dice and effects used the integrated runtime.

**Cause.** `engine/atlas.py::check_action` checks ordinary cast targets and existing reaction shapes. Nested `counter` and `effect_id` produce neither relationship check. `engine/antimagic.py::prepare_counter` and `dispel` verify declared range and mode without resolving the relationship to the live caster or the effect's actual target or anchor.

**Correction and retest.** Resolve the counterspeller and live caster against effective presence before quote/payment/RNG. For Dispel, resolve the effect's actual actor, object or zone anchor as appropriate before accepting sensory reach or an attestation. Keep co-located positive controls. Exercise different place, incompatible travel presence, anchored persistent effects and valid bound-reservoir payment. Refusals must preserve both actors, the effect, revision, payment and zero draws.

## QA-P2-02 · High · Portable checkpoint omits captured-dose provenance reconciliation

**Expected.** B4 and the integration gate require each stored dose to represent actual paid final-quality MP. Save validation must reconcile the maker/project receipt and aggregate outstanding quantity across owners.

**Observed.** A deliberately malformed synthetic checkpoint used a standard Mana Crystal with valid potency and a nonexistent manufacturing project. The standalone `professions.audit_captured_doses` correctly rejected it as “capture has no paid manufacturing receipt.” The normal checkpoint accepted it through `portable.validate`, `portable.export`, and subsequent `portable.verified_restore` with the actual receipt. The restored dose then granted 12 MP to an empty Kindled recipient. This is an invalid-save acceptance finding. The test deliberately created the malformed state as an audit fixture.

**Cause.** `equipment.validate` checks source and per-unit potency. The function that reconciles paid provenance exists in `engine/professions.py` but has no production caller in the combined pin. In particular, the schema-11 path in `engine/portable.py::validate` invokes the antimagic and zone audits and omits capture reconciliation.

**Correction and retest.** Call the existing reconciliation audit from the correct shared checkpoint path once actor documents have been validated. Exercise absent maker/project, incomplete project, over-supply spread across owners, mislabelled quality and entry, legitimate split/transfer, and exact replay. Invalid restores must refuse with no destination. Verify capture, ritual and bound-reservoir accounting together through ticketed payment and trusted restoration.

## Reproduction and stopped checks

Run on the pinned combined runtime from the repository root.

```sh
PYTHONPATH=.:tests python3.12 -B review/m8/parallel/independent_probe.py
```

[Probe source](independent_probe.py) · [Recorded output](independent-evidence/blockers.json)

The independently run Python 3.12.14 kit verifier completed successfully before shutdown. It reported 69 bundled scripted tests passing, both frozen M8.2 holds and M8.3 ward migration scenarios passing, both prior readers refusing schema 11, and success in its native workshop, area-dose, ritual/reservoir and Clear Thought scenarios. The outer checksum and source generation pin check passed. I stopped the independent Python 3.13 kit run and both full suites under the Phase 2 high-finding rule. A separate byte-for-byte packaged-runtime comparison, named #17/#18 reproduction, broader independent seam and scale coverage, and both full-suite results remain open. The successful kit scenarios did not cover the acceptance blockers above. No engine, catalogue, candidate artifact or production branch changes were made. [Independent Python 3.12 kit receipt](independent-evidence/kit-py312.json)
