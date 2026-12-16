CREATE TABLE recovery (
    person_id INTEGER PRIMARY KEY REFERENCES person(id) ON DELETE CASCADE,
    digest TEXT UNIQUE NOT NULL,
    expires INTEGER NOT NULL,
    issued_by INTEGER NOT NULL REFERENCES person(id) ON DELETE CASCADE
);
CREATE INDEX login_owner ON login(person_id, expires);
