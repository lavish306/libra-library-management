import csv
import html
import json
import re
import unittest
from collections import Counter
from datetime import date
from hashlib import sha256
from io import BytesIO, StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PIL import Image
from sqlalchemy import text
from werkzeug.security import check_password_hash

from libra.app import create_app
from libra.db import transaction
from libra.models import Book, Loan, Person
from libra.render_demo import demo_app
from libra.reports import REPORTS
from libra.views import money


class Web(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)
        self.app = create_app(self.path, "local")
        self.app.testing = True
        self.engines = self.app.extensions["engines"]
        self.addCleanup(lambda: [e.dispose() for e in self.engines.values()])
        self.client = self.app.test_client()
        self.client.get("/environment")

    def post(self, action, **fields):
        with self.client.session_transaction() as s:
            csrf = s["csrf"]
        return self.client.post(
            "/", data=dict(csrf=csrf, action=action, **fields), follow_redirects=True
        )

    def setup_library(self):
        with self.client.session_transaction() as s:
            demo_csrf = s["csrf"]
        self.assertFalse((self.path / "production.sqlite").exists())
        welcome = self.post("switch")
        self.assertEqual(welcome.request.path, "/welcome")
        self.assertIn('href="/register"', welcome.text)
        self.assertIn('href="/login"', welcome.text)
        form = self.client.get("/register").data
        self.assertFalse((self.path / "production.sqlite").exists())
        self.assertIn(b"Set up", form)
        for key in [
            "name",
            "email",
            "password",
            "confirm",
            "library",
            "contact",
            "currency",
            "days",
            "limit",
            "rate",
        ]:
            self.assertIn(f'name="{key}"'.encode(), form)
        self.assertIn(b"selected>INR", form)
        self.assertIn(b'name="library" type="text" value="" required', form)
        self.assertNotIn(b"CGC Library", form)
        with self.client.session_transaction() as s:
            setup_csrf = s["csrf"]
            self.assertNotIn("login", s)
        self.assertNotEqual(demo_csrf, setup_csrf)
        self.login = {"email": "user@example.org", "password": "Testing-only123!"}
        landing = self.post(
            "setup",
            library="Local",
            name="Owner",
            days=10,
            limit=2,
            rate="1.50",
            currency="GBP",
            confirm=self.login["password"],
            **self.login,
        )
        self.assertIn(b"Borrowing trends", landing.data)
        self.assertIn("<title>Dashboard · Local · LIBRA 2.0</title>", landing.text)
        self.assertNotIn("CGC Library", landing.text)
        self.assertIn(b"Librarian", landing.data)
        self.assertIn("£0.00", landing.text)
        with self.client.session_transaction() as s:
            self.assertNotEqual(setup_csrf, s["csrf"])
            self.assertIn("login", s)
            self.assertEqual(s["environment"], "production")

    def test_isolation(self):
        self.setup_library()
        with transaction(self.engines["production"]) as db:
            self.assertEqual(db.query(Book).count(), 0)
            owner = db.query(Person).one()
            self.assertEqual(owner.role, "Librarian")
            self.assertTrue(owner.manages_staff)
            self.assertTrue(check_password_hash(owner.password, self.login["password"]))
        with transaction(self.engines["demo"]) as db:
            self.assertEqual(db.query(Book).count(), 50)

    def test_access(self):
        self.setup_library()
        self.assertEqual(self.client.post("/", data={"action": "role"}).status_code, 400)
        self.assertIn(b"Sign in", self.post("logout").data)
        self.assertIn(b"Sign in", self.client.get("/settings").data)
        self.assertIn(b"Borrowing trends", self.post("login", **self.login).data)
        self.post(
            "member",
            name="Reader",
            email="reader@example.org",
            password=self.login["password"],
            confirm=self.login["password"],
        )
        self.post("logout")
        self.assertIn(
            b"Reader",
            self.post("login", email="reader@example.org", password=self.login["password"]).data,
        )
        for path in ("/member?id=1", "/members", "/settings", "/reports"):
            self.assertEqual(self.client.get(path).status_code, 403)
        self.assertEqual(
            self.post("member", name="Other", email="other@example.org").status_code, 403
        )

    def test_reports(self):
        for kind in REPORTS:
            url = "/reports?report=" + kind
            with self.subTest(kind=kind):
                self.assertEqual(self.client.get(url).status_code, 200)
                result = self.client.get(url + "&csv=1")
                self.assertEqual(result.mimetype, "text/csv")
                self.assertGreater(len(result.data.splitlines()), 1)

    def test_circulation(self):
        self.post("book", title="=Example", author="New", category="Fiction", copies=1)
        self.post("member", name="New User", email="new@example.org")
        with transaction(self.engines["demo"]) as db:
            bid = db.query(Book).filter_by(title="=Example").one().id
            uid = db.query(Person).filter_by(name="New User").one().id
        self.assertIn(b"'=Example", self.client.get("/reports?csv=1").data)
        profile = f"/member?id={uid}"
        self.assertIn(f"/issue?member={uid}", self.client.get(profile).text)
        for key, value in (("member", uid), ("book", bid)):
            result = self.client.get(f"/issue?{key}={value}")
            self.assertEqual(result.status_code, 200)
            self.assertIn(f'value="{value}" selected', result.text)
            self.assertEqual(self.client.get(f"/issue?{key}=invalid").status_code, 400)
        self.assertEqual(self.client.get("/issue?member=1").status_code, 404)
        self.assertEqual(self.post("issue", member=uid, book=999999).status_code, 404)
        self.assertEqual(self.post("issue", member=999999, book=bid).status_code, 404)
        self.assertIn("Choose an active member", self.post("issue", member=1, book=bid).text)
        self.assertIn("Book issued.", self.post("issue", book=bid, member=uid).text)
        for path in (profile, "/history?q=Example"):
            self.assertIn("=Example", self.client.get(path).text)
        self.assertEqual(self.client.get(f"/issue?book={bid}").status_code, 409)
        self.assertIn(b"No available", self.post("issue", book=bid, member=uid).data)
        with transaction(self.engines["demo"]) as db:
            self.assertFalse(db.get(Book, bid).available)
            lid = db.query(Loan).filter_by(member_id=uid).one().id
        self.post("renew", id=lid)
        self.assertIn(b"renew once", self.post("renew", id=lid).data)
        self.post("return", id=lid)
        self.post("archive", id=bid)
        with transaction(self.engines["demo"]) as db:
            self.assertTrue(db.get(Book, bid).archived)
            self.assertTrue(db.get(Loan, lid).returned)
        self.assertIn(b"only be archived", self.post("delete", id=bid).data)

    def test_production_entry_choices(self):
        self.post("switch")
        fresh = self.client.get("/login")
        self.assertIn("No library registered yet", fresh.text)
        self.assertIn('href="/register"', fresh.text)
        self.assertNotIn('name="password"', fresh.text)
        self.post("switch")
        self.setup_library()
        self.post("switch")
        welcome = self.post("switch")
        self.assertEqual(welcome.request.path, "/welcome")
        self.assertIn('href="/register"', welcome.text)
        self.assertIn('href="/login"', welcome.text)
        signup = self.client.get("/register")
        self.assertIn("Create account", signup.text)
        self.assertNotIn('value="setup"', signup.text)
        self.assertEqual(self.post("setup").status_code, 403)
        with transaction(self.engines["production"]) as db:
            self.assertEqual(db.query(Person).count(), 1)
        error = self.post("login", email=self.login["email"], password="invalid")
        self.assertEqual(error.request.path, "/login")
        self.assertIn("not recognized", error.text)
        self.assertIn('href="/register"', error.text)
        self.assertIn('href="/environment"', error.text)
        self.assertIn("Borrowing trends", self.post("login", **self.login).text)

    @patch("libra.security.monotonic", side_effect=range(0, 10000, 65))
    def test_member_signup(self, clock):
        self.setup_library()
        self.post("member", name="New Reader", email="new@college.example")

        def invite():
            result = self.send(
                self.client, "invite", "/edit-member?id=2", id=2, current=self.login["password"]
            )
            return re.search(r'readonly value="([^"]+)"', result.text)[1]

        guest = self.device()
        fields = {
            "invitation": invite(),
            "email": "new@college.example",
            "password": "NewReader-123!",
            "confirm": "NewReader-123!",
        }

        def signup(**changes):
            return self.send(guest, "signup", "/register", **(fields | changes))

        self.assertEqual(signup(role="Librarian").status_code, 400)
        self.assertEqual(signup(manages_staff="1").status_code, 400)
        self.assertIn("invalid or expired", signup(invitation="").text)
        self.assertIn("invalid or expired", signup(email="different@college.example").text)
        with transaction(self.engines["production"]) as db:
            self.assertNotEqual(db.scalar(text("SELECT digest FROM recovery")), fields["invitation"])
            db.execute(text("UPDATE recovery SET expires=0"))
        self.assertIn("invalid or expired", signup().text)
        fields["invitation"] = invite()
        self.assertIn("invalid or expired", self.send(
            guest, "recover", "/forgot-password", code=fields["invitation"]
        ).text)
        self.assertIn("Passwords must match", signup(confirm="different").text)
        self.assertIn("signed in as a Member", signup().text)
        self.assertIn("New Reader", guest.get("/profile").text)
        self.assertEqual(guest.get("/settings").status_code, 403)
        self.send(guest, "logout")
        self.assertIn("invalid or expired", signup().text)
        self.assertIn("Create account", signup(email=self.login["email"]).text)
        with transaction(self.engines["production"]) as db:
            self.assertEqual(db.query(Person).count(), 2)
            member = db.query(Person).filter_by(role="Member").one()
            self.assertFalse(member.manages_staff)
            self.assertTrue(check_password_hash(member.password, fields["password"]))

    def test_library_identity(self):
        self.assertIn("CGC Library", self.client.get("/environment").text)
        renamed = self.post(
            "settings", library="Art & Design", currency="INR", days=14, limit=5, rate="5"
        )
        self.assertIn("<title>Settings · Art &amp; Design · LIBRA 2.0</title>", renamed.text)
        self.assertNotIn("CGC Library", self.client.get("/").text)
        self.assertIn("<strong>CGC Library</strong>", self.post("reset").text)
        self.setup_library()
        self.assertIn("libra-inventory.csv", self.client.get("/reports?csv=1").headers["Content-Disposition"])
        self.post("logout")
        self.assertIn("<title>Sign in · Local · LIBRA 2.0</title>", self.client.get("/login").text)
        self.assertNotIn("CGC Library", self.client.get("/register-library").text)

    def test_multiple_libraries(self):
        self.setup_library()
        self.post("book", title="Original inventory", author="Author", category="Test", copies=1)
        other = self.device()
        form = other.get("/register-library")
        self.assertIn("Register a new library", form.text)
        fields = {
            "library_id": "north-campus",
            "library": "North Campus Library",
            "name": "North Librarian",
            "email": self.login["email"],
            "password": "North-Password42!",
            "confirm": "North-Password42!",
            "currency": "INR",
            "days": 14,
            "limit": 4,
            "rate": "5",
        }
        self.assertEqual(
            other.post("/register-library", data={"action": "create-library"}).status_code, 400
        )
        created = self.send(other, "create-library", "/register-library", **fields)
        self.assertEqual(created.request.path, "/")
        self.assertIn("Your library ID is north-campus", created.text)
        self.assertIn("<title>Dashboard · North Campus Library · LIBRA 2.0</title>", created.text)
        self.assertNotIn("CGC Library", created.text)
        self.assertNotIn("Original inventory", other.get("/catalogue").text)
        self.send(
            other, "book", title="North inventory", author="Author", category="Test", copies=1
        )
        self.assertIn("North inventory", other.get("/catalogue").text)
        self.assertIn("Original inventory", self.client.get("/catalogue").text)
        self.assertNotIn("North inventory", self.client.get("/catalogue").text)
        self.assertIn(
            "already in use",
            self.send(self.client, "create-library", "/register-library", **fields).text,
        )
        self.assertIn("Original inventory", self.client.get("/catalogue").text)
        guest = self.device()
        selected = self.send(guest, "select-library", "/libraries", library_id="north-campus")
        self.assertIn("North Campus Library", selected.text)
        self.assertIn("not recognized", self.send(guest, "login", **self.login).text)
        self.assertIn(
            "Borrowing trends",
            self.send(guest, "login", email=fields["email"], password=fields["password"]).text,
        )
        self.assertEqual(self.send(guest, "setup").status_code, 403)
        self.assertIn("North Campus Library", self.send(guest, "logout").text)
        self.send(guest, "select-library", "/libraries", library_id="default")
        self.send(guest, "login", **self.login)
        self.assertIn("Original inventory", guest.get("/catalogue").text)
        self.assertNotIn("North inventory", guest.get("/catalogue").text)

    def test_login_limits_and_registration_lock(self):
        self.setup_library()
        self.assertEqual(self.post("setup").status_code, 403)
        self.post("logout")
        self.assertEqual(self.post("setup").status_code, 403)
        for _ in range(6):
            self.assertIn(
                "not recognized",
                self.post("login", email=self.login["email"], password="incorrect").text,
            )
        self.assertIn("five minutes", self.post("login", **self.login).text)
        for _ in range(7):
            response = self.post("login", **self.login)
        self.assertEqual(response.status_code, 429)
        self.assertIn("Retry-After", response.headers)

    def test_payment_replay(self):
        with transaction(self.engines["demo"]) as db:
            loan = next(l for l in db.query(Loan) if l.balance(date.today()) > 100)
            fields = {"id": loan.id, "balance": loan.balance(date.today()), "amount": "1"}
        self.assertIn("Payment recorded", self.post("pay", **fields).text)
        self.assertIn("balance has changed", self.post("pay", **fields).text)
        with transaction(self.engines["demo"]) as db:
            self.assertEqual(
                db.get(Loan, fields["id"]).balance(date.today()), fields["balance"] - 100
            )

    def test_production_cover_privacy_and_incomplete_setup(self):
        demo = self.client.get("/book?id=1")
        self.assertIn("https://covers.openlibrary.org/b/isbn/9780735211292-M", demo.text)
        self.setup_library()
        self.post(
            "book",
            title="Atomic Habits",
            author="James Clear",
            category="Self-development",
            year=2018,
            publisher="Avery",
            isbn="9780735211292",
            copies=1,
        )
        private = self.client.get("/book?id=1")
        self.assertIn("Atomic Habits", private.text)
        self.assertNotIn("openlibrary.org", private.text)
        self.assertNotIn("archive.org", private.headers["Content-Security-Policy"])
        with transaction(self.engines["production"]) as db:
            db.execute(text("DELETE FROM policy"))
        self.assertEqual(self.client.get("/").status_code, 503)
        self.assertEqual(self.post("setup").status_code, 503)

    def test_input_and_upload_boundaries(self):
        self.assertFalse(self.app.debug)
        self.assertEqual(self.client.post("/", data={"action": "reset"}).status_code, 400)
        self.assertEqual(self.client.get("/static/../instance/session.key").status_code, 404)
        self.assertEqual(self.client.get("/static/production.sqlite").status_code, 404)
        result = self.client.get("/catalogue", query_string={"q": "' OR 1=1 --"})
        self.assertIn("No matching records", result.text)
        self.assertEqual(result.headers["X-Frame-Options"], "DENY")
        self.assertEqual(result.headers["Cache-Control"], "no-store")
        fields = {
            "title": "<script>test</script>",
            "author": "Author",
            "category": "Test",
            "copies": 1,
        }
        for raw in (b"<svg/>", b"not a jpeg", b"x" * 500001):
            self.assertIn(
                "Choose a", self.post("book", cover=(BytesIO(raw), "test.jpg"), **fields).text
            )
        with transaction(self.engines["demo"]) as db:
            self.assertEqual(db.query(Book).count(), 50)
        buf = BytesIO()
        Image.new("RGB", (300, 450)).save(buf, format="PNG")
        buf.seek(0)
        self.assertIn("Book saved", self.post("book", cover=(buf, "../unsafe.png"), **fields).text)
        page = self.client.get("/catalogue?q=script").text
        self.assertIn("&lt;script&gt;test", page)
        self.assertNotIn(fields["title"], page)
        self.assertIn("data:image/jpeg;base64,", page)
        self.assertNotIn("unsafe.png", page)

    def test_render_demo_is_disposable(self):
        origin = "https://demo.onrender.com"
        with TemporaryDirectory() as folder, patch.dict(
            "os.environ",
            RENDER_EXTERNAL_HOSTNAME="demo.onrender.com",
            LIBRA_DATA=str(self.path),
            LIBRA_DEPLOYMENT="shared-production",
        ):
            app = demo_app(folder)
            engine = app.extensions["engines"]["demo"]
            try:
                c = app.test_client()
                self.assertEqual(set(app.extensions["engines"]), {"demo"})
                self.assertEqual(Path(engine.url.database).parent, Path(folder).resolve())
                self.assertEqual(c.get("/healthz", base_url=origin).status_code, 200)
                self.assertEqual(c.get("/healthz", base_url="https://wrong.example").status_code, 400)
                self.assertIn("CGC Library · LIBRA 2.0", c.get("/", base_url=origin).text)
                for path in ("/environment", "/libraries", "/register-library"):
                    self.assertEqual(c.get(path, base_url=origin).status_code, 403)
                self.assertFalse((Path(folder) / "production.sqlite").exists())
            finally:
                engine.dispose()

    def test_hosted_demo(self):
        with patch.dict("os.environ", LIBRA_HOST="demo.example.org"):
            app = create_app(self.path, "hosted-demo")
        self.addCleanup(app.extensions["engines"]["demo"].dispose)
        c = app.test_client()
        origin = "https://demo.example.org"
        landing = c.get("/", base_url=origin)
        self.assertIn("Secure", landing.headers["Set-Cookie"])
        self.assertEqual(c.get("/environment", base_url=origin).status_code, 403)
        with c.session_transaction(base_url=origin) as s:
            csrf = s["csrf"]
        self.assertEqual(
            c.post("/", base_url=origin, data={"action": "switch", "csrf": csrf}).status_code, 403
        )
        self.assertFalse((self.path / "production.sqlite").exists())

    def test_demo_profiles_and_history_after_reset(self):
        def check_profiles():
            self.assertIn("Profile: Prachi, Librarian", self.client.get("/").text)
            self.assertIn("<h2>Prachi</h2>", self.client.get("/profile").text)
            self.assertIn("Lavish", self.client.get("/members?q=Lavish").text)
            history = self.client.get("/history?q=Lavish").text
            self.assertIn('/member?id=3', history)
            self.assertIn("Lavish", self.client.get("/reports?report=borrowing&csv=1").text)
            self.assertIn("Profile: Lavish, Member", self.post("role", role="Member").text)
            self.assertIn("<h2>Lavish</h2>", self.client.get("/profile").text)
            self.assertEqual(self.client.get("/members").status_code, 403)
            self.post("role", role="Librarian")
            with transaction(self.engines["demo"]) as db:
                self.assertTrue(db.get(Person, 1).manages_staff)
                member = db.get(Person, 3)
                self.assertFalse(member.manages_staff)
                return [(loan.copy_id, loan.issued) for loan in member.loans]

        loans = check_profiles()
        self.assertTrue(loans)
        self.post("member", id=3, name="Guest", email="guest@college.example", active="yes")
        self.assertIn("Guest", self.client.get("/member?id=3").text)
        self.post("reset")
        self.assertEqual(check_profiles(), loans)

    def test_restart_and_reset(self):
        self.post("book", title="Persistent record", author="Staff", category="Test", copies=2)
        app = create_app(self.path, "local")
        self.addCleanup(app.extensions["engines"]["demo"].dispose)
        c = app.test_client()
        url = "/catalogue?q=Persistent"
        self.assertIn(b"Persistent record", c.get(url).data)
        self.post("reset")
        self.assertNotIn(b"Persistent record", c.get(url).data)

    def test_private_history_and_switch(self):
        self.setup_library()
        for name in ("Robin", "Taylor"):
            self.post(
                "member",
                name=name,
                email=name + "@example.org",
                password=self.login["password"],
                confirm=self.login["password"],
            )
            self.post("book", title=name + " Book", author="Author", category="Fiction", copies=1)
        self.post("issue", member=2, book=1)
        self.post("issue", member=3, book=2)
        self.post("logout")
        self.post("login", email="robin@example.org", password=self.login["password"])
        result = self.client.get("/history").data
        self.assertIn(b"Robin Book", result)
        self.assertNotIn(b"Taylor", result)
        activity = self.client.get("/history?view=activity").text
        self.assertIn("Robin Book", activity)
        self.assertNotIn("Taylor", activity)
        self.assertEqual(self.client.get("/member?id=3").status_code, 403)
        self.assertIn(b"CGC Library", self.post("switch").data)
        self.assertIn(b"Sign in", self.post("switch").data)
        with transaction(self.engines["production"]) as db:
            self.assertEqual(db.query(Loan).count(), 2)

    def test_validation_and_rollback(self):
        self.post("switch")
        bad = self.post(
            "setup",
            name="Owner",
            email="user@example.org",
            library="Local",
            days=14,
            rate="1",
            limit=5,
            currency="USD",
            password="weak",
            confirm="weak",
        )
        self.assertIn(b"12", bad.data)
        with transaction(self.engines["production"]) as db:
            from libra.models import Policy

            self.assertIsNone(db.get(Policy, 1))
            self.assertFalse(db.query(Person).count())
            self.assertEqual(db.scalar(text("select count(*) from login")), 0)
        with self.client.session_transaction() as s:
            self.assertNotIn("login", s)

    def test_role_permissions(self):
        self.post("role", role="Librarian")
        self.assertEqual(self.client.get("/settings").status_code, 200)
        self.assertIn(b"Demo data restored", self.post("reset").data)
        self.assertIn(
            b"Book saved",
            self.post("book", title="Title", author="Name", category="Test", copies=1).data,
        )
        self.post("role", role="Member")
        for action in (
            "reset",
            "account",
            "settings",
            "book",
            "delete",
            "return",
            "renew",
            "pay",
            "archive",
            "member",
        ):
            self.assertEqual(self.post(action).status_code, 403)
        self.assertEqual(self.post("issue", book=1, member=3).status_code, 403)
        self.assertEqual(self.client.get("/catalogue").status_code, 200)

    def test_localisation_and_reconciliation(self):
        landing = self.client.get("/").text
        for value in ("Prachi", "CGC Library", "LIBRA 2.0", date.today().strftime("%d %b %Y"), "₹"):
            self.assertIn(value, landing)
        self.assertNotIn("Admin", landing)
        self.assertIn("Lavish", self.client.get("/members?q=Lavish").text)
        self.assertEqual(money(123456789, "INR"), "₹12,34,567.89")
        self.assertEqual(money(123456789, "USD"), "$1,234,567.89")

        def rows(kind):
            data = self.client.get(f"/reports?report={kind}&csv=1").data.decode("utf-8-sig")
            return list(csv.DictReader(StringIO(data)))

        inventory = rows("inventory")
        categories = Counter(r["Category"] for r in inventory)
        for category, count in categories.items():
            self.assertIn(f'value="{count}" aria-label="{category}"', landing)
        chart = json.loads(html.unescape(re.search(r'data-series="([^"]+)"', landing)[1]))
        monthly = {r["Period"]: r for r in rows("monthly")}
        now = date.today()
        for index in range(6):
            year, month = divmod(now.year * 12 + now.month - 1 - index, 12)
            row = monthly.get(f"{year}-{month + 1:02}", {})
            for series in ("issued", "returned"):
                self.assertEqual(chart[series][-1 - index], int(row.get(series.title(), 0)))
        loans = rows("borrowing")
        active = [l for l in loans if l["Returned"] == "On loan"]
        self.assertEqual(
            sum(int(r["Copies"]) - int(r["Available"]) for r in inventory), len(active)
        )
        self.assertEqual(len(rows("overdue")), 9)
        self.assertEqual(sum(int(r["Loans"]) for r in rows("popular")), len(loans))
        self.assertEqual(sum(int(r["Issued"]) for r in rows("monthly")), len(loans))
        all_history = self.client.get("/?period=all").text
        all_chart = json.loads(html.unescape(re.search(r'data-series="([^"]+)"', all_history)[1]))
        self.assertEqual(sum(all_chart["issued"]), len(loans))
        self.assertEqual(sum(all_chart["returned"]), sum(r["Returned"] != "On loan" for r in loans))
        self.assertIn('href="/overdue"', landing)
        with transaction(self.engines["demo"]) as db:
            due_today = db.query(Loan).filter_by(returned=None).filter(Loan.issued < now).first()
            due_today.due = now
            title = due_today.copy.book.title
        dashboard = self.client.get("/").text
        self.assertIn('<a href="/loans?status=due-today">', dashboard)
        self.assertIn(html.escape(title), self.client.get("/loans?status=due-today").text)

        def paid(data):
            return sum(int(r["Collected INR"].replace(".", "")) for r in data)

        self.assertEqual(paid(rows("payments")), paid(rows("yearly")))
        total = sum(int(l["Balance INR"].replace(".", "")) for l in loans)
        self.assertIn(money(total, "INR"), landing)
        self.assertIn("₹", self.client.get("/reports?report=payments").text)
        self.assertIn(b"Currency is locked", self.post("settings", currency="USD").data)

    def test_catalogue_filter_and_covers(self):
        match = self.client.get("/catalogue?q=9781774200742&status=available").text
        self.assertIn('src="/static/covers/basicmotorcontrol.webp"', match)
        self.assertIn('loading="lazy"', match)
        self.assertNotIn("Project Management", match)
        fallback = self.client.get("/catalogue?q=grewal").text
        self.assertIn("<span>HEM</span>", fallback)
        self.assertNotIn("/static/covers/", fallback)
        self.assertIn("No matching records", self.client.get("/catalogue?q=%25").text)

    def test_librarian_delegation(self):
        self.setup_library()
        self.post(
            "account",
            role="Librarian",
            name="Vikram",
            email="staff@college.example",
            password=self.login["password"],
            confirm=self.login["password"],
        )
        self.post("logout")
        self.post("login", email="staff@college.example", password=self.login["password"])
        self.assertEqual(self.client.get("/settings").status_code, 200)
        self.assertEqual(self.client.get("/account?id=1").status_code, 403)
        self.assertEqual(self.post("account", id=1).status_code, 403)
        self.assertEqual(self.post("member", id=1).status_code, 403)

    def device(self):
        client = self.app.test_client()
        client.get("/environment")
        self.send(client, "switch")
        return client

    def send(self, client, action, path="/", **values):
        with client.session_transaction() as state:
            csrf = state["csrf"]
        return client.post(
            path, data={"action": action, "csrf": csrf, **values}, follow_redirects=True
        )

    def test_independent_sessions(self):
        self.setup_library()
        with self.client.session_transaction() as state:
            token = state["login"]
        with transaction(self.engines["production"]) as db:
            self.assertEqual(db.scalar(text("SELECT token FROM login")), sha256(token.encode()).hexdigest())
        second = self.device()
        self.send(second, "login", **self.login)
        self.assertIn("Active sessions (2)", self.client.get("/profile").text)
        self.send(second, "logout")
        self.assertIn("Active sessions (1)", self.client.get("/profile").text)
        self.send(second, "login", **self.login)
        self.assertEqual(second.post("/", data={"action": "revoke-others"}).status_code, 400)
        self.assertIn("Other sessions signed out", self.post("revoke-others").text)
        self.assertNotIn("Active sessions", second.get("/profile").text)
        self.send(second, "login", **self.login)
        new = "Different-Password42!"
        self.post("password", current=self.login["password"], password=new, confirm=new)
        for device in (second, self.client):
            self.assertNotIn("Active sessions", device.get("/profile").text)
        self.assertIn(
            "Borrowing trends", self.post("login", email=self.login["email"], password=new).text
        )
        with transaction(self.engines["production"]) as db:
            db.execute(text("UPDATE login SET expires=0"))
        self.assertNotIn("Active sessions", self.client.get("/profile").text)

    def test_assisted_recovery(self):
        self.setup_library()
        reader = {"email": "reader@example.org", "password": "Read-more-2026!"}
        self.post("member", name="Reader", confirm=reader["password"], **reader)
        member = self.device()
        self.send(member, "login", **reader)
        self.assertEqual(self.send(member, "role", role="Librarian").status_code, 403)
        self.assertEqual(self.send(member, "issue-code", "/edit-member", id=1).status_code, 403)
        self.assertEqual(self.send(member, "account", role="Librarian").status_code, 403)
        self.assertEqual(self.post("member", id=2, password="overwrite").status_code, 403)

        def issue():
            result = self.send(
                self.client, "issue-code", "/edit-member?id=2", id=2, current=self.login["password"]
            )
            self.assertEqual(result.headers["Cache-Control"], "no-store")
            return re.search(r'readonly value="([^"]+)"', result.text)[1]

        guest = self.device()
        new = "My-New-Password93!"

        def reset(code):
            return self.send(
                guest, "recover", "/forgot-password", code=code, password=new, confirm=new
            ).text

        self.assertEqual(
            guest.post("/forgot-password", data={"action": "recover"}).status_code, 400
        )
        code = issue()
        with transaction(self.engines["production"]) as db:
            self.assertNotEqual(db.scalar(text("SELECT digest FROM recovery")), code)
            db.execute(text("UPDATE recovery SET expires=0"))
        self.assertIn("invalid or expired", reset(code))
        old = issue()
        code = issue()
        self.assertIn("invalid or expired", reset(old))
        self.assertIn("Password reset.", reset(code))
        self.assertIn("invalid or expired", reset(code))
        self.assertNotIn("Active sessions", member.get("/profile").text)
        self.assertIn("not recognized", self.send(guest, "login", **reader).text)
        self.send(guest, "login", email=reader["email"], password=new)
        self.assertIn("Active sessions", guest.get("/profile").text)
        self.assertIn("Active sessions", self.client.get("/profile").text)

    def test_shared_production_and_privacy(self):
        with self.assertRaises(RuntimeError):
            create_app(self.path, "shared-production")
        self.setup_library()
        with patch.dict("os.environ", LIBRA_HOST="library.example"):
            app = create_app(self.path, "shared-production")
        self.addCleanup(app.extensions["engines"]["production"].dispose)
        self.assertNotIn("demo", app.extensions["engines"])
        c = app.test_client()
        origin = "https://library.example"
        self.assertEqual(c.get("/", base_url="http://library.example").status_code, 403)
        landing = c.get("/", base_url=origin)
        self.assertIn("Secure", landing.headers["Set-Cookie"])
        self.assertIn("Forgot password?", landing.text)
        self.assertNotIn("Demo mode", landing.text)
        self.assertEqual(c.get("/environment", base_url=origin).status_code, 403)
        with c.session_transaction(base_url=origin) as state:
            csrf = state["csrf"]

        def send(action, **fields):
            return c.post(
                "/",
                base_url=origin,
                data={"action": action, "csrf": csrf, **fields},
                follow_redirects=True,
            )

        for action in ("switch", "setup", "role"):
            self.assertEqual(send(action).status_code, 403)
        for email in ("unknown@example.org", self.login["email"]):
            self.assertIn(
                "Email or password not recognized.",
                send("login", email=email, password="wrong").text,
            )
        self.assertIn("Borrowing trends", send("login", **self.login).text)
