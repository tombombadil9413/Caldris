-- Derived cashflow and bounded statement pages
CREATE TABLE cashflow(book TEXT REFERENCES account, side TEXT, category TEXT, amount TEXT NOT NULL,
 PRIMARY KEY(book,side,category)) STRICT;
CREATE INDEX outstanding ON obligation(debit,due,id) WHERE status IN ('active','default');
CREATE INDEX by_debit ON posting(debit,seq);
CREATE INDEX by_credit ON posting(credit,seq);
CREATE TABLE disposition(seq INTEGER PRIMARY KEY, contract TEXT NOT NULL REFERENCES obligation,
 at INTEGER NOT NULL, prior INTEGER NOT NULL, unpaid INTEGER NOT NULL, kind TEXT NOT NULL,
 authority TEXT NOT NULL, reason TEXT NOT NULL, replacement TEXT REFERENCES obligation, leg INTEGER UNIQUE REFERENCES posting) STRICT;
CREATE TABLE reconciliation(seq INTEGER PRIMARY KEY, at INTEGER NOT NULL, customer TEXT NOT NULL REFERENCES actor,
 kind TEXT NOT NULL, counterparty TEXT NOT NULL, residual INTEGER NOT NULL, coins INTEGER NOT NULL,
 adjustment INTEGER NOT NULL, agreement TEXT NOT NULL, leg INTEGER UNIQUE REFERENCES posting) STRICT;
CREATE TABLE membership_log(seq INTEGER PRIMARY KEY, faction TEXT REFERENCES faction_state,
 member TEXT REFERENCES persona, at INTEGER NOT NULL, transition TEXT NOT NULL, rank TEXT NOT NULL,
 title TEXT NOT NULL, basis TEXT NOT NULL, authority TEXT NOT NULL) STRICT;
CREATE INDEX membership_history ON membership_log(member,faction,seq);
CREATE INDEX memory_history ON memory(observer);
CREATE TABLE influence_order(seq INTEGER PRIMARY KEY, observer TEXT, subject TEXT, event TEXT,
 UNIQUE(observer,subject,event), FOREIGN KEY(observer,subject,event) REFERENCES influence) STRICT;
CREATE TABLE edition(world TEXT NOT NULL, revision INTEGER NOT NULL, body TEXT NOT NULL,
 PRIMARY KEY(world,revision)) STRICT;
CREATE TABLE canon(id TEXT PRIMARY KEY, kind TEXT NOT NULL, version INTEGER NOT NULL, body TEXT NOT NULL,
 world TEXT NOT NULL, edition INTEGER NOT NULL, FOREIGN KEY(world,edition) REFERENCES edition) STRICT;
CREATE INDEX canon_kind ON canon(kind,id);
CREATE TABLE edge(origin TEXT REFERENCES canon, route TEXT REFERENCES canon, destination TEXT REFERENCES canon,
 PRIMARY KEY(origin,route)) STRICT;
CREATE TABLE discovery(viewer TEXT REFERENCES actor, item TEXT REFERENCES canon, degree INTEGER NOT NULL,
 PRIMARY KEY(viewer,item)) STRICT;
CREATE TABLE journey(actor TEXT PRIMARY KEY REFERENCES actor, route TEXT REFERENCES canon, destination TEXT REFERENCES canon,
 due INTEGER NOT NULL, event TEXT UNIQUE REFERENCES scheduled, mode TEXT NOT NULL) STRICT;
CREATE TABLE arc(id TEXT PRIMARY KEY REFERENCES canon, status TEXT NOT NULL, stage TEXT, ending TEXT,
 due INTEGER, event TEXT UNIQUE REFERENCES scheduled) STRICT;
CREATE INDEX arc_status ON arc(status,id);
CREATE TABLE chronicle(seq INTEGER PRIMARY KEY, at INTEGER NOT NULL, item TEXT REFERENCES canon,
 kind TEXT NOT NULL, detail TEXT NOT NULL) STRICT;
CREATE INDEX local_history ON chronicle(item,seq);
CREATE TABLE journal(seq INTEGER PRIMARY KEY, at INTEGER NOT NULL, viewer TEXT REFERENCES actor, item TEXT REFERENCES canon,
 observed TEXT NOT NULL, known_due INTEGER) STRICT;
CREATE INDEX journal_view ON journal(viewer,seq);
CREATE TABLE milestone(event TEXT PRIMARY KEY REFERENCES scheduled, item TEXT REFERENCES canon, data TEXT NOT NULL) STRICT;
CREATE INDEX agenda ON milestone(item,event);
CREATE TABLE local_state(item TEXT REFERENCES canon, feature TEXT, value TEXT NOT NULL, until_at INTEGER,
 PRIMARY KEY(item,feature)) STRICT;
PRAGMA user_version=7;
CREATE TABLE legacy_memory(observer TEXT, event TEXT, body TEXT, PRIMARY KEY(observer,event)) STRICT;
INSERT INTO legacy_memory SELECT observer,event,body FROM memory WHERE json_extract(body,'$.certainty') IN ('reported','rumored');
INSERT INTO membership_log SELECT NULL,faction,member,(SELECT seconds FROM state),'legacy',rank,title,basis,'migration' FROM membership;
CREATE UNIQUE INDEX one_milestone ON milestone(json_extract(data,'$.id'));
