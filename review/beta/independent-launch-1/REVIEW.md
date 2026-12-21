# Independent Beta 0.1 launch candidate 1 review

Handoff `7a11065`. Host candidate 2 delivery `bc9896f`. Launch candidate 1 and host candidate 3 delivery `187ccd7`, runtime pin `dc888fa`.

**The authored edition and inactive staging pass independent intake. Hold live activation pending a confirmation that binds the exact launch configuration and the remaining authored launch rulings.** The campaign remains inactive.

## Private intake and compatibility

- Retrieved the original creative ZIP through authenticated Google Drive. Its size, outer SHA-256, 18 unique ZIP members, CRCs and 17 manifest digests matched the handoff. The original was preserved read-only outside the repository.
- The original edition passed native `world-check` with 168 places, 182 routes, 170 NPCs, 31 factions and 33 quests. Independently replayed the delivered conversion. A recursive comparison confirmed exactly 30 approved structural additions, with no original field edited or removed. All 12 native origins preserve their proposed place, offer the five approved ancestries, and start without authored kit, spells or techniques.
- Route endpoint, quest location and quest link references resolved. Every tested origin can reach all 168 places in the directed route graph. This measures structural connectivity. It leaves route conditions and narrative eligibility to the applicable rules. The edition declares no structured quest prerequisites, and the provisional plan has six prose gates. Authored rulings still govern opening progression, including private milestone settlements and treatment of the proposed deadline prerequisite checks.
- Independently staged the actual edition and reproduced Claude's launch manifest `0fbc20f27a28a81c1f5886bebcbfd417843d29cc1c29b81b8546257e86056bb4`. Native readiness passed for 12 origins with 1,442 content revisions, zero actors and zero armed timers. I built a separate private QA package from this staged copy. All ten package digests matched. Its enclosed runtime performed a trusted restore, reported staging mode with play disabled, and produced a read-only activation statement. Claude's exact private release ZIP was unavailable through this handoff, so the result applies to the independently assembled QA package.

## Activation finding

The readiness and activation statements bind the world, edition, baseline digest and save identity. The baseline digest covers the installed origin records, while the launch request separately selects which installed origins become available to the player. I submitted the full approved list of 12 origins and then a valid one-origin subset to the read-only `activation-statement` query against the same inactive restored save. The returned statement was identical. The transaction checks that same statement, so the confirmation currently gives no assurance that the origin selection shown for approval is the one the transaction will use.

Bind the activation statement to a digest of the canonical, exact launch request in addition to the baseline. Include the selected origin set in the player-facing review and retain the bound request in the receipt. Regress the case where changing only the allowed origins after confirmation causes a refusal before any activation state or timers are written. Preserve exact retry, rollback, authenticated restore, and all other refusal checks.

## Issue #19 and packaged controls

The candidate 2 and 3 distribution checksums matched their detached receipts. The installed verifier passed 47 tests for candidate 2 and 58 for candidate 3 on Python 3.12. Python 3.13 also passed the focused bug-report, activation and conversion suites (31 tests in 53.324s). The native CLI probe confirmed that a retry after a simulated Markdown write failure ends with both artifacts present, that the description retains trailing spaces, that replay survives trusted restore, and that the save remains unchanged. The targeted suites also cover redacted transaction metadata and portable import validation. The local issue #19 corrections pass targeted acceptance. Actual cross-chat Library persistence remains unverified, and the documented portable download fallback remains necessary.

[Redacted independent evidence](evidence.json)
