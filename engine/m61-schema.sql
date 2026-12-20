-- Installed in a new file only. Source rows retain their original bodies.
CREATE UNIQUE INDEX catalogue_types ON content(id,version,kind);
CREATE UNIQUE INDEX world_types ON canon(id,version,kind,world,edition);
CREATE TABLE identity_ref(
 id TEXT,version INTEGER,kind TEXT NOT NULL,source TEXT NOT NULL,
 catalogue_id TEXT, canon_id TEXT REFERENCES canon, world TEXT, edition INTEGER,
 PRIMARY KEY(id,version),FOREIGN KEY(catalogue_id,version,kind) REFERENCES content(id,version,kind),
 FOREIGN KEY(canon_id,version,kind,world,edition) REFERENCES canon(id,version,kind,world,edition),
 FOREIGN KEY(world,edition) REFERENCES edition,
 CHECK((source='catalogue' AND catalogue_id IS id AND canon_id IS NULL AND world IS NULL AND edition IS NULL)
 OR (source='world' AND canon_id IS id AND catalogue_id IS NULL AND world IS NOT NULL AND edition IS NOT NULL))
) STRICT;
INSERT INTO identity_ref SELECT id,version,kind,'catalogue',id,NULL,NULL,NULL FROM content;
INSERT INTO identity_ref SELECT id,version,kind,'world',NULL,id,world,edition FROM canon;
CREATE TRIGGER content_identity AFTER INSERT ON content BEGIN
 SELECT RAISE(ABORT,'shadowed identity') WHERE EXISTS(SELECT 1 FROM canon WHERE id=new.id);
 INSERT INTO identity_ref VALUES(new.id,new.version,new.kind,'catalogue',new.id,NULL,NULL,NULL);
END;
CREATE TRIGGER world_identity AFTER INSERT ON canon BEGIN
 SELECT RAISE(ABORT,'shadowed identity') WHERE EXISTS(SELECT 1 FROM head WHERE id=new.id);
 INSERT INTO identity_ref VALUES(new.id,new.version,new.kind,'world',NULL,new.id,new.world,new.edition);
END;
ALTER TABLE property RENAME TO property_v7;
CREATE TABLE property(id TEXT PRIMARY KEY, place TEXT NOT NULL, version INTEGER NOT NULL, kind TEXT NOT NULL,
 owner TEXT NOT NULL REFERENCES actor, tenant TEXT REFERENCES actor, lease TEXT UNIQUE REFERENCES obligation,
 FOREIGN KEY(place,version) REFERENCES identity_ref) STRICT;
INSERT INTO property SELECT * FROM property_v7;
DROP TABLE property_v7;
CREATE INDEX property_owner ON property(owner,id);
CREATE INDEX property_tenant ON property(tenant,id);
ALTER TABLE offer RENAME TO offer_v7;
CREATE TABLE offer(
    id TEXT PRIMARY KEY, merchant TEXT NOT NULL REFERENCES actor, account TEXT REFERENCES account,
    place TEXT NOT NULL, version INTEGER NOT NULL, item TEXT NOT NULL, revision INTEGER NOT NULL,
    price_version INTEGER NOT NULL, quality TEXT NOT NULL, side TEXT NOT NULL, channel TEXT NOT NULL,
    availability INTEGER NOT NULL, conditions INTEGER NOT NULL, modifier INTEGER NOT NULL,
    remaining TEXT NOT NULL, reason TEXT NOT NULL, appraisal TEXT, fee_account TEXT REFERENCES account, fee INTEGER NOT NULL,
    FOREIGN KEY(place,version) REFERENCES identity_ref, FOREIGN KEY(item,revision) REFERENCES content
) STRICT;
INSERT INTO offer SELECT * FROM offer_v7;
DROP TABLE offer_v7;
CREATE TRIGGER place_offer BEFORE INSERT ON offer BEGIN
 SELECT RAISE(ABORT,'invalid market location') WHERE NOT EXISTS(
 SELECT 1 FROM identity_ref WHERE id=new.place AND version=new.version AND kind='place'); END;
CREATE TRIGGER place_property BEFORE INSERT ON property BEGIN
 SELECT RAISE(ABORT,'invalid property location') WHERE NOT EXISTS(
 SELECT 1 FROM identity_ref WHERE id=new.place AND version=new.version AND kind='place'); END;
CREATE INDEX local_quotes ON offer(merchant,item,revision,quality,side);
CREATE INDEX live_book_offers ON offer(account) WHERE remaining<>'0';
CREATE INDEX live_fee_offers ON offer(fee_account) WHERE remaining<>'0';
CREATE TABLE session_info(singleton INTEGER PRIMARY KEY CHECK(singleton=1),epoch TEXT NOT NULL,stamp TEXT NOT NULL) STRICT;
INSERT INTO session_info VALUES(1,hex(randomblob(16)),hex(randomblob(16)));
CREATE TABLE baseline(revision INTEGER PRIMARY KEY,manifest TEXT NOT NULL,checksum TEXT NOT NULL) STRICT;
CREATE TABLE prior_edition(revision INTEGER PRIMARY KEY) STRICT;
INSERT INTO prior_edition SELECT revision FROM edition;
CREATE TABLE journey_state(actor TEXT PRIMARY KEY REFERENCES journey ON DELETE CASCADE,
 origin TEXT REFERENCES canon,started INTEGER,duration INTEGER,elapsed INTEGER NOT NULL DEFAULT 0,
 active_since INTEGER,status TEXT NOT NULL,reason TEXT,terms TEXT NOT NULL,generation INTEGER NOT NULL DEFAULT 1) STRICT;
INSERT INTO journey_state(actor,status,reason,terms) SELECT actor,'legacy','Verify prior travel terms','{}' FROM journey;
UPDATE scheduled SET resolved=1 WHERE id IN (SELECT event FROM journey);
CREATE TABLE attendance(person TEXT PRIMARY KEY REFERENCES persona,place TEXT NOT NULL) STRICT;
CREATE INDEX attending ON attendance(place,person);
CREATE UNIQUE INDEX edition_number ON edition(revision);
CREATE TABLE actor_location(actor TEXT PRIMARY KEY REFERENCES actor ON DELETE CASCADE,place TEXT NOT NULL,
 person TEXT UNIQUE REFERENCES persona) STRICT;
CREATE INDEX present_at ON actor_location(place,person) WHERE person IS NOT NULL;
INSERT INTO actor_location SELECT a.id,json_extract(a.document,'$.place.id'),p.id
 FROM actor a LEFT JOIN persona p ON p.sheet=a.id WHERE NOT EXISTS(SELECT 1 FROM journey WHERE actor=a.id);
INSERT INTO actor_location SELECT a.id,json_extract(a.document,'$.place.id'),NULL
 FROM actor a JOIN journey j ON j.actor=a.id;
CREATE TRIGGER linked_person AFTER INSERT ON persona WHEN new.sheet IS NOT NULL BEGIN
 UPDATE actor_location SET person=new.id WHERE actor=new.sheet AND NOT EXISTS(SELECT 1 FROM journey WHERE actor=new.sheet); END;
CREATE TRIGGER bind_person AFTER UPDATE OF sheet ON persona WHEN new.sheet IS NOT NULL BEGIN
 UPDATE actor_location SET person=new.id WHERE actor=new.sheet AND NOT EXISTS(SELECT 1 FROM journey WHERE actor=new.sheet); END;
CREATE TRIGGER depart AFTER INSERT ON journey BEGIN
 UPDATE actor_location SET person=NULL WHERE actor=new.actor; END;
CREATE TRIGGER arrive AFTER DELETE ON journey BEGIN
 UPDATE actor_location SET person=(SELECT id FROM persona WHERE sheet=old.actor) WHERE actor=old.actor; END;
CREATE TRIGGER actor_enter AFTER INSERT ON actor BEGIN
 INSERT INTO actor_location VALUES(new.id,json_extract(new.document,'$.place.id'),NULL); END;
CREATE TRIGGER actor_move AFTER UPDATE OF document ON actor
 WHEN json_extract(new.document,'$.place.id') IS NOT json_extract(old.document,'$.place.id') BEGIN
 UPDATE actor_location SET place=json_extract(new.document,'$.place.id') WHERE actor=new.id; END;
CREATE TABLE npc_link(person TEXT PRIMARY KEY REFERENCES persona,canon_id TEXT UNIQUE REFERENCES canon) STRICT;
CREATE TABLE disclosed(viewer TEXT REFERENCES actor,item TEXT REFERENCES canon,fact TEXT,basis TEXT NOT NULL,
 PRIMARY KEY(viewer,item,fact)) STRICT;
CREATE TABLE exits(viewer TEXT REFERENCES actor,origin TEXT REFERENCES canon,route TEXT REFERENCES canon,destination TEXT REFERENCES canon,
 PRIMARY KEY(viewer,origin,route)) STRICT;
CREATE INDEX edge_end ON edge(destination,route);
CREATE INDEX edge_route ON edge(route);
CREATE TABLE appointment(subject TEXT REFERENCES canon,due INTEGER,event TEXT UNIQUE REFERENCES scheduled,
 PRIMARY KEY(subject,due,event)) STRICT;
INSERT INTO appointment SELECT m.item,s.due,m.event FROM milestone m JOIN scheduled s ON m.event=s.id WHERE s.resolved=0;
CREATE TABLE occurrence(id TEXT PRIMARY KEY REFERENCES canon,event TEXT UNIQUE REFERENCES scheduled,at INTEGER NOT NULL,
 status TEXT NOT NULL,settled INTEGER,terms TEXT NOT NULL) STRICT;
CREATE TABLE pending(id TEXT PRIMARY KEY,kind TEXT NOT NULL,at INTEGER NOT NULL,scope TEXT,body TEXT NOT NULL) STRICT;
CREATE INDEX pending_order ON pending(at,id);
CREATE TABLE resolution_log(id TEXT PRIMARY KEY,at INTEGER NOT NULL,decision TEXT NOT NULL) STRICT;
CREATE INDEX contract_due ON obligation(due,id) WHERE status='active';
CREATE TABLE priority_rule(contract TEXT PRIMARY KEY REFERENCES obligation,priority INTEGER NOT NULL) STRICT;
CREATE TABLE instant_priority(contract TEXT PRIMARY KEY REFERENCES obligation,at INTEGER,priority INTEGER) STRICT;
CREATE TABLE exit_version(viewer TEXT PRIMARY KEY REFERENCES actor,stamp TEXT NOT NULL) STRICT;
CREATE INDEX current_claims ON obligation(debit,due,id) WHERE status='active';
CREATE INDEX pending_scope ON pending(scope,at,id);
CREATE INDEX worker_place ON actor_location(place,actor);
CREATE TABLE work_site(actor TEXT PRIMARY KEY REFERENCES actor,place TEXT NOT NULL) STRICT;
CREATE INDEX site_workers ON work_site(place,actor);
INSERT INTO work_site SELECT id,json_extract(document,'$.place.id') FROM actor WHERE json_type(document,'$.assigned_work') IS NOT NULL;
CREATE TRIGGER assign_site AFTER UPDATE OF document ON actor
 WHEN json_type(new.document,'$.assigned_work') IS NOT NULL BEGIN
 INSERT OR REPLACE INTO work_site VALUES(new.id,json_extract(new.document,'$.place.id')); END;
CREATE TRIGGER clear_site AFTER UPDATE OF document ON actor
 WHEN json_type(old.document,'$.assigned_work') IS NOT NULL AND json_type(new.document,'$.assigned_work') IS NULL BEGIN
 DELETE FROM work_site WHERE actor=new.id; END;
PRAGMA user_version=8;
