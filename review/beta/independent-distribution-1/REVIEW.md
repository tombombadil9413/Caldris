# Beta 0.1 host candidate 1 independent review

Handoff `ed6b3ecde00d9c02f7f85a14aa375ac53d0da7db`. Delivery `455f3ca6a511139752b86ea43c7ba7a47bc75a35`. Packaged source `f2938f7e81d284ebadcc6b9b04ec25b37e1c4590`. Build `6.0-master-M8.4`, schema 11.

## Recommendation

Use candidate 1 for isolated setup and workflow testing. Hold final acceptance of issue #19 pending a verified correction to partial-write recovery and closure of the prior visibility and portable-import review findings. Full-world gameplay readiness remains open pending independent examination of the private creative baseline and native launch conversion. The campaign remains inactive.

## Candidate identity and workflow

- The delivery checksum matched. A clean rebuild from the source pin matched the delivered archive byte for byte. The ZIP SHA-256 is `8c40caaf75901472ff08e79c98c76f7832facf818d185fead47007259a5bdc3d`. The 580 members consist of the manifest and 579 listed payloads. The installed verification checked the complete payload list, every digest, and runtime fingerprint `20311f187be77bd82c7f8b28eafb138d9b165f8bddd9b94a8da4a7766a585585`.
- Local host self-tests verified report creation, exact replay, replay after trusted restore, an unchanged gameplay database, and download-only packaging explicitly marked as transient. A local writable folder and a restarted process establish local storage behavior. Cross-chat readback and interaction latency on the actual ChatGPT host remain unmeasured.
- The public staging fixtures exercised a ready origin, an unexecutable ancestry, a changed catalogue pin, and a mismatched launch manifest. The independent restore probe checks SQLite integrity and compares the logical database after trusted restore, accounting for the required session epoch rotation. It uses fixtures throughout.

The targeted suite passed 43 tests each on Python 3.12.14 and 3.13.5. The independently extracted distribution passed the full suite on Python 3.12.14 (731 tests in 556.274 s) and Python 3.13.5 (731 tests in 590.395 s). [Full-suite evidence](evidence/full-suites.json). [Targeted and native probe evidence](evidence/targeted-and-probes.json)

## Issue #19

A benign destination failure during the Markdown write leaves the JSON sidecar on disk. The original request returns its portable fallback. A subsequent exact retry claims the report is saved while the Markdown file remains missing. Reproduced through the installed native CLI on both interpreters, with game state unchanged. Require both files before a persistence acknowledgement and test recovery through an exact retry and portable refile. The successful control path continues to preserve a pending decision and replay after trusted restore.

The prior static review's player-context projection and portable-import validation findings remain open. The delivery adds host and download routing but leaves the affected mechanisms in place. The trailing-space discrepancy in descriptions also persists and remains minor. [Prior independent issue #19 findings](https://github.com/tombombadil9413/Caldris/blob/d451c7b66e4a76d46730bd7bc99763f396e551d7/review/m8/beta-0.1-intake/REVIEW.md#issue-19)

## Private world integration

ChatGPT recorded successful source recovery. The original archive has yet to arrive in the developer workspace. This prevents independent source attestation, an audit of native world and opening dependencies, verification of Claude's conversion, and an actual-world import. The remaining handoff is a private transfer of `Caldris_6.0_DM_Creative_Baseline_v1.0.zip`. The published handoff identifies it as 223,937 bytes with SHA-256 `a12febae5c51bf4e7f7409716848dd1dd7e8bcba97cd2e6d8ef19cdc05e26b65`. Once transferred, verify all 17 listed member digests, run the native validation against the reviewed edition, audit the opening references and review the native conversion in a separate inactive database. The list of supported ancestries and catalogue entries is a dependency control. Its impact on the actual opening remains to be measured. [Private-source handoff](https://github.com/tombombadil9413/Caldris/blob/ed6b3ecde00d9c02f7f85a14aa375ac53d0da7db/review/CHATGPT-DEVELOPMENT-HANDOFF.md)

## Reproduction

Run the rebuild from the delivery checkout. Run the remaining commands from a freshly extracted archive. Set `qa_dir` to the absolute directory containing this review. Repeat with Python 3.13 and a fresh workspace.

```sh
python3.12 -B beta/build_distribution.py f2938f7e81d284ebadcc6b9b04ec25b37e1c4590 "$(mktemp -d)"
test_root=$(mktemp -d "$(dirname "$PWD")/beta-qa.XXXXXX")
python3.12 -B beta/verify_distribution.py --full --workspace "$test_root/host"
PYTHONPATH=.:tests python3.12 -B "$qa_dir/native_bug_probe.py" "$test_root"
PYTHONPATH=.:tests python3.12 -B "$qa_dir/synthetic_stage_restore.py"
```

The bug probe records the retry result as two booleans so it can also measure a corrected delivery. A conforming retry must never report a saved file while the Markdown file is missing.
