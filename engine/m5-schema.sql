-- Existing invoices keep their integer microcopper. Market factors can add eight decimal places.
ALTER TABLE settlement_remainder ADD COLUMN fraction INTEGER NOT NULL DEFAULT 0 CHECK(abs(fraction)<100000000);

CREATE TABLE account(
    id TEXT PRIMARY KEY, owner TEXT NOT NULL REFERENCES actor, kind TEXT NOT NULL,
    manager TEXT REFERENCES actor, region TEXT NOT NULL, policy TEXT NOT NULL,
    balance TEXT NOT NULL DEFAULT '0', closed INTEGER NOT NULL DEFAULT 0 CHECK(closed IN (0,1))
) STRICT;
CREATE INDEX owned_accounts ON account(owner,id);

-- One entry contains both legs. A NULL account denotes the named actor's purse.
CREATE TABLE posting(
    seq INTEGER PRIMARY KEY, at INTEGER NOT NULL, payer TEXT NOT NULL REFERENCES actor,
    payee TEXT NOT NULL REFERENCES actor, debit TEXT REFERENCES account, credit TEXT REFERENCES account,
    amount TEXT NOT NULL, category TEXT NOT NULL, periods INTEGER NOT NULL, source TEXT NOT NULL
) STRICT;
CREATE INDEX debit_history ON posting(debit,at,seq);
CREATE INDEX credit_history ON posting(credit,at,seq);
CREATE INDEX purse_out ON posting(payer,seq) WHERE debit IS NULL;
CREATE INDEX purse_in ON posting(payee,seq) WHERE credit IS NULL;

CREATE TABLE obligation(
    id TEXT PRIMARY KEY, debit TEXT NOT NULL REFERENCES account, credit TEXT NOT NULL REFERENCES account,
    amount TEXT NOT NULL, category TEXT NOT NULL, due INTEGER NOT NULL,
    interval INTEGER NOT NULL, remaining INTEGER NOT NULL, status TEXT NOT NULL,
    event TEXT UNIQUE REFERENCES scheduled, consequence TEXT NOT NULL, notice TEXT
) STRICT;
CREATE INDEX obligations_by_payer ON obligation(debit,status,due);
CREATE TABLE property(
    id TEXT PRIMARY KEY, place TEXT NOT NULL, version INTEGER NOT NULL, kind TEXT NOT NULL,
    owner TEXT NOT NULL REFERENCES actor, tenant TEXT REFERENCES actor, lease TEXT UNIQUE REFERENCES obligation,
    FOREIGN KEY(place,version) REFERENCES content
) STRICT;
CREATE INDEX property_owner ON property(owner,id);
CREATE INDEX property_tenant ON property(tenant,id);
CREATE TABLE offer(
    id TEXT PRIMARY KEY, merchant TEXT NOT NULL REFERENCES actor, account TEXT REFERENCES account,
    place TEXT NOT NULL, version INTEGER NOT NULL, item TEXT NOT NULL, revision INTEGER NOT NULL,
    price_version INTEGER NOT NULL, quality TEXT NOT NULL, side TEXT NOT NULL, channel TEXT NOT NULL,
    availability INTEGER NOT NULL, conditions INTEGER NOT NULL, modifier INTEGER NOT NULL,
    remaining TEXT NOT NULL, reason TEXT NOT NULL, appraisal TEXT, fee_account TEXT REFERENCES account, fee INTEGER NOT NULL,
    FOREIGN KEY(place,version) REFERENCES content, FOREIGN KEY(item,revision) REFERENCES content
) STRICT;
CREATE INDEX local_quotes ON offer(merchant,item,revision,quality,side);
CREATE TABLE account_carry(
    account TEXT NOT NULL REFERENCES account, customer TEXT NOT NULL REFERENCES actor,
    residual INTEGER NOT NULL, PRIMARY KEY(account,customer)
) STRICT;

CREATE TABLE persona(
    id TEXT PRIMARY KEY, sheet TEXT UNIQUE REFERENCES actor, profile TEXT NOT NULL, rev INTEGER NOT NULL
) STRICT;
CREATE TABLE memory(
    observer TEXT NOT NULL REFERENCES persona, event TEXT NOT NULL, at INTEGER NOT NULL, body TEXT NOT NULL,
    PRIMARY KEY(observer,event)
) STRICT;
CREATE INDEX recent_memory ON memory(observer,at DESC,event);
CREATE TABLE relationship(
    observer TEXT NOT NULL REFERENCES persona, subject TEXT NOT NULL REFERENCES persona,
    affection INTEGER NOT NULL, trust INTEGER NOT NULL, respect INTEGER NOT NULL, fear INTEGER NOT NULL,
    PRIMARY KEY(observer,subject), CHECK(observer<>subject)
) STRICT;
CREATE TABLE influence(
    observer TEXT NOT NULL, subject TEXT NOT NULL, event TEXT NOT NULL, stimulus TEXT, change TEXT NOT NULL,
    PRIMARY KEY(observer,subject,event), UNIQUE(observer,subject,stimulus),
    FOREIGN KEY(observer,event) REFERENCES memory, FOREIGN KEY(observer,subject) REFERENCES relationship
) STRICT;
CREATE TABLE faction_state(id TEXT PRIMARY KEY, profile TEXT NOT NULL) STRICT;
CREATE TABLE membership(
    faction TEXT NOT NULL REFERENCES faction_state, member TEXT NOT NULL REFERENCES persona,
    rank TEXT NOT NULL, title TEXT NOT NULL, basis TEXT NOT NULL,
    PRIMARY KEY(member,faction)
) STRICT;
CREATE INDEX faction_roster ON membership(faction,rank,member);
CREATE TABLE reputation(
    subject TEXT NOT NULL REFERENCES persona, kind TEXT NOT NULL, scope TEXT NOT NULL,
    standing TEXT NOT NULL, fame TEXT NOT NULL, basis TEXT NOT NULL,
    PRIMARY KEY(subject,kind,scope)
) STRICT;
CREATE TABLE local_case(
    jurisdiction TEXT NOT NULL, id TEXT NOT NULL, subject TEXT NOT NULL REFERENCES persona, details TEXT NOT NULL,
    PRIMARY KEY(jurisdiction,id)
) STRICT;
CREATE TABLE social_observation(
    viewer TEXT NOT NULL REFERENCES actor, id TEXT NOT NULL, kind TEXT NOT NULL,
    display TEXT NOT NULL, observed TEXT NOT NULL, rev INTEGER NOT NULL, PRIMARY KEY(viewer,id)
) STRICT;
CREATE INDEX known_social ON social_observation(viewer,rev DESC,id);
CREATE TABLE exposure(
    kind TEXT NOT NULL, party TEXT NOT NULL, payable TEXT NOT NULL, receivable TEXT NOT NULL,
    credit TEXT NOT NULL DEFAULT '0', authority TEXT, PRIMARY KEY(kind,party)
) STRICT;
CREATE INDEX live_book_offers ON offer(account) WHERE remaining<>'0';
CREATE INDEX live_fee_offers ON offer(fee_account) WHERE remaining<>'0';
CREATE INDEX contracts_by_payee ON obligation(credit,status);
CREATE TABLE overload(
    actor TEXT PRIMARY KEY REFERENCES actor, event TEXT UNIQUE NOT NULL REFERENCES scheduled,
    band TEXT NOT NULL, due INTEGER NOT NULL
) STRICT;
CREATE TABLE overload_history(
    event TEXT PRIMARY KEY REFERENCES scheduled, actor TEXT NOT NULL REFERENCES actor, at INTEGER NOT NULL,
    action TEXT NOT NULL REFERENCES transaction_log DEFERRABLE INITIALLY DEFERRED,
    result TEXT NOT NULL
) STRICT;
CREATE INDEX overload_audit ON overload_history(action);
PRAGMA user_version=6;
