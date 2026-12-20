-- M8.2 limited-use lifecycle. Installed in a new file, or by limited.upgrade on a verified M8.0/M8.1 save.
-- scope_serial: native scope identities. encounter counts encounters begun (the active one when the guard is up);
-- battle counts managed battles begun; defeats=1 when the current encounter's defeat history is complete since
-- its start (0 only for an encounter that was already active when its save was upgraded).
CREATE TABLE scope_serial(
 singleton INTEGER PRIMARY KEY CHECK(singleton=1),
 encounter INTEGER NOT NULL CHECK(encounter>=0),
 battle INTEGER NOT NULL CHECK(battle>=0),
 defeats INTEGER NOT NULL CHECK(defeats IN (0,1))
) STRICT;
INSERT INTO scope_serial VALUES(1,0,0,1);
-- Completed safe eight-hour rest blocks per actor (the native rest op's blocks). Absent means none.
CREATE TABLE rest_cycle(actor TEXT PRIMARY KEY REFERENCES actor(id), cycles INTEGER NOT NULL CHECK(cycles>=1)) STRICT;
-- One row per spent use: the pinned perk row, its authored scope and the native scope identity.
CREATE TABLE perk_use(
 actor TEXT NOT NULL REFERENCES actor(id),
 perk TEXT NOT NULL, version INTEGER NOT NULL, kind TEXT NOT NULL CHECK(kind='perk'),
 scope TEXT NOT NULL CHECK(scope IN ('turn','round','encounter','rest')),
 scope_id TEXT NOT NULL, revision INTEGER NOT NULL CHECK(revision>=1),
 PRIMARY KEY(actor,perk,version,scope,scope_id),
 FOREIGN KEY(perk,version,kind) REFERENCES content(id,version,kind)
) STRICT;
-- Creatures reduced from alive to 0 HP (dying, stable, dead or terminal remains) in the current encounter.
CREATE TABLE defeat(encounter INTEGER NOT NULL CHECK(encounter>=1), actor TEXT NOT NULL REFERENCES actor(id),
 revision INTEGER NOT NULL CHECK(revision>=1), PRIMARY KEY(encounter,actor)) STRICT;
PRAGMA user_version=9;
