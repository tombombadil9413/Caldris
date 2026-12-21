-- Round two shared layout revision (schema 11). Installed in a new file, or by antimagic.upgrade on a verified
-- schema 10 (M8.3) save. Nothing here is reconstructed for older state: a legacy effect has no basis row and so
-- cannot be dispelled (fail closed, R-M8-06 (c)).
--
-- effect_basis: the originating magic's pinned opposition terms (R-M8-05/06), written when a spell creates a
-- persistent effect: the spell's tier, the caster's effective INT, current proficiency and affinity bonus at
-- casting, and an explicit opposition modifier. Deleted with its effect; later advancement never changes it.
CREATE TABLE effect_basis(
 effect TEXT PRIMARY KEY REFERENCES effect(id) ON DELETE CASCADE,
 tier INTEGER NOT NULL CHECK(tier BETWEEN 0 AND 5),
 attribute INTEGER NOT NULL CHECK(attribute BETWEEN -20 AND 30),
 proficiency INTEGER NOT NULL CHECK(proficiency BETWEEN 0 AND 6),
 affinity INTEGER NOT NULL CHECK(affinity IN (0,2)),
 modifier INTEGER NOT NULL CHECK(modifier BETWEEN -20 AND 20),
 currents TEXT NOT NULL
) STRICT;
-- dispel_attempt: one attempt per dispeller per effect instance (R-M8-06 (d)); a further attempt needs a new
-- DM-recorded change of circumstances (the next index). Kept after removal or expiry, so no relabel resets it.
CREATE TABLE dispel_attempt(
 dispeller TEXT NOT NULL REFERENCES actor(id),
 effect TEXT NOT NULL,
 circumstance INTEGER NOT NULL CHECK(circumstance BETWEEN 0 AND 1000),
 outcome TEXT NOT NULL CHECK(outcome IN ('removed','resisted')),
 PRIMARY KEY(dispeller,effect,circumstance)
) STRICT;
-- Stream B ruling B1 fixed facilities: Codex's published relations (review/m8/parallel/ROUND2-FACILITY-SCHEMA.sql
-- at 0724a2c), folded into this one revision. Their handler integrates with Stream B; until then the audit requires
-- them empty.
CREATE TABLE fixed_facility (
    id TEXT PRIMARY KEY,
    type_id TEXT NOT NULL,
    type_version INTEGER NOT NULL CHECK (type_version = 1),
    place TEXT NOT NULL,
    place_version INTEGER NOT NULL CHECK (place_version > 0),
    operator TEXT NOT NULL REFERENCES actor(id),
    grade TEXT NOT NULL CHECK (grade IN ('improvised','basic','established','advanced','master')),
    batch_limit INTEGER NOT NULL CHECK (batch_limit BETWEEN 1 AND 10000),
    slots INTEGER NOT NULL CHECK (slots BETWEEN 1 AND 10000),
    operational INTEGER NOT NULL CHECK (operational IN (0,1))
);
CREATE INDEX fixed_facility_by_place ON fixed_facility(place);
CREATE TABLE facility_grant (
    id TEXT PRIMARY KEY,
    facility TEXT NOT NULL REFERENCES fixed_facility(id),
    principal TEXT NOT NULL REFERENCES actor(id),
    grantor TEXT NOT NULL REFERENCES actor(id),
    begins INTEGER NOT NULL CHECK (begins >= 0),
    ends INTEGER CHECK (ends > begins),
    revoked INTEGER CHECK (revoked >= 0)
);
CREATE TABLE facility_claim (
    actor TEXT PRIMARY KEY REFERENCES actor(id),
    project TEXT NOT NULL,
    facility TEXT NOT NULL REFERENCES fixed_facility(id),
    permit TEXT NOT NULL REFERENCES facility_grant(id),
    due INTEGER NOT NULL CHECK (due > 0)
);
CREATE INDEX facility_claim_by_station ON facility_claim(facility);
CREATE INDEX facility_claim_by_permit ON facility_claim(permit);
-- Round two A2 persistent area zones: a bounded zone fixed at the caster's place when cast, maintained by the
-- caster's concentration effect and deleted with it. terms pins the attack and damage terms at casting. zone_hit is
-- the stable occurrence key: one exposure per target per battle round (round 0: the casting outside a battle).
CREATE TABLE zone(
 effect TEXT PRIMARY KEY REFERENCES effect(id) ON DELETE CASCADE,
 place TEXT NOT NULL,
 shape TEXT NOT NULL,
 size_m INTEGER NOT NULL CHECK(size_m BETWEEN 1 AND 100),
 terms TEXT NOT NULL
) STRICT;
CREATE TABLE zone_hit(
 zone TEXT NOT NULL REFERENCES zone(effect) ON DELETE CASCADE,
 target TEXT NOT NULL REFERENCES actor(id),
 round INTEGER NOT NULL CHECK(round >= 0),
 hit INTEGER NOT NULL CHECK(hit IN (0,1)),
 PRIMARY KEY(zone,target,round)
) STRICT;
PRAGMA user_version=11;
