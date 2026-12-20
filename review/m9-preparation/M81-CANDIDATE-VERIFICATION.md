# M8.1 candidate verification

**Recommendation: ready for ChatGPT’s independent execution.** The tested runtime is `710220324f0fe82dc4937451566adf61d05d7c84` with production `fbe67448a782baf2eb52989e0cd785230fa38815`, ancestry `3a47dcaf8419519dc8c88a67a2de53d12b268a18`, and enchantments `d34844d9b847041f482bd2f41362e920331c19c6`. Those heads matched the directive at fetch and at final comparison. The QA branch contains the fixture, verification tools and evidence. Production and candidate runtime files are untouched. This is local engineering evidence, with ChatGPT host execution and any approval still due.

[Native verification ZIP](m81-7102203/Caldris-M8.1-Synthetic-Verification.zip) · [SHA-256](m81-7102203/Caldris-M8.1-Synthetic-Verification.zip.sha256) · [Receipt](m81-7102203/receipt.json)

```text
bddccf069b6ba7004a63df8d2f9a7f4019c709be7f0c024a459c6c8fc31e5048
```

The outer archive contains the M8.1 reader, the inner native seed and receipt, source and catalogue pins, DM-only request templates, a player-safe sheet, and the frozen M8.0 QA reference. The packaged reader bytes were compared to the exact candidate checkout and to the native seed member by member. The build uses schema 8 with 43 fingerprinted runtime members. Inner SHA-256 is `a82741691dad39a32d156f455a0b27290a87a353a63a79ff35cfcc4f28d0a407` and the runtime fingerprint is `adf7f4f866c787edb56220f5448ab7b52c39164248c2a20b9188b5f71b247d91`. The seed reuses Alder Relay, with a natively confirmed Dwarf and Field Scholar plus explicitly synthetic prebound gear.

## Results

| Check | Observed result |
|---|---|
| Focused suites | 124 passed on Python 3.12.14 in 93.191 s and 124 on Python 3.13.5 in 96.334 s. Python 3.13 emitted six unclosed SQLite connection warnings. Includes the original candidate test coverage for malformed/partial early record, active encounter, early shape in current layout, absent new layout member, legacy controls, transactional guards, and the prior creature findings. Claude’s 420 full-suite passes per interpreter are developer-reported and were not rerun. |
| Exact packaged ZIP | Both interpreters independently opened the same outer and inner bytes with the packaged reader. Native checks observed +4 from the eligible ancestry/perk pair, refused wrong skill and unauthorized claim, halved an 8 HP cold component once, executed a legal bound hit, refused illegal anatomy, interrupted 120 seconds of work after 60 seconds, and replayed the receipt exactly after restore. The post-restore combined check had the same bonus. Player projections omitted the private sentinel and raw source. |
| Issue #17 | The frozen seed passed its separately published digest and original reader. M8.1 normalized exactly `spent=[]` and `burned=False` on the out-of-encounter creature sheets. All other actor document values and the initial resume record matched. The save advanced legally, re-exported as M8.1, restored into a fresh slot and returned the original turn receipt. Wrong digest and malformed-archive controls fail closed. Historical active encounter migration remains explicitly unsupported. The M7.2 staging control restored and the packaged original reader verified it. |
| Merewick | Used the original published A0.1 archive, created a progressed M8.0 save through the bundled reader, verified it on M8.1 and compared save identity, revision, clock, all actor records and inventory. A legal turn committed under M8.1. The published distribution and the original export were hash-checked unchanged. |
| Issues #15 and #16 | Recommend closing as verified fixed on this pin. The independent QA-006 replay matched the 5 damage melee baseline when thrown. For QA-007, the stronger and weaker salve and stride retained separate expiry and yielded powers **2 → 1 → 0** and **5 → 2 → 0** respectively. Issues remain open for the reviewer’s disposition. |
| Creature guards | The focused suites exercised pre-RNG anatomy refusal, creature DM-op classification, finite reward/harvest, ordinary Mend refusal on nonliving targets, typed terminal state, encounter continuity, venom settlement, and fractional movement. These regressions do not settle the pending Q-M8-12 reading for other out-of-battle turn riders. |

[Focused 3.12](m81-7102203/focused-py312.txt) · [Focused 3.13](m81-7102203/focused-py313.txt) · [QA runner 3.12](m81-7102203/qa-py312.txt) · [QA runner 3.13](m81-7102203/qa-py313.txt) · [Packaged checks and migration 3.12](m81-7102203/archive-py312.jsonl) · [Packaged checks and migration 3.13](m81-7102203/archive-py313.jsonl)

## Candidate readiness and limits

The [readiness overlay](m81-7102203/readiness.json) describes the candidate alongside the production ledger. Native confirmation succeeded for Beastkin, Dwarf, Fae-blooded, Orc, and eligible Mixed Heritage with one selected package. It preserved the legacy ancestry and did not change stat allocations, resources, copper, skills, affinities, perks, spells or XP for equivalent builds. Draconic, Elf, Halfling, Human and Riverborn each refused confirmation with the missing trait. Maneuver opposition still lacks the relevant ancestry scope integration. Both ancestry tables agreed byte-for-value on the tested pins, options and check terms. Consolidate those tables into one runtime source in a separately owned integration change.

All 10 mapped bindings execute on synthetic prebound equipment. The existing D08, reaction, hit/miss/crit, suppression and terminal controls passed. Steady Heart only supplies an unwired hook. There are zero enabled catalogue binding acquisition procedures and all 100 techniques remain staged. Of 150 original perks, 43 are complete, with 41 purchasable when eligible and two locked by unfinished prerequisites. The focused fixtures for ancestry and enchantment include Codex-authored logic and are developer evidence for those paths. A separate ChatGPT host run is required.

No high-severity blocker was observed for sending this exact fixture to ChatGPT. The current limitations are the five blocked ancestry packages, maneuver opposition, the staged production/enchantment paths, explicitly unsupported historical encounters, and unresolved player decisions. The previous host-fixture runner also marks fixed facilities, a persistent-opposition fixture, and real ChatGPT host execution outside its test scope. Python 3.13 cleanup warnings are a test hygiene finding. No merge, private campaign activation, M8 acceptance or formal M9/M10 gate occurred.

## Reproduce

The exact commands use a clean detached candidate worktree and a fresh output path for each run. The focused module list is `test_m8_ancestry_runtime test_m8_ancestry test_m8_integration test_m8_creatures test_m8_enchantments test_m8d_replay test_m8_portable test_m8_production test_m8_qa test_m7` with `PYTHONPATH=tests python -B -m unittest -v`.

```sh
python -B qa/m9/run.py --engine "$candidate" --commit 710220324f0fe82dc4937451566adf61d05d7c84 --scenarios acceptance host_fixture --out "$fresh_run"
python -B qa/m9/m81_probes.py --engine "$candidate" --out "$fresh_probes"
python -B qa/m9/m81_host.py verify --engine "$candidate" --out "$fresh_verify" --archive "$kit" --digest bddccf069b6ba7004a63df8d2f9a7f4019c709be7f0c024a459c6c8fc31e5048 --merewick "$original_alpha_zip"
```

[Acceptance output 3.12](m81-7102203/acceptance-py312.jsonl) · [Acceptance output 3.13](m81-7102203/acceptance-py313.jsonl) · [Expiry and creator probes 3.12](m81-7102203/probes-py312.jsonl) · [Expiry and creator probes 3.13](m81-7102203/probes-py313.jsonl)
