-- M8.3 shared primitives: bounded persistent features (player ruling R-M8-03). Installed in a new file, or by
-- features.upgrade on a verified schema 9 (M8.2) save. A feature is a mechanically relevant object with a stable
-- engine-issued id; nothing here models scenery. Its lifetime anchor is exactly one of:
--   hold   the restraint condition it embodies (a spell restraint or a creature's web), deleted with it;
--   effect the maintaining effect row (a spell enclosure or seal), deleted with it;
--   none   a DM-introduced object, removed only by an adjudicated removal.
-- hp/hp_max are authored terms recorded at creation (never a generic object HP); dr is authored protection.
CREATE TABLE feature(
 id TEXT PRIMARY KEY,
 kind TEXT NOT NULL CHECK(kind IN ('hold','enclosure','object','seal')),
 origin TEXT NOT NULL CHECK(origin IN ('spell','creature','dm')),
 source TEXT, source_version INTEGER,
 owner TEXT REFERENCES actor(id),
 place TEXT NOT NULL,
 subject_actor TEXT REFERENCES actor(id),
 subject_feature TEXT REFERENCES feature(id) ON DELETE CASCADE,
 label TEXT NOT NULL,
 hp INTEGER, hp_max INTEGER, dr INTEGER NOT NULL DEFAULT 0 CHECK(dr BETWEEN 0 AND 50),
 terms TEXT NOT NULL,
 hold TEXT UNIQUE REFERENCES condition_instance(id) ON DELETE CASCADE,
 effect TEXT UNIQUE REFERENCES effect(id) ON DELETE CASCADE,
 revision INTEGER NOT NULL CHECK(revision>=1),
 CHECK((hp IS NULL)=(hp_max IS NULL)),
 CHECK(hp IS NULL OR (hp_max BETWEEN 1 AND 500 AND hp BETWEEN 1 AND hp_max)),
 CHECK((hold IS NOT NULL)+(effect IS NOT NULL)<=1),
 CHECK((source IS NULL)=(source_version IS NULL))
) STRICT;
CREATE INDEX features_by_place ON feature(place,kind);
PRAGMA user_version=10;
