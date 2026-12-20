# Verified M8 synthetic host fixture

Prepared under assignment `419000e` against clean detached M8 head `1d2f4ec38440d28df19cb3bc51a1b415e97f0e12`. This is a disposable host-test kit for Alder Relay and Slate Landing. It bundles the native M8 save, matching reader, operating instructions, starting public projection and separate DM prompts. It uses synthetic data only.

- [Outer ZIP](host-fixture-1d2f4ec/host_fixture-0/Caldris-M8-Synthetic-Host-QA.zip) · [Published SHA-256 file](host-fixture-1d2f4ec/host_fixture-0/Caldris-M8-Synthetic-Host-QA.zip.sha256)
- [START HERE](../../qa/m9/host-fixture/START-HERE.md) · [Player starting projection](host-fixture-1d2f4ec/host_fixture-0/PLAYER-START.txt) · [DM fixture and eight prompts](../../qa/m9/host-fixture/DM-FIXTURE.md)
- [Native seed receipt](host-fixture-1d2f4ec/host_fixture-0/M8-synthetic-seed.receipt.json) · [Pinned run metadata](host-fixture-1d2f4ec/summary.json)

| Verified identity | Value |
|---|---|
| Outer bytes | 759,594 |
| Outer SHA-256 | `54b080d41ad0732a3a4f176f545d8cfb78542fbb056cee2b670be4ea1b9e3c1b` |
| Native seed SHA-256 | `56073561da56bf72e9e6fd424699cb992122f35caca80e6be847f67ef1e455d9` |
| Runtime SHA-256 | `c21871fabf12a6203f75436f4de81bea37ebc2745854199d1793c9a696929a50` |
| Runtime coverage | fingerprint version 1, 42 members, schema 8, build `6.0-master-M8.0` |
| Starting state | synthetic, revision 13, clock 0, no waiting decision |

## Executed verification

The inspected archive restored with its own matching M8 reader in a new directory. All behavior files bundled in the reader matched the pinned source bytes. The published run used Python 3.12.14 with SQLite 3.53.1, recorded 13 native authoring commits, 7 QA passes and 3 blocked observations, and issued 57 native CLI calls. One CLI call deliberately refused a legally scoped nonliving Mend attempt and left the revision and clock unchanged. The outer ZIP and inner seed digest were checked again after using disposable slots. [Event evidence](host-fixture-1d2f4ec/host_fixture-0/events.jsonl) · [Exact native requests and receipts, DM synthetic QA only](host-fixture-1d2f4ec/host_fixture-0/commands.jsonl)

The routine request resolved directly. The negotiable social request went through the native check and rolled a near success against DC 12. The consequential Lore check rolled an exceptional success. Practice initiative put Dane first and his unforced attack hit for 4 HP. These observed draws are examples of engine results and are not scripted requirements.

In the supported integration smoke, the portable project debited four material units once. The fixture ward expired at 60 seconds as the private barrier interrupted work at 60/120 seconds. A transferred save returned the same work receipt on exact retry and did not resurrect the ward. After private adjudication, both continuous and transferred slots produced the same remaining-work result. The transferred slot finished a standard two-item batch, and replaying the finish returned the same receipt and die. It subsequently travelled to the landing and refused ordinary Mend on the skeleton.

All six scoped C3a rider, grapple and restraint test methods passed in the reviewed M8 tree. These are focused suite replays, separate from the host smoke. The review pin distinguishes binding R-M8-08 clauses (a)–(e) from provisional C2 readings. [C3a test log](host-fixture-1d2f4ec/c3-regressions.log)

## Rebuild or take into ChatGPT

From the QA tooling checkout, run the following against a fresh detached M8 tree. The native exporter allocates a new save ID and archive metadata. Rebuilding creates a new digest and fresh engine draws, so use the committed binary to reproduce the exact opening save.

```sh
git worktree add --detach ../m8-host-engine 1d2f4ec38440d28df19cb3bc51a1b415e97f0e12
python -B qa/m9/run.py --engine ../m8-host-engine \
  --commit 1d2f4ec38440d28df19cb3bc51a1b415e97f0e12 --seed 907 \
  --scenarios host_fixture --out ../m8-host-evidence
python -B qa/m9/verify.py
```

Supply the actual ZIP to ChatGPT’s execution environment and supply the outer SHA-256 separately. A text-only connector result cannot serve as the binary test. Fixed facilities and persistent opposition were excluded from executable coverage. Negotiation uses the native scoped check against declared difficulty, with no second social roll invented. Actual ChatGPT execution and timing remain for the host trial. No formal gate or campaign was started. M11 remains suspended.
