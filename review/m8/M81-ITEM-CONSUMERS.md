# M8.1 item consumers

**Recommendation: send this candidate to ChatGPT for independent execution.** Runtime `1a5012951e366d508d88a02b4370c025d635a6e0` starts from consolidated `bb704521c6d6753ed2483451b7cd5a1342ddb625` on `m81-item-consumers`. Production promotion still requires player disposition.

[Native verification ZIP](item-consumers/evidence/Caldris-M81-Item-Consumers.zip) · [SHA-256](item-consumers/evidence/Caldris-M81-Item-Consumers.zip.sha256) · [Receipt](item-consumers/evidence/receipt.json)

```text
2ef6943709d244d7d7e3024dd5f0ed0c9093d84f092e2a530d62858b36cc2c35
```

## Delivered effects

| Binding | Consumer | Reviewed synthetic vessel |
|---|---|---|
| Steady Heart | The native pinned Wight fear resistance supplies trusted supernatural provenance and adds +2 through the common resolver. A generic fear check or an unauthorized nested claim is refused. Two legal worn fixture lots contribute one +2 bonus and reserve both loads. Quiet Mind’s identical magical-fear enhancement shares that maximum, with independent duration. Broader resistance and authored perk effects retain their own scopes. | Work tunic, torso |
| Deflection Band | One declared physical attack, including an eligible physical-resolution damaging spell and a creature’s physical attack, permits +2 Defense. The bearer spends the native reaction and one owned lot charge; a miss still spends it. An innate attack resolved against magical resistance is refused before its roll/payment. | Work gloves, gloves slot |
| Ward of the Last Breath | The first eligible worn ward on a living bearer entering a survivable dying state uses one charge and sets stable at zero HP. The birth of a survival timer, HP recovery and reaction use are all avoided. Equipping while already dying, natural expiry, nonliving terminal states and instantaneous death cannot invoke the ward. | Travel cloak, shoulders |

The shared changes are confined to `bindings.py`, `characters.py`, `creatures.py`, `encounter.py`, `equipment.py`, and the kernel’s item-claim DM gate. The candidate uses the existing lot energy record. It has build `6.0-master-M8.1`, schema 8, 43 fingerprinted files, and fingerprint `5088dbd786187b552df8bb74a119b018038a7c1d72faac46306f97288a1a9cc6`. The existing M8.0 and M8.1 reader controls remain part of the regression. Use the bundled candidate reader for newly bound fixture saves. Initial charge is zero, recharge projects elapsed intact/inactive world time at the authored 8h/24h intervals up to the exact cap, and condition changes settle at their boundary. The charge records and original response survive restore and exact retry. A suppressed binding cannot claim or trigger an effect. The candidate introduces no generic activation or automatic re-enabling of suppressed event bindings.

## Limits

Thermal Shunt remains staged. The present reaction request names the binding lot and source, and the call site exposes a **set of damage kinds**. Two simultaneous fire components collapse to the same kind. Applying resistance to that kind would halve both. A future interface could carry an explicit stable component key fixed before RNG, or permit only events with exactly one eligible fire component and refuse every ambiguous event. Either path must retain D08’s single resistance trait after relevant DR and address the applicable physical, spell and creature paths before native readiness is claimed.

The regenerated candidate ledger records 13 synthetic-prebound executable effects, 87 staged effects, and 100 staged binding techniques with zero catalogue acquisition. The authored source digests and exact accepted cases are in the [item ledger](item-consumers/evidence/item-ledger.json) and [summary](item-consumers/evidence/readiness.json). No new scope equivalence, facility, reservoir, acquisition, broad enchantment activation or game ruling is introduced. Q-M8D-01–03 and Q-M8-12 remain open.

## Reproduce

The ZIP uses the approved frozen Alder Relay M8.1 verification fixture and contains the exact runtime reader, starter, protocol, source pin and native receipt. The builder does not write to the source fixture or runtime checkout. On a clean detached checkout use:

```sh
python -B -m unittest discover -s tests
python -B review/m8/ledger.py "$candidate_ledger_out"
python -B review/m8/item-consumers/build_kit.py verify --engine "$candidate_checkout" --pin 1a5012951e366d508d88a02b4370c025d635a6e0 --archive "$downloaded_kit" --digest 2ef6943709d244d7d7e3024dd5f0ed0c9093d84f092e2a530d62858b36cc2c35 --out "$fresh_verify"
```

[Exact packaged 3.12](item-consumers/evidence/kit-py312.json) · [Exact packaged 3.13](item-consumers/evidence/kit-py313.json) · [QA-006/007 3.12](item-consumers/evidence/qa-py312.jsonl) · [QA-006/007 3.13](item-consumers/evidence/qa-py313.jsonl)

## Verification results

| Evidence | CPython 3.12.14 | CPython 3.13.5 |
|---|---:|---:|
| Full suite on exact clean runtime | 431 passed, 363.371 s | 431 passed, 370.008 s |
| Focused item, ancestry runtime, integration and portable suites | 37 passed, 36.133 s | 37 passed, 39.398 s |
| Exact packaged reader and fixture | Pass | Pass |

The focused command was `PYTHONPATH=tests python -B -m unittest -v test_m81_item_consumers test_m8_ancestry_runtime test_m8_enchantments test_m8_portable test_m8_integration`. Python 3.13 emitted 25 unclosed SQLite connection warnings in the full run. The exact package verified the DM-only fear claim, physical attack and natural creature attack, magical creature refusal, real timed charge accrual, the living Ward transition, and save/restore with an exact prior-turn retry on both interpreters. The focused/full suites exercise the eligible physical spell, missed attack, reaction budget, same-capability stacking, breakage, legal partial repair, source and slot controls, terminal state and legacy archive validation. The unchanged independent QA runner reproduced QA-006/007 on both interpreters. All results are local developer evidence.

[Full 3.12](item-consumers/evidence/full-py312.txt) · [Full 3.13](item-consumers/evidence/full-py313.txt) · [Focused 3.12](item-consumers/evidence/focused-py312.txt) · [Focused 3.13](item-consumers/evidence/focused-py313.txt)
