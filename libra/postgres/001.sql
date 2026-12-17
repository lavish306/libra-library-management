CREATE TABLE policy (
    id integer PRIMARY KEY CHECK (id = 1), name text NOT NULL, contact text,
    currency text NOT NULL, days integer NOT NULL CHECK (days > 0),
    ceiling integer NOT NULL CHECK (ceiling > 0), rate integer NOT NULL CHECK (rate >= 0)
);
CREATE TABLE person (
    id serial PRIMARY KEY, name text NOT NULL, email text NOT NULL UNIQUE,
    phone text, role text NOT NULL CHECK (role IN ('Librarian','Member')),
    password text, active boolean NOT NULL, joined date NOT NULL,
    revision integer NOT NULL, manages_staff boolean NOT NULL DEFAULT false
);
CREATE TABLE book (
    id serial PRIMARY KEY, title text NOT NULL, author text NOT NULL,
    category text NOT NULL, isbn text UNIQUE, publisher text, year integer,
    description text, cover text, archived boolean NOT NULL
);
CREATE TABLE copy (id serial PRIMARY KEY, book_id integer NOT NULL REFERENCES book);
CREATE INDEX inventory ON copy(book_id);
CREATE TABLE loan (
    id serial PRIMARY KEY, copy_id integer NOT NULL REFERENCES copy,
    member_id integer NOT NULL REFERENCES person, issued date NOT NULL,
    due date NOT NULL CHECK (due > issued), returned date CHECK (returned >= issued),
    renewed date, rate integer NOT NULL CHECK (rate >= 0)
);
CREATE UNIQUE INDEX checked_out ON loan(copy_id) WHERE returned IS NULL;
CREATE INDEX borrower ON loan(member_id);
CREATE INDEX deadline ON loan(due);
CREATE INDEX volume ON loan(copy_id);
CREATE TABLE payment (
    id serial PRIMARY KEY, loan_id integer NOT NULL REFERENCES loan,
    amount integer NOT NULL CHECK (amount > 0), paid date NOT NULL
);
CREATE INDEX receipts ON payment(loan_id);
CREATE TABLE login (
    token text PRIMARY KEY, person_id integer NOT NULL REFERENCES person, expires bigint NOT NULL
);
CREATE INDEX login_owner ON login(person_id, expires);
CREATE TABLE attempt (id serial PRIMARY KEY, email text NOT NULL, stamp bigint NOT NULL);
CREATE INDEX attempts ON attempt(stamp);
CREATE TABLE recovery (
    person_id integer PRIMARY KEY REFERENCES person ON DELETE CASCADE,
    digest text UNIQUE NOT NULL, expires bigint NOT NULL,
    issued_by integer NOT NULL REFERENCES person ON DELETE CASCADE
);
