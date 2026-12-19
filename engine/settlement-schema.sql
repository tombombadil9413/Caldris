CREATE TABLE settlement_remainder (
    low_id TEXT NOT NULL REFERENCES actor(id),
    high_id TEXT NOT NULL REFERENCES actor(id),
    microcopper INTEGER NOT NULL CHECK(typeof(microcopper)='integer' AND microcopper BETWEEN -500000 AND 500000),
    PRIMARY KEY(low_id,high_id), CHECK(low_id<high_id)
);
PRAGMA user_version=5;
