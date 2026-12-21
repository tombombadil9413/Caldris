-- Proposed shared layout migration. Install via the consolidated schema path.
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
