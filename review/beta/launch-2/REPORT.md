# Beta 0.1 launch candidate 2: launch-digest binding and final-package inputs (redacted)

Directive: handoff `d037308` ("ACTIVE FINAL BETA LAUNCH FOLLOW-UP"), Codex's review at `6a07d9b`, and the player's
Decision Resolution of 2026-12-21. This file holds **counts, digests and findings only**. The private baseline, the
staged world, the DM rulings and the private package are never committed. **The campaign is not active.** Only
disposable acceptance copies were activated.

## 1. Codex's activation finding: fixed

**Finding (confirmed and reproduced).** The activation statement bound the world, edition, manifest and save, but not
the launch request. So a request offering a subset of the origins, or carrying a different review, was authorized by
the statement the player had approved.

**Fix (`b004e48`).**
- The statement now names the SHA-256 of the exact canonical launch request (`launch_sha256`). That digest covers the
  origins and the review passes.
- The statement also lists the offered origins by name, ID and version, so the player reviews the origin selection in
  the text they confirm.
- `activation-statement` returns `launch_sha256` and the origins. The receipt records the same `launch_sha256`.
- `verify` and every trusted restore check that the receipt's `launch_sha256` equals the digest of the stored request.

Unchanged: the single reserved receipt, exact retry, conflicting-retry refusal, full rollback, the restore check, and
every earlier refusal. No schema change, no new engine module, no rule change.

**Regression.** New test `test_the_confirmation_binds_the_exact_launch_request`: an origin subset and a changed review
are each refused under the statement approved for the original request. The save stays inactive and unchanged.

## 2. Player rulings recorded (`BETA-LAUNCH.md` §4)

| Topic | Ruling | Engine effect |
|---|---|---|
| Scheduled world events | Settled by the creative author's private DM rulings, all 12 milestones | None; settlement inputs at the table |
| Quest deadlines | Existing automatic expiry, subject to the established narrative outcomes | None |
| Starting equipment | Creation coin only; equipment through play | None |
| Calendar | Existing continuous six-day week; lunar observances narrative | None |

Place extensions, workplace hints, and the character and adaptive tranches stay deferred.

## 3. Final-package inputs (`71876a2`)

`beta/build_private_package.py` takes two optional plan inputs. Both are checked, and nothing is built on refusal.
- **`launch`.** The reviewed launch request with Codex's independent critical review. It must equal the staged request
  in every field except `review`, and must carry two distinct passes. An origin subset or a changed manifest is refused.
- **`rulings` and `rulings_sha256`.** The private DM rulings, copied byte-identically to `dm-rulings/` and checked
  against the expected digest. They are a DM reference, not an edition amendment or native import.

Tests: 2 new tests on synthetic content only.

## 4. Candidate 5 distribution

Candidate 4 (`ca43451`, `66de84ef…`) carried the binding fix but not the package inputs, so it is superseded.
Candidate 5's runtime fingerprint equals candidate 4's, so the staged world stays valid.

| | |
|---|---|
| Archive | `Caldris-Beta-0.1-Host-Candidate-5.zip`, 585 members |
| SHA-256 | `553022980bcdc5eff6421e4722fae504130d6d9ea72122e0ba4e985785445fb7` |
| Source commit | `71876a2d541e0ae4615396d710c4cb55bc90903f` |
| Runtime fingerprint | `12e86ddd4365c984e24300e3ede16ed45d833ac393530790a41aedcf33b033d4` |

The build is reproducible. `review/beta/launch-*` folders are excluded from the distribution.

## 5. Real-world acceptance on the corrected runtime (disposable copy)

The world was re-staged with the corrected runtime: ready, the same manifest
`0fbc20f27a28a81c1f5886bebcbfd417843d29cc1c29b81b8546257e86056bb4`, and a receipt runtime equal to the fingerprint above.

| Step | Result |
|---|---|
| `activation-statement` | names the launch digest and lists all 12 offered origins |
| Origin subset under the approved statement | refused; the save stays inactive |
| Correct request | activated; 16 authored events armed |
| Creation, discovery and travel, check, milestone stop and settlement | pass, as in launch candidate 1 |
| Export, `verify-restore`, `verify` | pass; still active, with the same identity |

**Independent re-staging.** A fresh conversion and staging from the original baseline gives byte-identical
`envelope.json`, `launch.json`, `conversion-report.json` and `launch-edition-1.json`, and the same manifest. Only the
save archive differs, because every staging creates a new save identity. Because the statement names the save, the
statement presented to the player must come from the package actually delivered.

## 6. Regression

| Check | Python 3.12.3 | Python 3.13.18 |
|---|---|---|
| `verify_distribution.py --full`, run from the extracted candidate 5 | passed: 749 tests OK ([log](VERIFIED-py3.12.json)) | passed: 749 tests OK ([log](VERIFIED-py3.13.json)) |

749 = launch candidate 1's 746, plus the binding regression test and 2 package-input tests. Frozen kits, evidence and
fixtures are unchanged.

## 7. Coordination: final private package (Codex)

I have no Drive access, so I cannot retrieve the DM rulings or upload a package. Per the handoff, Codex stages and
builds the final package privately and reports its digest. Pins:

- **Distribution.** Candidate 5, built from `71876a2` with `beta/build_distribution.py`. Expected SHA-256 `55302298…5fb7`.
- **World.** `beta/convert_baseline.py` on the original baseline (SHA-256 `a12febae…6b65`), then `beta/stage_world.py`.
  Expected: ready, manifest `0fbc20f2…6bb4`, 1,442 content revisions, inactive.
- **Launch.** The staged `launch-edition-1.json`, with `review.critical` replaced by Codex's independent critical
  review. Pass it as the plan's `launch` input.
- **Rulings.** `Caldris-Beta-0.1-Private-DM-Rulings.json`, `rulings_sha256` =
  `f69b23798875822c5b2865514a1818350a320483af36382f60930e894804269d`.
- **Check before upload.** Run `BETA-LAUNCH.md` §3 steps 1–4 from the package alone. Then report the package SHA-256 and
  the `launch_sha256` from `activation-statement`. ChatGPT presents that statement, and only that statement, to the
  player.

My own private package (package-2) predates these inputs and carries the conversion self-check. It must not be used for
the real launch.

## 8. Backlog (not done; no other development)

- The refusal message for a wrong statement still reads "world, edition, manifest and save". It should mention the
  launch request. This is wording only; the check itself is correct.
