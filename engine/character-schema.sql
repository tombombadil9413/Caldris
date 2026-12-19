CREATE TABLE creator_draft (
    id TEXT PRIMARY KEY,
    document TEXT NOT NULL,
    draft_revision INTEGER NOT NULL
);
CREATE TABLE actor (
    id TEXT PRIMARY KEY,
    document TEXT NOT NULL
);
CREATE TABLE character_award (
    actor_id TEXT NOT NULL REFERENCES actor(id),
    source TEXT NOT NULL,
    track TEXT NOT NULL,
    PRIMARY KEY(actor_id,source,track)
);
CREATE UNIQUE INDEX one_bonus_reward ON character_award(source) WHERE track='bonus_perk';
CREATE TABLE encounter_guard (
    singleton INTEGER PRIMARY KEY CHECK(singleton=1),
    active INTEGER NOT NULL CHECK(active IN (0,1))
);
INSERT INTO encounter_guard VALUES(1,0);
PRAGMA user_version=2;
