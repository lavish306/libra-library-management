ALTER TABLE person ADD COLUMN manages_staff INTEGER NOT NULL DEFAULT 0 CHECK(manages_staff IN (0,1));
UPDATE person SET manages_staff=1 WHERE role='Admin';
UPDATE login SET expires=0 WHERE person_id IN (SELECT id FROM person WHERE role='Librarian');
ALTER TABLE person ADD COLUMN next_role TEXT NOT NULL DEFAULT 'Member' CHECK(next_role IN ('Librarian','Member'));
UPDATE person SET next_role='Librarian' WHERE role IN ('Admin','Librarian');
ALTER TABLE person DROP COLUMN role;
ALTER TABLE person RENAME COLUMN next_role TO role;
