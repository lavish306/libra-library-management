import os
import re
import secrets
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory

from flask import Flask, abort, flash, g, redirect, render_template, request, session
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, OperationalError, SQLAlchemyError
from werkzeug.exceptions import HTTPException
from werkzeug.security import check_password_hash, generate_password_hash

from . import PRODUCT_DESCRIPTION, PRODUCT_NAME
from . import services as svc
from .access import (
    DUMMY,
    active_sessions,
    authenticate,
    authorize,
    bind_login,
    clear_production_session,
    create_login,
    invalidate,
    issue_code,
    login_digest,
    recovery_account,
)
from .admission import check_registration
from .db import connect, transaction
from .demo import DemoPool
from .models import Person, Policy
from .postgres import UnknownLibrary, check_registry, connect_postgres, library
from .security import RequestLimits
from .seed import DESIGNED_COVERS, initialize, sample_cover
from .views import money, show


def password(form):
    value = form.get("password", "")
    svc.require(
        12 <= len(value) <= 128
        and any(c.isalpha() for c in value)
        and any(c.isdigit() for c in value)
        and any(not c.isalnum() and not c.isspace() for c in value),
        "Use 12–128 characters including a letter, number and symbol.",
    )
    svc.require(value == form.get("confirm"), "Passwords must match.")
    return generate_password_hash(value)


def first_librarian(db, form, today):
    svc.policy(db, form)
    owner = svc.person(db, form, today, "Librarian")
    owner.manages_staff = True
    owner.password = password(form)
    db.flush()
    return create_login(db, owner)


def library_id(value):
    value = value.strip().lower()
    svc.require(
        re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", value) and len(value) <= 40,
        "Enter a library ID of up to 40 letters, numbers and hyphens.",
    )
    return value


def create_app(folder=None, deployment=None):
    app = Flask(__name__)
    app.jinja_env.globals.update(product_name=PRODUCT_NAME, product_description=PRODUCT_DESCRIPTION)
    app.jinja_env.filters["money"] = money
    app.jinja_env.filters["day"] = lambda d: d.strftime("%d %b %Y") if d else "—"
    deployment = deployment or os.environ.get("LIBRA_DEPLOYMENT", "local")
    if deployment not in ("local", "hosted-demo", "shared-production", "hosted"):
        raise ValueError("Invalid LIBRA_DEPLOYMENT.")
    full = deployment == "hosted"
    if full and (not folder or any(Path(folder).iterdir())):
        raise ValueError("Hosted mode requires a fresh temporary demo directory.")
    root = Path(folder or os.getenv("LIBRA_DATA") or app.instance_path).resolve()
    if root.is_relative_to(Path(app.static_folder).resolve()):
        raise ValueError("Choose a private storage folder outside the static directory.")
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    hosted = deployment == "hosted-demo"
    shared = deployment == "shared-production"
    if shared and not (root / "production.sqlite").is_file():
        raise RuntimeError("Complete local library setup before enabling shared production.")
    limits = RequestLimits()
    app.jinja_env.globals["sample_cover"] = sample_cover
    app.jinja_env.globals["designed_covers"] = DESIGNED_COVERS
    key = root / "session.key"
    if any(
        (root / name).is_symlink()
        or (root / name).resolve().is_relative_to(Path(app.static_folder).resolve())
        for name in ("session.key", "demo.sqlite", "production.sqlite")
    ):
        raise ValueError("Private storage must use regular files.")
    if full:
        secret = os.environ["LIBRA_SECRET_KEY"].encode()
        if len(secret) < 48:
            raise RuntimeError("Configure a strong signing key.")
    elif not key.exists():
        with os.fdopen(os.open(key, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb") as out:
            out.write(secrets.token_bytes(48))
    if not full:
        secret = key.read_bytes()
        if len(secret) != 48:
            raise RuntimeError("Invalid session key")
    app.config.update(
        DEBUG=False,
        SECRET_KEY=secret,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Strict",
        SESSION_COOKIE_SECURE=hosted or shared or full,
        SESSION_COOKIE_NAME="__Host-cgc" if shared or full else "libra",
        PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
        MAX_CONTENT_LENGTH=700000,
        MAX_FORM_MEMORY_SIZE=600000,
        MAX_FORM_PARTS=32,
        TRUSTED_HOSTS=[os.environ["LIBRA_HOST"]]
        if hosted or shared or full
        else ["localhost", "127.0.0.1"],
    )
    engines = app.extensions["engines"] = {}
    if shared:
        engines["production"] = connect(root, "production")
        with transaction(engines["production"]) as db:
            if (
                not db.get(Policy, 1)
                or not db.query(Person)
                .filter_by(role="Librarian", active=True, manages_staff=True)
                .first()
            ):
                raise RuntimeError(
                    "Complete local library setup before enabling shared production."
                )
    else:
        engines["demo"] = connect(root, "demo")
        initialize(engines["demo"])
    if full or hosted:
        pool = app.extensions["workspaces"] = DemoPool(root)
        app.teardown_request(pool.release)
    if full:
        engines["production"] = connect_postgres()
        check_registry(engines["production"])

    libraries = root / "libraries"

    def library_folder(slug):
        return libraries / f"library-{slug}"

    @lru_cache(maxsize=64)
    def library_engine(slug):
        if full or hosted:
            raise RuntimeError("Local storage is unavailable.")
        if slug == "default":
            if "production" not in engines:
                engines["production"] = connect(root, "production")
            return engines["production"]
        folder = library_folder(slug)
        if (
            libraries.is_symlink()
            or folder.is_symlink()
            or (folder / "production.sqlite").is_symlink()
            or not (folder / "production.sqlite").is_file()
        ):
            abort(404)
        return connect(folder, "production", pooled=False)

    def production(slug):
        if full:
            return library(engines["production"], slug, write=request.method == "POST")
        return transaction(library_engine(slug))

    def leave_library(form):
        if not g.demo and session.get("login"):
            with production(g.library) as db:
                authenticate(db, "logout", form)

    @app.cli.command("reset-demo")
    def reset():
        if shared or hosted or full:
            raise RuntimeError("Use the local demo for this command.")
        initialize(engines["demo"], True)
        print("Sample library restored.")

    @app.after_request
    def headers(response):
        sources = (
            " https://covers.openlibrary.org https://archive.org https://*.archive.org"
            if g.get("demo")
            else ""
        )
        response.headers.update(
            {
                "Content-Security-Policy": f"default-src 'self'; img-src 'self' data:{sources}; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
                "X-Content-Type-Options": "nosniff",
                "X-Frame-Options": "DENY",
                "Cross-Origin-Opener-Policy": "same-origin",
                "Cross-Origin-Resource-Policy": "same-origin",
                "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
                "Referrer-Policy": "no-referrer",
            }
        )
        if request.endpoint != "static":
            response.headers["Cache-Control"] = "no-store"
        if hosted or shared or full:
            response.headers["Strict-Transport-Security"] = "max-age=31536000"
        if response.status_code == 429:
            response.headers.setdefault("Retry-After", "60")
        return response

    @app.errorhandler(svc.ValidationError)
    @app.errorhandler(IntegrityError)
    @app.errorhandler(OperationalError)
    @app.errorhandler(SQLAlchemyError)
    def problem(error):
        if isinstance(error, UnknownLibrary):
            action = request.form.get("action")
            if action == "login":
                check_password_hash(DUMMY, request.form.get("password", "")[:129])
                flash("Email or password not recognized.", "error")
                return redirect("/login", 303)
            if action in ("signup", "recover"):
                flash("This code is invalid or expired. Ask for a new code.", "error")
                return redirect(request.path, 303)
            clear_production_session()
            return redirect("/login", 303)
        message = (
            str(error)
            if isinstance(error, svc.ValidationError)
            else (
                "Check for a duplicate email, ISBN or checkout."
                if isinstance(error, IntegrityError)
                else "Storage busy or unavailable. Check disk space and try again."
            )
        )
        if isinstance(error, IntegrityError) and request.form.get("action") == "signup":
            message = "Couldn’t create this account. Check your details or sign in if you already have an account."
        flash(message, "error")
        if request.method == "POST":
            return redirect(request.full_path.rstrip("?"), 303)
        return message, 503, {"Content-Type": "text/plain"}

    @app.errorhandler(HTTPException)
    def http_error(error):
        messages = {
            400: "This page expired or the request was invalid. Reload and try again.",
            403: "Your account does not have access to this page or action.",
            404: "We couldn't find that record.",
            409: "That title is no longer available. Choose another book.",
            413: "Choose a smaller cover image (up to 500 KB).",
            429: "Too many attempts. Please wait a minute and try again.",
            500: "We couldn’t complete your request. Check the record before trying again.",
            503: "Library storage needs attention. Check your backup before continuing.",
        }
        return render_template(
            "error.html", status=error.code, message=messages.get(error.code, error.name)
        ), error.code

    @app.route("/", defaults={"page": "dashboard"}, methods=["GET", "POST"])
    @app.route("/<page>", methods=["GET", "POST"])
    def screen(page):
        if (shared or full) and not request.is_secure:
            abort(403)
        post = request.method == "POST"
        f = request.form
        if any("\x00" in v for v in (*f.values(), *request.args.values())):
            abort(400)
        if post and (
            not session.get("csrf")
            or not secrets.compare_digest(session["csrf"].encode(), f.get("csrf", "").encode())
        ):
            abort(400, "This page expired. Reload it and try again.")
        session.setdefault("csrf", secrets.token_urlsafe())
        g.demo = hosted or (not shared and session.get("environment") != "production")
        g.hosted = hosted or shared
        g.full = full
        g.private_demo = g.demo and (full or hosted)
        g.shared = shared
        g.library = "default" if g.demo else session.get("library", "default")
        g.today = date.today()
        action = f.get("action") if post else None
        if full and g.demo and page in {"login", "register", "forgot-password", "welcome"}:
            if post:
                abort(403)
            return redirect("/environment")
        if post:
            if (
                not action
                or any(len(f.getlist(k)) != 1 for k in f)
                or len(request.files.getlist("cover")) > 1
            ):
                abort(400)
            limits.check(action, g.demo)
        if page in {"libraries", "register-library"}:
            if hosted:
                abort(403)
            if full and g.demo:
                if post:
                    abort(403)
                return redirect("/environment")
            if not post:
                return render_template("gate.html", gate=page)
            slug = library_id(f.get("library_id", ""))
            if page == "libraries" and action == "select-library":
                if full:
                    svc.require(slug != "default", "Enter the ID provided by your Librarian.")
                elif slug != "default":
                    svc.require(
                        (library_folder(slug) / "production.sqlite").is_file(),
                        "Library not found. Check the ID or ask your Librarian.",
                    )
                if not full and (slug != "default" or (root / "production.sqlite").exists()):
                    with production(slug) as db:
                        svc.require(db.get(Policy, 1), "This library has not been set up.")
                leave_library(f)
                g.library = slug
                clear_production_session()
                return redirect("/login", 303)
            if page != "register-library" or action != "create-library":
                abort(403)
            svc.require(slug != "default", "Choose a library ID other than default.")
            if full:
                check_registration(app.secret_key, slug, f)
                with library(engines["production"], slug, create=True) as db:
                    token = first_librarian(db, f, g.today)
                leave_library(f)
                g.library = slug
                bind_login(token)
                flash(f"Library created. Your library ID is {slug}.")
                return redirect("/", 303)
            if shared:
                with production(g.library) as db:
                    owner = authenticate(db, None, f)
                    if not owner or not owner.manages_staff or g.library != "default":
                        abort(403)
            target = library_folder(slug)
            if libraries.is_symlink():
                abort(503)
            libraries.mkdir(mode=0o700, exist_ok=True)
            svc.require(not target.exists(), "That library ID is already in use. Choose another.")
            # Publish only a closed, fully initialized database. Renaming over a
            # concurrent winner's nonempty directory cannot replace its records.
            with TemporaryDirectory(dir=libraries, prefix=".setup-") as staging:
                engine = connect(staging, "production")
                try:
                    with transaction(engine) as db:
                        token = first_librarian(db, f, g.today)
                finally:
                    engine.dispose()
                try:
                    Path(staging).rename(target)
                except OSError:
                    if target.exists():
                        raise svc.ValidationError(
                            "That library ID is already in use. Choose another."
                        ) from None
                    abort(503)
            leave_library(f)
            g.library = slug
            bind_login(token)
            flash(f"Library created. Your library ID is {slug}.")
            return redirect("/", 303)
        demo_engine = engines.get("demo")
        if g.private_demo:
            demo_engine = pool.acquire(demo_engine, action)
        if action == "switch":
            if hosted or shared:
                abort(403)
            leave_library(f)
            session.clear()
            session["environment"] = "production" if g.demo else "demo"
            session.permanent = True
            return redirect("/welcome" if g.demo else "/", 303)
        if page == "environment":
            if hosted or shared:
                abort(403)
            if g.demo:
                with transaction(demo_engine) as db:
                    g.demo_name = db.get(Policy, 1).name
            return render_template("gate.html", gate=page)
        mode = "demo" if g.demo else "production"
        if full and not g.demo and g.library == "default":
            if post:
                abort(403)
            return render_template("gate.html", gate="hosted-welcome")
        # An ID selects a sign-in form, not a public directory of libraries.
        if full and not g.demo and not session.get("login"):
            if not post:
                return production_gate(page if page in {"register", "forgot-password"} else "login", True)
            if action not in {"login", "signup", "recover"}:
                abort(403)
        if (
            mode == "production"
            and g.library == "default"
            and not shared
            and not post
            and not (root / "production.sqlite").exists()
        ):
            # Browsing the choices must not initialize a new database.
            return production_gate(page, registered=False)
        if action == "reset" and g.demo and session.get("role", "Librarian") == "Librarian":
            if not g.private_demo:
                initialize(demo_engine, True)
            session.clear()
            flash("Demo data restored.")
            return redirect("/", 303)
        with transaction(demo_engine) if g.demo else production(g.library) as db:
            g.policy = db.get(Policy, 1)
            if not g.policy:
                # A missing policy in a populated file must never reopen first-owner setup.
                if (
                    shared or full
                    or g.demo
                    or g.library != "default"
                    or db.query(Person.id).first()
                    or db.query(svc.Book.id).first()
                ):
                    abort(503)
                if post:
                    if action != "setup":
                        abort(403)
                    token = first_librarian(db, f, g.today)
                else:
                    return production_gate(page, registered=False)
            elif action == "signup":
                if g.demo or page != "register" or authenticate(db, None, f):
                    abort(403)
                if set(f) - {"action", "csrf", "invitation", "email", "password", "confirm"}:
                    abort(400)
                member = recovery_account(db, f.get("invitation", ""), invite=True)
                svc.require(
                    member.email == f.get("email", "").strip().lower(),
                    "This code is invalid or expired. Ask for a new code.",
                )
                member.password = password(f)
                invalidate(db, member)
                db.flush()
                token = create_login(db, member)
            else:
                if action == "setup":
                    if not g.demo:
                        flash("This library is already set up. Create a member account or sign in.")
                        return production_gate("register", registered=True), 403
                    abort(403)
                return workspace(db, page, action, f)
        # Bind only after the account and login have committed together.
        bind_login(token)
        flash(
            "Account created. You’re signed in as a Member."
            if action == "signup"
            else "Library created. You’re signed in as Librarian."
        )
        return redirect("/", 303)

    return app


def production_gate(page, registered):
    gate = "welcome"
    if page == "register":
        gate = "signup" if registered else "setup"
    elif page == "forgot-password":
        gate = "recovery" if registered else "unregistered"
    elif page == "login" or g.shared:
        gate = "login" if registered else "unregistered"
    return render_template("gate.html", gate=gate, registered=registered)


def workspace(db, page, action, f):
    if not g.demo and action == "role":
        abort(403)
    g.user = authenticate(db, action, f)
    if action == "recover":
        if g.demo or page != "forgot-password" or g.user:
            abort(403)
        user = recovery_account(db, f.get("code", ""))
        user.password = password(f)
        invalidate(db, user)
        db.execute(text("DELETE FROM attempt WHERE email=:email"), {"email": user.email})
        clear_production_session()
        flash("Password reset. Sign in with your new password.")
        return redirect("/login", 303)
    if not g.demo and (action == "logout" or action == "login" and not session.get("login")):
        return redirect("/login", 303)
    if action in ("login", "logout", "role"):
        return redirect("/", 303)
    if not g.user:
        if g.demo:
            session.pop("role", None)
            return redirect("/", 303)
        return production_gate(page, registered=True)
    if not g.demo and not action and page in {"welcome", "register", "login", "forgot-password"}:
        return redirect("/", 303)
    authorize(page, action)
    if action == "backup-code":
        if page != "profile" or g.demo:
            abort(403)
        code = issue_code(db, g.user, f.get("current", ""), backup=True)
        return render_template("gate.html", gate="code", code=code, backup=True)
    if action in {"issue-code", "invite"}:
        if g.demo or page not in {"account", "edit-member"}:
            abort(403)
        target = record(db, Person, f)
        if target.role != ("Librarian" if page == "account" else "Member"):
            abort(403)
        invite = action == "invite"
        code = issue_code(db, target, f.get("current", ""), invite=invite)
        return render_template("gate.html", gate="code", code=code, target=target, invite=invite)
    if request.method == "POST":
        target, message = mutate(db, action, f)
        db.flush()
        flash(message)
        return redirect(target, 303)
    if page == "profile" and not g.demo:
        g.sessions = active_sessions(db)
    return show(db, page)


def record(db, model, f, key="id"):
    obj = db.get(model, svc.number(f, key, 1, 999999999))
    if not obj:
        abort(404)
    return obj


def mutate(db, action, f):
    if action == "revoke-others":
        if g.demo:
            abort(403)
        db.execute(
            text("DELETE FROM login WHERE person_id=:uid AND token<>:current"),
            {"uid": g.user.id, "current": login_digest(session["login"])},
        )
        return "/profile", "Other sessions signed out."
    if action == "password":
        if g.demo:
            abort(403)
        svc.require(
            check_password_hash(g.user.password, f.get("current", "")[:129]),
            "Current password is incorrect.",
        )
        g.user.password = password(f)
        invalidate(db, g.user)
        clear_production_session()
        return "/login", "Password changed. Sign in again."
    if g.full and not g.demo and action in {"member", "account", "book", "issue"}:
        svc.require(
            db.scalar(text("SELECT coalesce(sum(pg_total_relation_size(oid)),0) FROM pg_class "
                           "WHERE relnamespace=current_schema()::regnamespace AND relkind='r'"))
            < 24 * 1024 * 1024,
            "This library has reached its storage limit. Contact the site operator.",
        )
    if action == "settings":
        if g.private_demo:
            svc.require(not f.get("contact"), "Leave contact details out of the demo.")
        svc.policy(db, f)
        return "/settings", "Library settings saved."
    if action in ("member", "account"):
        if g.private_demo:
            svc.require(
                f.get("email", "").strip().lower().endswith(".example") and not f.get("phone"),
                "Use a sample address such as reader@college.example and leave out phone numbers.",
            )
        user = record(db, Person, f) if f.get("id") else None
        role = "Librarian" if action == "account" else "Member"
        svc.require(f.get("role", role) == role, "Unknown role.")
        if user:
            if user.role != role:
                abort(403)
            if not g.demo and f.get("password"):
                abort(403)
            role = user.role
            svc.require(
                user != g.user or f.get("active") == "yes", "You cannot deactivate yourself."
            )
            svc.require(
                not g.demo or user.id > 3 or f.get("active") == "yes", "Keep demo profiles active."
            )
        old_email = user.email if user else None
        person = svc.person(db, f, g.today, role, user)
        if not g.demo and (f.get("password") or role != "Member" and not user):
            person.password = password(f)
        if user and not g.demo and (not user.active or user.email != old_email):
            invalidate(db, user)
        return (
            "/settings" if action == "account" else "/members"
        ), "Profile saved." if user else "Account registered."
    if action == "book":
        b = svc.book(db, f, g.today, record(db, svc.Book, f) if f.get("id") else None)
        image = request.files.get("cover")
        if image:
            from .covers import thumbnail

            b.cover = thumbnail(image)
        return "/catalogue", "Book saved."
    if action == "archive":
        svc.archive(record(db, svc.Book, f))
        return "/catalogue", "Catalogue updated."
    if action == "delete":
        b = record(db, svc.Book, f)
        svc.require(
            not any(c.loans for c in b.copies), "Titles with loan history can only be archived."
        )
        for copy in b.copies:
            db.delete(copy)
        db.delete(b)
        return "/catalogue", "Book deleted."
    if action == "issue":
        svc.issue(db, record(db, svc.Book, f, "book"), record(db, Person, f, "member"), g.today)
        return "/loans", "Book issued."
    if action in ("return", "renew", "pay"):
        loan = record(db, svc.Loan, f)
        if action == "pay":
            svc.require(
                f.get("balance") == str(loan.balance(g.today)),
                "The balance has changed. Check the payment history before continuing.",
            )
        svc.circulate(db, loan, action, g.today, svc.cents(f, "amount") if action == "pay" else 0)
        return ("/fines" if action == "pay" else "/loans"), {
            "return": "Book returned.",
            "renew": "Loan renewed.",
            "pay": "Payment recorded.",
        }[action]
    abort(400)
