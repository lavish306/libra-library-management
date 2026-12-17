import os
import re
import secrets
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from io import BytesIO
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PIL import Image
from sqlalchemy.engine import make_url

from libra.admission import check_registration, registration_code
from libra.db import transaction
from libra.models import Book, Loan, Person
from libra.render_demo import demo_app
from libra.render_hosted import hosted_app
from libra.services import ValidationError

ORIGIN = "https://library.example"


class Visitor:
    def __init__(self, app):
        self.client = app.test_client()
        self.get("/")

    def get(self, path):
        return self.client.get(path, base_url=ORIGIN)

    def post(self, action, path="/", **fields):
        with self.client.session_transaction(base_url=ORIGIN) as state:
            csrf = state["csrf"]
        return self.client.post(
            path,
            base_url=ORIGIN,
            data=dict(action=action, csrf=csrf, **fields),
            follow_redirects=True,
        )


class Hosted(unittest.TestCase):
    def setUp(self):
        env = patch.dict(
            os.environ,
            RENDER_EXTERNAL_HOSTNAME="library.example",
            LIBRA_SECRET_KEY=secrets.token_urlsafe(48),
        )
        env.start()
        self.addCleanup(env.stop)

    def start(self, factory):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        app = factory(folder.name)
        app.testing = True
        self.addCleanup(app.extensions["workspaces"].close)
        for engine in app.extensions["engines"].values():
            self.addCleanup(engine.dispose)
        return app

    def test_registration_scope(self):
        key = secrets.token_hex(32)
        form = {"email": "owner@college.example"}
        form["registration"] = registration_code(key, "east", form["email"])
        check_registration(key, "east", form)
        with self.assertRaises(ValidationError):
            check_registration(key, "west", form)
        with self.assertRaises(ValidationError):
            check_registration(key, "east", dict(form, email="other@college.example"))
        with patch("itsdangerous.TimestampSigner.get_timestamp", return_value=1):
            form["registration"] = registration_code(key, "east", form["email"])
        with self.assertRaises(ValidationError):
            check_registration(key, "east", form)

    def test_private_demo(self):
        app = self.start(demo_app)
        a, b = Visitor(app), Visitor(app)
        self.assertIn(
            "sample address",
            a.post("member", name="Reader", email="a@example.org").text,
        )
        for client, name in [(a, "Amber"), (b, "Indigo")]:
            self.assertIn(
                "Account registered",
                client.post("member", name=name, email="reader@college.example").text,
            )
        self.assertNotIn("reader@college.example", b.get("/members?q=Amber").text)
        self.assertIn("Profile: Lavish", a.post("role", role="Member").text)
        self.assertEqual(a.post("reset").status_code, 403)
        a.post("role", role="Librarian")
        self.assertIn("reader@college.example", a.get("/members?q=Amber").text)
        self.assertIn("Demo data restored", a.post("reset").text)
        self.assertNotIn("reader@college.example", a.get("/members?q=Amber").text)
        self.assertIn("reader@college.example", b.get("/members?q=Indigo").text)
        app.extensions["workspaces"].lifetime = 0
        self.assertEqual(b.post("reset").status_code, 400)
        self.assertNotIn("reader@college.example", b.get("/members?q=Indigo").text)

    def test_demo_circulation(self):
        app = self.start(demo_app)
        a, b = Visitor(app), Visitor(app)
        self.assertIn(
            "Book saved",
            a.post(
                "book",
                title="River Atlas",
                author="Mira Sen",
                copies=1,
                category="Maps",
            ).text,
        )
        a.post("member", name="Reader", email="reader@college.example")
        with a.client.session_transaction(base_url=ORIGIN) as state:
            engine = app.extensions["workspaces"].items[state["workspace"]].engine
        with transaction(engine) as db:
            book = db.query(Book).filter_by(title="River Atlas").one().id
            reader = db.query(Person).filter_by(email="reader@college.example").one().id
            fine = next(l for l in db.query(Loan) if l.balance(date.today()) > 0)
            payment = {
                "id": fine.id,
                "balance": fine.balance(date.today()),
                "amount": "1.00",
            }
        self.assertIn("Book issued", a.post("issue", member=reader, book=book).text)
        with transaction(engine) as db:
            loan = db.query(Loan).filter_by(member_id=reader).one().id
        self.assertIn("Loan renewed", a.post("renew", id=loan).text)
        self.assertIn("Book returned", a.post("return", id=loan).text)
        self.assertIn("Payment recorded", a.post("pay", **payment).text)
        self.assertIn("River Atlas", a.get("/reports?report=borrowing&csv=1").text)
        self.assertIn(
            "Library settings saved",
            a.post(
                "settings",
                library="River Library",
                currency="INR",
                limit=4,
                days=8,
                rate="3.00",
            ).text,
        )
        self.assertIn("CGC Library", b.get("/").text)
        self.assertNotIn("River Atlas", b.get("/catalogue?q=atlas").text)
        a.post("reset")
        self.assertIn("CGC Library", a.get("/").text)
        self.assertNotIn("River Atlas", a.get("/catalogue?q=atlas").text)

    @unittest.skipUnless(
        os.getenv("LIBRA_TEST_POSTGRES"), "Requires a disposable PostgreSQL database"
    )
    def test_production(self):
        url = make_url(os.environ["LIBRA_TEST_POSTGRES"])
        if url.host != "127.0.0.1" or url.database != "libra_sandbox":
            self.fail("Use the local libra_sandbox test database only.")
        os.environ["DATABASE_URL"] = os.environ["LIBRA_TEST_POSTGRES"]
        app = self.start(hosted_app)
        slug = "campus-" + secrets.token_hex(6)
        password = secrets.token_urlsafe(24) + "!Aa1"
        credentials = {"email": "owner@college.example", "password": password}
        setup = dict(
            registration=registration_code(app.secret_key, slug, credentials["email"]),
            library="East Campus",
            name="Owner",
            days=7,
            rate="1.00",
            limit=2,
            confirm=password,
            currency="INR",
            **credentials,
        )

        def select(client):
            self.assertIn("Choose a library", client.post("switch").text)
            self.assertIn(
                "Library ID: <strong>" + slug,
                client.post("select-library", "/libraries", library_id=slug).text,
            )

        def login(app):
            client = Visitor(app)
            select(client)
            self.assertIn("Profile: Owner", client.post("login", **credentials).text)
            return client

        owner = Visitor(app)
        with patch.object(
            app.extensions["engines"]["production"], "connect",
            side_effect=AssertionError("Health probes must not wake PostgreSQL"),
        ):
            self.assertEqual(owner.get("/healthz").status_code, 200)
        self.assertIn("Switch environment", owner.get("/").text)
        self.assertIn("Welcome to Production", owner.post("switch").text)
        self.assertEqual(owner.post("setup", **setup).status_code, 403)
        self.assertIn("registration code", owner.post(
            "create-library", "/register-library", library_id=slug, **dict(setup, registration="")
        ).text)
        self.assertIn(
            "Passwords must match",
            owner.post(
                "create-library",
                "/register-library",
                library_id=slug,
                **dict(setup, confirm=""),
            ).text,
        )
        self.assertIn(
            "Profile: Owner",
            owner.post(
                "create-library", "/register-library", library_id=slug, **setup
            ).text,
        )
        self.assertIn(
            "already in use",
            owner.post(
                "create-library", "/register-library", library_id=slug, **setup
            ).text,
        )
        reader = Visitor(app)
        select(reader)
        self.assertNotIn("East Campus", reader.get("/login").text)
        unknown = Visitor(app)
        unknown.post("switch")
        self.assertIn("Sign in", unknown.post(
            "select-library", "/libraries", library_id=slug+"-other"
        ).text)
        self.assertIn("not recognized", unknown.post("login", **credentials).text)
        self.assertEqual(unknown.post("book", title="Denied").status_code, 403)
        self.assertIn("Account registered", owner.post(
            "member", name="Reader", email="reader@college.example"
        ).text)
        code = owner.post("invite", "/edit-member?id=2", id=2, current=password)
        invitation = re.search(r'readonly value="([^"]+)"', code.text)[1]
        self.assertIn(
            "Profile: Reader",
            reader.post(
                "signup",
                "/register",
                invitation=invitation,
                email="reader@college.example",
                password=password,
                confirm=password,
            ).text,
        )
        self.assertEqual(reader.get("/members").status_code, 403)
        self.assertEqual(reader.post("role", role="Librarian").status_code, 403)
        cover = BytesIO()
        Image.new("RGB", (24, 36), "green").save(cover, "PNG")
        cover.seek(0)
        self.assertIn(
            "Book saved",
            owner.post(
                "book",
                title="River Atlas",
                author="Mira Sen",
                copies=1,
                category="Maps",
                cover=(cover, "map.png"),
            ).text,
        )
        staff = login(app)
        with ThreadPoolExecutor(2) as threads:
            outcomes = list(
                threads.map(
                    lambda c: c.post("issue", member=2, book=1).text, [owner, staff]
                )
            )
        self.assertEqual(sum("Book issued." in s for s in outcomes), 1)
        self.assertEqual(sum("No available copy" in s for s in outcomes), 1)
        self.assertIn("River Atlas", reader.get("/loans").text)
        self.assertIn("Loan renewed", owner.post("renew", id=1).text)
        self.assertIn("Book returned", owner.post("return", id=1).text)
        self.assertIn("River Atlas", owner.get("/reports?report=borrowing&csv=1").text)
        self.assertIn(
            "Account registered",
            owner.post(
                "account",
                name="Desk",
                email="desk@college.example",
                password=password,
                confirm=password,
            ).text,
        )
        code = owner.post("issue-code", "/account?id=3", id=3, current=password)
        value = re.search(r'readonly value="([^"]+)"', code.text)[1]
        desk = Visitor(app)
        select(desk)
        new = password + "2"
        self.assertIn(
            "Password reset",
            desk.post(
                "recover", "/forgot-password", code=value, password=new, confirm=new
            ).text,
        )
        self.assertIn(
            "Profile: Desk",
            desk.post("login", email="desk@college.example", password=new).text,
        )
        self.assertEqual(desk.get("/account").status_code, 403)
        self.assertEqual(
            desk.post("backup-code", "/profile", current=new).status_code, 403
        )
        self.assertIn(
            "Library created",
            owner.post(
                "create-library",
                "/register-library",
                library_id=slug + "-west",
                **dict(setup, library="West Campus", registration=registration_code(
                    app.secret_key, slug+"-west", credentials["email"]
                )),
            ).text,
        )
        self.assertNotIn("River Atlas", owner.get("/catalogue").text)
        self.assertNotIn("reader@college.example", owner.get("/members").text)
        self.assertNotIn("River Atlas", owner.get("/history").text)
        self.assertNotIn("River Atlas", owner.get("/fines").text)
        self.assertEqual(owner.get("/member?id=2").status_code, 404)
        self.assertNotIn("River Atlas", owner.get("/catalogue?library_id=" + slug).text)
        self.assertIn("River Atlas", reader.get("/catalogue").text)
        self.assertIn("Profile: Prachi", owner.post("switch").text)
        self.assertNotIn("River Atlas", owner.get("/catalogue?q=river").text)
        owner.post("reset")
        for engine in app.extensions["engines"].values():
            engine.dispose()
        fresh = self.start(hosted_app)
        staff = login(fresh)
        self.assertIn("data:image/jpeg;base64,", staff.get("/catalogue?q=ATLAS").text)
        self.assertIn("River Atlas", staff.get("/history").text)
        returning = Visitor(fresh)
        select(returning)
        self.assertIn(
            "Profile: Reader",
            returning.post(
                "login", email="reader@college.example", password=password
            ).text,
        )
        code = staff.post("backup-code", "/profile", current=password)
        key = re.search(r'readonly value="([^"]+)"', code.text)[1]
        staff.post("logout")
        reset = {"code": key, "password": new, "confirm": new}
        self.assertIn(
            "Password reset", staff.post("recover", "/forgot-password", **reset).text
        )
        self.assertIn(
            "invalid or expired",
            staff.post("recover", "/forgot-password", **reset).text,
        )
        self.assertIn(
            "Profile: Owner",
            staff.post("login", email=credentials["email"], password=new).text,
        )
