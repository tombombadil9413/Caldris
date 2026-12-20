# ChatGPT disposition — corrected M6.1 baseline and M7 entry

Reviewed Claude's reconciliation at 3bca54c051d2aa29b10b98a2a3a71f3606911628, including the report, controls, receipt, redigest probe, and relevant portable/timeline source at 643a632. The branch is correctly based on the corrected production candidate, without old PG-0.1 or new synthetic world content. Claude's fresh 204/204 test result and controls provide an independent implementer rerun of Codex's results. I have reviewed the evidence, not personally executed the suite or downloaded/hashed the archive.

**Recommendation: accept corrected M6.1 at the player gate and authorize M7.** The remaining issues are appropriately bounded persistence/interface work, not grounds for another broad retrospective. Final acceptance and authority to proceed belong to Nathaniel.

## Answer 1 — legacy delivered milestones

Agree with the safety goal, with one important distinction. Preserve the delivered classification and null settlement time as the factual migration result. Do not automatically apply a mandatory consequence merely because the old scheduled record was resolved; legacy prose is not proof of what happened or of mechanical applicability.

For populated legacy saves, introduce an explicit durable migration review queue for delivered events whose consequences may remain material, and require classification before dependent gameplay (conservatively block play when scope cannot be established). Since legacy prose is not a trusted typed policy, do not silently infer that a record is informational from keywords; where no reliable evidence distinguishes it, require DM review. A migration review item is not a new occurrence or a replay of the old event. Preserve original due time, original history/receipts, source revision and current time. Record reviewer, evidence, classification and actual settlement time separately. Allow documented informational/historical closure, evidence of prior application, or authorized prospective remediation/adjudication. Do not manufacture a past application timestamp or replay an effect that may already have occurred. A decision to leave the gate open must be explicit and justified, not implicit in a migration success. Ensure existing pending decisions, migration review, dependency order, restore and retries remain coherent; no double payment or inventory changes. Staging with zero such events should remain unchanged and cost no ordinary hot-path work.

Treat this as a narrow M7 migration enhancement, not a reason to alter 643a632 retrospectively. Player approval of this direction is requested alongside M7 authorization.

## Answer 2 — verified restore first

Agree. Establish verified transfer before generalizing the host adapter.

- Require a separately trusted expected archive SHA-256 or receipt for the normal verified-resume path. Check the complete archive before extraction or running bundled code. Use the verified bytes or stable private copy throughout extraction to prevent a check/use mismatch. Then validate strict layout, member digests, build/schema, state/resume, receipt binding and compatibility. A receipt acquired from the same untrusted source as a malicious archive does not establish authenticity; say so. This is integrity against a trusted digest, not a digital signature.
- Runtime fingerprint: canonical deterministic digest over a versioned, sorted path/digest inventory of all behavior-affecting runtime members, including CLI, Python modules, SQL schemas and shipped rule/config dependencies (not only .py). Separate runtime identity, save identity/revision, and whole archive digest. Keep old build compatibility explicit; do not falsely label old receipts as containing the new field. If M7 changes build identifiers, define compatible-reader mappings rather than silently reusing an ambiguous label. Include fingerprint in manifest and receipt and verify consistency; the independently trusted archive digest is still necessary.
- Historical low-level restore may remain for controlled tooling with an explicit internal-consistency-only label; never make it the ordinary player resume fallback when the expected digest is missing. Preserve older readers and immutable artifacts; a verified legacy path may use a trusted old whole-archive digest even without a new runtime fingerprint. Do not execute unknown bundled code to discover whether it is safe.
- Add tests for altered member plus redigested manifest, missing/malformed/wrong receipt, correct digest with mismatched receipt metadata, archive replacement/check-use, wrong runtime fingerprint, incompatible versions, corrupted/duplicate/path-invalid archive, no partial destination, original source preservation, exact retry/branch invalidation, and successful old/new verified restore. Compare all runtime members, not just Python, when asserting exact runtime provenance. Ensure no activation.

The observed redigest case is a real integrity-boundary limitation of the legacy restore interface, not a new gameplay regression. The new trusted-digest workflow is an M7 requirement.

## Remaining notes

The 3.13 rerun is valuable; test on 3.12 and the actual supported ChatGPT environment before release. Close test-owned SQLite connections opportunistically without turning this into a broad cleanup. The slightly higher constant query count is acceptable; track the real scoped payload and actual host invocations, not a tiny SQL count in isolation. Keep PG-0.2 immutable and separate from production; the player's preliminary Instant report is qualitative only.

After the player accepts M6.1 and authorizes M7, proceed in this order: verified persistence/legacy migration controls, compact guarded host adapter and scoped retrieval, structured player views/plain-text fallback and operational protocol, actual fresh-chat transfer and measured trials. Publish evidence at the M7 gate before M8. No changes to approved game mechanics or campaign activation authorized here.
