# M8 independent Phase 2 retest

**Acceptance recommendation: hold 06010fc.** The original reproductions now pass, but the same effective-presence rule still fails on the Arcane Seal object anchor. Phase 2 stopped under the high-finding rule in 652c020. [Original report](https://github.com/tombombadil9413/Caldris/blob/fda6cfb/review/m8/parallel/INTEGRATION-INDEPENDENT-QA.md)

## Pins and artifact

- Delivery tested on an independent branch from 06010fcc85aec51476457d9561c480acf8b241b1. Last engine change 7c31d0d61e7b1fa8d652844d0cec43585bb0ef03. The corrected delivery retains c489119 and both exact Stream A and B parents in the integration merge.
- Corrected kit SHA-256 matched 1af01c76bfee59b3c3a548509e3fae42062b0335275ac38dde8bc2c641c3d8f8. All 518 packaged runtime files matched 26bafbde04ad33f21a93dc667b5045f68b24525e byte for byte, excluding the documented planning directory. All 45 files in each prior reader also matched its pin. The five original spell, perk, enchantment, equipment and addition source archives were unchanged relative to the common development base. [Identity evidence](independent-evidence-2/identity.json)

## Original reproductions

Ran the original probe from fda6cfb independently on the corrected runtime with Python 3.12.14.

| Finding | Observed retest |
|---|---|
| QA-P2-01, Counterspell and affected-character Dispel | Both cross-location requests refused with “different locations,” zero RNG draws, zero revision change, and zero MP spent. The remote Barkskin remained active. |
| QA-P2-02, unpaid captured dose | Checkpoint validation refused the deliberately invalid synthetic dose with “capture has no paid manufacturing receipt.” This reproducer stopped at validation. |

[Recorded original-probe retest](independent-evidence-2/original-probes.json)

## QA-P2-01 remains open · High · Arcane Seal uses the wrong Dispel anchor

**Expected.** Arcane Seal remains on the closed container. Dispel must verify effective presence with that container before payment or RNG. Co-location with the caster does not establish access to the object after the caster leaves.

**Observed.** The synthetic chest and seal remained in fixture.place. The sealer and dispeller were in fixture.place-b. A DM-adjudicated Dispel with a claimed distance of 1 succeeded, drew two dice, spent 3 MP, advanced the revision by one and removed the chest's seal bonus. The same-place positive control successfully removed the seal. Fixture setup moved the two actor documents to a separately pinned place. Actual seal and dispel resolution used native transactions.

**Cause.** The anchoring function in engine/antimagic.py resolves a fixed zone anchor and otherwise checks against the effect's target. Arcane Seal stores the caster as its effect target while binding the corresponding feature to the container. The fallback follows the caster instead of the container.

**Correction and retest.** Resolve the seal feature and its subject container as the authoritative anchor. Check its effective location before sensing, payment, action use or RNG. Reject a missing or inconsistent required anchor. Test both directions after separation. The sealer-side dispeller must be refused with zero draws, no debit and an unchanged seal. The container-side dispeller must be able to succeed while the sealer is elsewhere. Retain creature and zone controls, receipt replay checks and authority checks.

Run the probe from the QA worktree.

    PYTHONPATH=review/m8/parallel:.:tests python3.12 -B review/m8/parallel/independent_seal_probe.py

[Probe](independent_seal_probe.py) · [Recorded result](independent-evidence-2/seal-probe.json)

## Suspended checks

I stopped the full Python 3.12 and 3.13 suites and corrected kit verification after confirming the high finding. The Python 3.12 kit reached its bundled scripted scenario stage but had not issued a final receipt. Python 3.13 kit verification had not started in the sequential run. The full dual-version suites, completed corrected kit scenario runs, individually reproduced #17/#18 migrations, broader native seam verification and scale benchmarks remain open for a new corrected pin. Production, the integration branch and the immutable kit were left untouched.
