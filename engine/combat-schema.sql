CREATE TABLE effect (
  id TEXT PRIMARY KEY, caster TEXT NOT NULL REFERENCES actor(id), target TEXT NOT NULL REFERENCES actor(id),
  spell TEXT NOT NULL, version INTEGER NOT NULL, channel TEXT NOT NULL, power INTEGER NOT NULL,
  concentration INTEGER NOT NULL CHECK(concentration IN(0,1)), expiry TEXT UNIQUE REFERENCES scheduled(id),
  FOREIGN KEY(spell,version) REFERENCES content(id,version)
);
CREATE INDEX projected_effects ON effect(target,channel,spell);
CREATE INDEX concentrating ON effect(caster) WHERE concentration=1;
CREATE TABLE combatant (
  actor TEXT PRIMARY KEY REFERENCES actor(id), position INTEGER NOT NULL UNIQUE,
  initiative INTEGER NOT NULL, acted INTEGER NOT NULL DEFAULT 0, reacted INTEGER NOT NULL DEFAULT 0,
  moved INTEGER NOT NULL DEFAULT 0, movement_limit INTEGER NOT NULL DEFAULT 10, standard_weapon TEXT, offhand_used INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE battle (singleton INTEGER PRIMARY KEY CHECK(singleton=1),turn INTEGER NOT NULL, round INTEGER NOT NULL, remaining INTEGER NOT NULL DEFAULT 6 CHECK(remaining BETWEEN 0 AND 6));
CREATE TABLE survival (actor TEXT PRIMARY KEY REFERENCES actor(id),deadline TEXT UNIQUE NOT NULL REFERENCES scheduled(id));
PRAGMA user_version=3;
