import itertools
import sqlite3
import unittest
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image
from sqlalchemy.exc import IntegrityError

from libra.covers import JACKETS
from libra.db import connect, transaction
from libra.services import Book, Loan, Policy, archive, book, circulate, issue, person


class Core(unittest.TestCase):
    def test_role_upgrade_preserves_records(self):
        with TemporaryDirectory() as folder:
            root = Path(__file__).resolve().parents[1] / "libra/migrations"
            conn = sqlite3.connect(Path(folder) / "production.sqlite")
            for version in ("001", "002"):
                conn.executescript((root / f"{version}.sql").read_text())
            conn.executescript("""
                PRAGMA user_version=2;
                INSERT INTO policy VALUES(1,'Existing',NULL,'EUR',14,4,125);
                INSERT INTO person VALUES(1,'Owner','owner@example.org',NULL,'Admin','sample-hash',1,'2023-01-01',8);
                INSERT INTO person VALUES(2,'Reader','reader@example.org',NULL,'Member',NULL,1,'2023-01-02',1);
                INSERT INTO person VALUES(3,'Staff','staff@example.org',NULL,'Librarian','other-hash',1,'2023-01-03',1);
                INSERT INTO book(id,title,author,category,archived) VALUES(7,'Example','Author','Fiction',0);
                INSERT INTO copy VALUES(14,7);
                INSERT INTO loan VALUES(21,14,2,'2024-02-01','2024-02-15','2024-02-18',NULL,125);
                INSERT INTO payment VALUES(32,21,375,'2024-02-18');
            """)
            conn.close()
            engine = connect(folder, "production")
            try:
                with engine.connect() as db:
                    run = db.exec_driver_sql
                    self.assertEqual(
                        run("select id,role,password,manages_staff from person order by id").all(),
                        [
                            (1, "Librarian", "sample-hash", 1),
                            (2, "Member", None, 0),
                            (3, "Librarian", "other-hash", 0),
                        ],
                    )
                    self.assertEqual(run("select currency,rate from policy").one(), ("EUR", 125))
                    self.assertEqual(
                        run(
                            "select member_id,copy_id,amount from payment join loan on loan.id=payment.loan_id"
                        ).one(),
                        (2, 14, 375),
                    )
                    self.assertFalse(run("pragma foreign_key_check").all())
                    with self.assertRaises(IntegrityError) as err:
                        run("update person set role='Admin' where id=1")
                    self.assertIn("CHECK constraint", str(err.exception))
            finally:
                engine.dispose()

    def test_collection_and_jackets(self):
        from libra.seed import initialize

        initialize(self.engine)
        with transaction(self.engine) as db:
            titles = db.query(Book).order_by(Book.id).all()
            self.assertEqual(len(titles), 50)
            self.assertEqual(titles[0].title, "Atomic Habits")
            self.assertEqual(titles[31].title, "The Fault in Our Stars")
            self.assertEqual(titles[32].isbn, "9780262046305")
            self.assertEqual(titles[32].monogram, "IA")
            self.assertEqual({b.isbn for b in titles if b.jacket}, set(JACKETS))
            for b in titles:
                if b.jacket:
                    with Image.open(
                        Path(__file__).resolve().parents[1] / "libra/static/covers" / b.jacket.file
                    ) as im:
                        self.assertEqual(im.size, (224, 290))
                        im.verify()
                    b.author = "Different author"
                    self.assertIsNone(b.jacket)

    def test_demo(self):
        from libra.seed import initialize

        initialize(self.engine)
        with transaction(self.engine) as db:
            original = db.query(Book).first().title
            db.query(Book).first().title = "Changed"
            self.assertEqual(db.query(Loan).filter_by(returned=None).count(), 52)
            for title in db.query(Book):
                self.assertEqual(len(title.isbn), 13)
                self.assertEqual(
                    sum(int(c) * (1 + 2 * (i % 2)) for i, c in enumerate(title.isbn)) % 10, 0
                )
                for copy in title.copies:
                    ordered = sorted(copy.loans, key=lambda l: l.issued)
                    for prior, current in itertools.pairwise(ordered):
                        self.assertLessEqual(prior.returned, current.issued)
        initialize(self.engine)
        with transaction(self.engine) as db:
            self.assertEqual(db.query(Book).first().title, "Changed")
        initialize(self.engine, True)
        with transaction(self.engine) as db:
            self.assertEqual(db.query(Book).first().title, original)

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.engine = connect(temp.name, "demo")
        self.addCleanup(self.engine.dispose)

    def test_lifecycle(self):
        now = date.today()
        with transaction(self.engine) as db:
            db.add(Policy(id=1, name="Test", days=7, rate=25, ceiling=2, currency="USD"))
            u = person(db, {"name": "Test", "email": "a@example.org"}, now)
            b = book(db, {"title": "Title", "author": "A", "category": "B", "copies": "1"}, now)
            issue(db, b, u, now)
            self.assertFalse(b.available)
            with self.assertRaises(ValueError):
                archive(b)
            l = db.query(Loan).one()
            late = now + timedelta(days=10)
            with self.assertRaises(ValueError):
                circulate(db, l, "renew", late)
            circulate(db, l, "return", late)
            self.assertEqual(l.balance(late), 75)
            circulate(db, l, "pay", late, 75)
        with transaction(self.engine) as db:
            self.assertEqual(db.query(Loan).one().balance(late), 0)
            self.assertEqual(len(db.query(Book).one().available), 1)
