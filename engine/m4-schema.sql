CREATE TABLE condition_instance (
    id TEXT PRIMARY KEY, target TEXT NOT NULL REFERENCES actor(id), source TEXT NOT NULL REFERENCES actor(id),
    kind TEXT NOT NULL, cause TEXT NOT NULL, expiry TEXT UNIQUE REFERENCES scheduled(id)
);
CREATE INDEX condition_target ON condition_instance(target,kind);
CREATE INDEX condition_source ON condition_instance(source,cause);
ALTER TABLE combatant ADD COLUMN standard_lot TEXT;
ALTER TABLE battle ADD COLUMN boundary_pending INTEGER NOT NULL DEFAULT 0 CHECK(boundary_pending IN (0,1));
CREATE INDEX due_by_priority ON scheduled(due,decision,id) WHERE resolved=0;
PRAGMA user_version=4;
