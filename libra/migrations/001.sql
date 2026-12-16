CREATE TABLE policy(id INTEGER PRIMARY KEY CHECK(id=1), name TEXT NOT NULL, contact TEXT,
 currency TEXT NOT NULL, days INTEGER NOT NULL CHECK(days>0), ceiling INTEGER NOT NULL CHECK(ceiling>0),
 rate INTEGER NOT NULL CHECK(rate>=0));
CREATE TABLE person(id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE COLLATE NOCASE,
 phone TEXT, role TEXT NOT NULL CHECK(role IN ('Admin','Librarian','Member')), password TEXT,
 active INTEGER NOT NULL, joined DATE NOT NULL, revision INTEGER NOT NULL);
CREATE TABLE book(id INTEGER PRIMARY KEY, title TEXT NOT NULL, author TEXT NOT NULL, category TEXT NOT NULL,
 isbn TEXT UNIQUE, publisher TEXT, year INTEGER, description TEXT, cover TEXT, archived INTEGER NOT NULL);
CREATE TABLE copy(id INTEGER PRIMARY KEY, book_id INTEGER NOT NULL REFERENCES book);
CREATE INDEX inventory ON copy(book_id);
CREATE TABLE loan(id INTEGER PRIMARY KEY, copy_id INTEGER NOT NULL REFERENCES copy,
 member_id INTEGER NOT NULL REFERENCES person, issued DATE NOT NULL, due DATE NOT NULL CHECK(due>issued),
 returned DATE CHECK(returned>=issued), renewed DATE, rate INTEGER NOT NULL CHECK(rate>=0));
CREATE UNIQUE INDEX checked_out ON loan(copy_id) WHERE returned IS NULL;
CREATE INDEX borrower ON loan(member_id);
CREATE INDEX deadline ON loan(due);
CREATE INDEX volume ON loan(copy_id);
CREATE TABLE payment(id INTEGER PRIMARY KEY, loan_id INTEGER NOT NULL REFERENCES loan,
 amount INTEGER NOT NULL CHECK(amount>0), paid DATE NOT NULL);
CREATE INDEX receipts ON payment(loan_id);
