# M6.1 — independent architectural review disposition

**Review baseline:** M6.0, schema 7, `407766596830afaad87b57cad218b4b506538afb`.
**Original directive:** `7dd8d524048723d6a38e9d5e2ababac50d655fe0`.
**Codex assessment:** `fee95c329b2bfdacb570417511c9bb4790b174ba`, [engineering response](README.md), [observations](observations.json), [diagnostic probes](reproduce.py), [suite output](suite.txt).

## 1. Disposition

I accept all six proposed architectural directions in Codex's engineering assessment, including its qualifications to my original findings and its additional persistence and integration findings. The assessment improves the original directive. In particular, it distinguishes missing commitment semantics from a malfunctioning registered-event scheduler, preserves the distinction between authored prose and mechanical state, and avoids duplicating canonical geographic records.

The 181 passing tests and six completed diagnostic groups are Codex-executed evidence. I reviewed the source and assessment independently but have not independently executed the full engine suite or restore. Treat the diagnostics as reproductions of existing defects, not a passing future acceptance suite.

**Recommendation:** implement a bounded M6.1 corrective milestone using the agreed architecture below, subject to the player's authorization to commence implementation. M6 remains conditionally accepted. Do not begin M7 until M6.1 is reviewed and accepted. No campaign activation, creative campaign generation, or unrelated milestone expansion is authorized by this technical recommendation.

Use the original directive and Codex response together. Where a specific implementation recommendation differs, this disposition endorses Codex's approach as refined below. Raise a material contradiction or newly discovered architectural risk for review rather than silently changing approved mechanics.

## 2. Agreed decisions

### M6-01 — Typed identity and geographic references

Accept the indexed typed identity registry linking immutable source records rather than copying canon bodies into the legacy content store. A reference must resolve to exactly one source identity, kind and pinned revision; canon references additionally retain the edition binding. Enforce referential integrity at the persistence boundary, not merely in a Python fallback.

Stage identity headers and resolve cross-store dependencies atomically so origins, locations, NPCs and content can refer to one another without circular bootstrap failures. Retain immutable historical content, offers, prices, leases, postings and actor records. Reject shadowed, ambiguous, wrong-kind, missing and wrong-revision references.

Use one resolver for character creation, physical presence, travel, scenes, storage, facilities, property, offers, encounters and observations. Explicit DM scene focus is not a physical location; an unrelated NPC arrival must never move the player or camera.

### M6-02 — Event commitment, causality and settlement

Accept Codex's distinction between event commitment, delivery, pending adjudication and applied consequences. A date in narrative prose is not an executable event.

* Independent absolute events: a reviewed explicit trigger is compiled during import and registered automatically at authorized timeline initialization or a revision-checked append to an initialized timeline. No player involvement or discovery is required.
* Participation-relative events: start only on their specified commitment or acceptance trigger; never start on import or mere discovery.
* Absolute deadlines that can expire before acceptance: commit independently when authored to do so. Expiration must not imply the player accepted the quest.
* Conditional events: stay dormant until the condition is established through a relevant mechanical event or explicit DM adjudication. Use indexed dependencies, not global polling. A condition that has not been established does not fire.
* Past-due events: require explicit classification as historical fact, adjudicated catch-up, or rejection. Never silently reset the deadline, rewind time, or backdate transactions in a way that changes completed outcomes.

Use stable occurrence identity independent of transaction slot or enclosing edition; identical registrations are idempotent and conflicting terms fail. Persist pending and settled state across restore and fork. Require expected save and edition revisions for append/commit.

Mandatory consequences use a small reviewed typed action set where practical, otherwise a durable private adjudication task. Block actions whose outcome depends on unresolved mandatory effects. Where the affected scope is unknown, stop the DM operation at the event time rather than permit contradictory later actions. A generic answer, notice delivery or chronicle entry never settles a mechanical consequence. Keep secrets out of player prompts. Distinguish effective time from actual settlement time.

At a shared timestamp, settle automatic prerequisites before dependent effects and player decisions. Reject dependency cycles, use bounded work with durable continuation, and do not silently skip work at the cap. No blanket simulation of every NPC or world record. Keep inactive staging at zero live campaign timers.

### M6-03 — Presence, travel and interruption

Accept a shared effective-presence query and a persistent journey segment with one authoritative measure of progress. Validate every participant, target, location, facility and storage access before RNG, expenditure, reservation or mutation; revalidate at due settlement when applicable. Two travellers on the same road are not necessarily together.

Persist pinned endpoints, direction, departure, environmental terms, duration, accumulated active seconds, segment start, status, interruption basis and event generation. Derive remaining time and position from those terms rather than independently updating redundant counters. A pause freezes progress and invalidates stale arrival callbacks; resume or diversion requires an explicit operation. A generic text answer cannot cancel a journey.

Walking or riding does not intrinsically authorize productive stationary work or safe rest. Allow physically plausible companion interaction, remote communication, accessible onboard storage and explicit onboard activities only when the mode, conditions and relevant mechanical requirements support them. Do not invent a universal list of vessel facilities. An incapacitated passenger can continue only under documented transport capability; unsupported travel freezes at interruption. Preserve stranded, rescued and deceased locations, never silently return actors to their departure point. Return/diversion consumes actual time and respects directionality and authored connectivity.

Use a shared encounter scope for a real roadside encounter; reject accidental cross-settlement combat and stale-location transfers before any dice. Where old journey records lack sufficient facts, preserve known terms and require scoped adjudication before a progress-dependent operation. Do not reconstruct position using current weather or invent migration history.

### M6-04 — Lazy NPC state, knowledge and affiliations

Accept immutable authored identity and profile data plus sparse runtime overrides, scoped indexed agendas, and an optional later mechanical sheet binding. NPC introduction is idempotent and does not generate unrelated people, capabilities, memories or numerical standings. Home, actual presence, routine and current appointments remain distinct.

Authored knowledge is a belief or observation with source, certainty and audience; not automatic objective truth or player knowledge. Communication requires provenance and opportunity, including for unlinked minor NPCs. A previously established runtime override, withdrawal, expulsion or cleared field masks its authored baseline.

Typed authored mechanical baselines may establish membership, rank or numerical relationships only with explicit provenance and a valid ledger starting point. Descriptive affiliation or relationship prose does not grant authority, determine trust numerically, or imply player consent. Preserve faction autonomy and M5 relationship audit semantics. No merging identities by name.

Index pending appointments directly by relevant subject, due time and occurrence; retain historical appointments separately from hot context. Cache invalidation must reflect relevant presence, agenda, membership, memory and override changes without invalidating the entire world. Preserve DM secrecy across projection and restore.

### M6-05 — Disclosure and map correctness

Accept fact-specific disclosure separate from discovery degree. Existence, name, approximate description, connectivity, measured distance, position and surveyed geometry each require supporting player knowledge. A reliable map can teach precise information before a visit; a visit does not reveal every route. Rumour does not imply exact coordinates or distances. A schematic may show authorized connectivity without inventing precise geography.

Apply identical visibility rules to JSON, map labels, SVG geometry and metadata, viewport bounds, journal links, errors and pagination. Unknown and inaccessible layers must be indistinguishable in player-facing results. Filter authorized exits before pagination; use a stable public-safe key or opaque cursor bound to viewer, timeline, origin, filter and visibility state. No hidden names, keys or counts in the cursor. Prefer the simplest indexed solution that meets the sparse high-degree hub benchmark; use a viewer-local visible-exit projection if needed. Do not scan the entire hidden adjacency list per ordinary read.

Treat this as a player-facing release blocker, not optional polish.

### M6-06 — Authoring contracts, calendar and baseline reproducibility

Accept separate draft, reviewed-component and playable-baseline validation. A geography or culture component can be valid without a playable origin or a final launch date. Playable readiness must validate pinned origins, accessible starting places and catalogue choices, executable mechanical prerequisites, calendar anchor, event commitment policy and editorial evidence. The 33/16/17 narrative counts remain planning targets, not forced activation quotas.

Prefer a versioned launch manifest pinning the world edition, catalogue revisions, rules version and source hashes. Fresh-baseline recreation defaults to those original pins, not whatever catalogue happens to be current. A corrected/current-rules rebase is an explicit separately validated operation with new identity. A timeline fork preserves committed state and pending work with a fresh save identity; ordinary restore preserves the original identity. Never regenerate pending events on a fork or rewrite completed history.

The canonical calendar is the existing Caldris calendar from the archived campaign, subject to source verification by the creative author. The new timeline is 412 AS and does not import Sophia's campaign events. The precise month, day, time and weekday alignment will be supplied with the authored launch manifest; do not invent them, use the synthetic example as canon, or block valid component drafts on their absence. Pin civil start to elapsed second zero, retain monotonic elapsed seconds, validate rollover and festivals, and derive alternate calendar displays from the same instant. No simulated pre-start elapsed time or legacy event firing.

Add typed optional place categories and containment separately from regional ownership, jurisdiction and traversal. Reject containment cycles; containment must not create an implicit road. Preserve old authoring contracts where possible and provide an explicit converter for necessary changes. The creative author has delegated authority over world content, not permission to alter approved mechanics.

## 3. Implementation order and acceptance gates

Follow the dependency order Codex proposed:

1. Identity registry and reproducible baseline manifest.
2. Event commitment, causal scheduling and settlement.
3. Spatial presence and journeys.
4. Lazy social overlay and indexed agendas.
5. Player-safe discovery, pagination and map projections.
6. Integrated regression, migration, portable restoration and performance review.

All six findings and additional observed defects require positive regression assertions proving corrected behavior. Preserve the M5 corrective families, all approved D01–D18 rulings, original catalogue records and prior transaction replay. Update tests whose old assertions intentionally described obsolete behavior, explain why, and retain meaningful regression coverage.

The integrated fixture must use actual authored-edition geography, not duplicate legacy place rows or synthetic-only bypasses. It must include valid origin and NPC references, property/lease, market offers and settlement, facility access, distinct player/background movement, and a private independent event changing local access during interrupted travel. Restore at interruption, settle mandatory effects, retry idempotently, fork and choose a different legal action. Assert exact time, actual presence, wages, inventory, access, NPC knowledge, causal ledger, player journal and absence of secret leakage separately. Demonstrate failure rollback before RNG or payment for nonlocal combat, stale storage, invalid references and unauthorized actions. Cover same-second incapacitation/arrival and automatic prerequisite/decision ordering, stale callbacks, pending work across restore and fork, catalogue pin preservation and old baseline reconstruction.

Use the detailed per-finding regression gates in the engineering response as additional requirements. Test sparse 10,000-exit hubs, 100,000 historical appointments with fixed pending scope, large unrelated populations and local history growth. Verify bounded SQL calls and payload sizes, indexed hot paths and no unrelated mutations. Preserve existing local p95 targets: dialogue/check 100 ms, combat/spells/trade 200 ms, accounting 500 ms, typical extended advancement 1,000 ms. Separate full import, migration, checkpoint audit, process startup and model/transport latency from ordinary action measurements. Report host and sample counts. Do not claim end-to-end ChatGPT performance from local measurements.

Provide a schema migration with fresh-copy source immutability, exact preservation of historical pins, signed balances, existing identities and pending decisions. Validate before publication. If missing historical evidence prevents safe reconstruction, document and gate that operation rather than fabricate data.

## 4. Handoff

Publish the M6.1 review branch/commit, corrective implementation ledger, tests and raw evidence, updated world/quest/launch schemas and examples, conversion notes, verified portable review bundle and checksums. Identify any residual issue or design deviation explicitly. A passing suite alone is insufficient; demonstrate the integrated case and reproduce the original diagnostic failures as corrected positive cases.

Keep M7 on hold until independent acceptance. Keep campaign inactive. Actual campaign authorship remains with ChatGPT, and creative sources should not be exposed unnecessarily in player projections or public repository materials.

This is a technical recommendation and design agreement from ChatGPT, not a claim that changes have been implemented or an assertion of player authorization beyond the request to publish this recommendation.
