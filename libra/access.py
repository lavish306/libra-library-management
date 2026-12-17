import secrets
import time
from datetime import UTC, datetime
from hashlib import sha256

from flask import abort, flash, g, session
from sqlalchemy import text
from werkzeug.security import check_password_hash, generate_password_hash

from .models import Person
from .services import require

DUMMY = generate_password_hash(secrets.token_urlsafe())
LIFETIME = 8 * 3600


def login_digest(token):
    return sha256(token.encode()).hexdigest()


def authenticate(db, action, form):
    if g.demo:
        if action == "role":
            role = form.get("role")
            require(role in ("Librarian", "Member"), "Unknown role.")
            workspace = session.get("workspace")
            edited = session.get("edited")
            session.clear()
            if workspace:
                session["workspace"] = workspace
                session["edited"] = edited
            session["role"] = role
            return None
        return (
            db.query(Person)
            .filter_by(role=session.get("role", "Librarian"), active=True)
            .order_by(Person.id)
            .first()
        )
    now = int(time.time())
    token = login_digest(session.get("login", ""))
    if action == "logout":
        db.execute(text("DELETE FROM login WHERE token=:t"), {"t": token})
        clear_production_session()
        return None
    if action != "login":
        uid = db.scalar(
            text("SELECT person_id FROM login WHERE token=:t AND expires>:now"),
            {"t": token, "now": now},
        )
        user = db.query(Person).filter_by(id=uid, active=True).first() if uid else None
        if session.get("login") and not user:
            session.pop("login", None)
            session["csrf"] = secrets.token_urlsafe()
        return user
    email = form.get("email", "").strip().lower()[:151]
    db.execute(text("DELETE FROM attempt WHERE stamp<=:cut"), {"cut": now - 300})
    count = db.scalar(text("SELECT count(*) FROM attempt WHERE email=:email"), {"email": email})
    if count >= 6 and g.full:
        check_password_hash(DUMMY, form.get("password", "")[:129])
        flash("Email or password not recognized.", "error")
        return None
    require(count < 6, "Too many attempts. Try again in five minutes.")
    user = db.query(Person).filter_by(email=email, active=True).first()
    valid = check_password_hash(
        user.password if user and user.password else DUMMY, form.get("password", "")[:129]
    )
    if not (valid and user and user.password):
        db.execute(
            text("INSERT INTO attempt(email,stamp) VALUES(:email,:stamp)"),
            {"email": email, "stamp": now},
        )
        flash("Email or password not recognized.", "error")
        return None
    db.execute(text("DELETE FROM attempt WHERE email=:email"), {"email": email})
    db.execute(
        text("DELETE FROM login WHERE expires<=:now OR token=:token"), {"now": now, "token": token}
    )
    bind_login(create_login(db, user))
    return None


def create_login(db, user):
    token = secrets.token_urlsafe(32)
    db.execute(
        text("INSERT INTO login VALUES(:token,:uid,:expires)"),
        {"token": login_digest(token), "uid": user.id, "expires": int(time.time()) + LIFETIME},
    )
    return token


def bind_login(token):
    clear_production_session()
    session.update(login=token, csrf=secrets.token_urlsafe())


def clear_production_session():
    session.clear()
    session.update(environment="production", library=g.get("library", "default"), _permanent=True)


def active_sessions(db):
    rows = db.execute(
        text(
            "SELECT token=:current, expires FROM login WHERE person_id=:uid AND expires>:now ORDER BY expires DESC"
        ),
        {"current": login_digest(session["login"]), "uid": g.user.id, "now": int(time.time())},
    )
    return [
        (
            current,
            datetime.fromtimestamp(end - LIFETIME, UTC).strftime("%d %b %Y, %H:%M UTC"),
        )
        for current, end in rows
    ]


def invalidate(db, user):
    db.execute(text("DELETE FROM login WHERE person_id=:uid"), {"uid": user.id})
    db.execute(
        text("DELETE FROM recovery WHERE person_id=:uid OR issued_by=:uid"), {"uid": user.id}
    )


def issue_code(db, target, current, *, backup=False, invite=False):
    if invite and (target.role != "Member" or target.password):
        abort(403)
    if backup:
        if target != g.user or not g.full or not g.user.manages_staff:
            abort(403)
    elif target == g.user or (target.role == "Librarian" and not g.user.manages_staff):
        abort(403)
    require(target.active, "Activate this account before issuing a code.")
    require(check_password_hash(g.user.password, current[:129]), "Current password is incorrect.")
    code = secrets.token_urlsafe(24)
    db.execute(
        text(
            "INSERT INTO recovery(person_id,digest,expires,issued_by) VALUES(:uid,:digest,:expires,:issuer) "
            "ON CONFLICT(person_id) DO UPDATE SET digest=excluded.digest, "
            "expires=excluded.expires, issued_by=excluded.issued_by"
        ),
        {
            "uid": target.id,
            "digest": sha256((("join:" if invite else "") + code).encode()).hexdigest(),
            "expires": int(time.time()) + (365 * 86400 if backup else 900),
            "issuer": g.user.id,
        },
    )
    return code


def recovery_account(db, code, *, invite=False):
    code = code.strip()
    require(len(code) == 32, "This code is invalid or expired. Ask for a new code.")
    token = ("join:" if invite else "") + code
    uid = db.scalar(
        text("SELECT person_id FROM recovery WHERE digest=:digest AND expires>:now"),
        {"digest": sha256(token.encode()).hexdigest(), "now": int(time.time())},
    )
    user = db.get(Person, uid) if uid else None
    require(user and user.active, "This code is invalid or expired. Ask for a new code.")
    if invite:
        require(
            user.role == "Member" and not user.password,
            "Ask your Librarian for a new invitation.",
        )
    return user


def authorize(page, action):
    staff = g.user.role == "Librarian"
    allowed = {"dashboard", "catalogue", "loans", "fines", "profile", "book", "history"}
    if staff:
        allowed.update(
            {"members", "reports", "member", "edit-book", "edit-member", "issue", "pay", "overdue"}
        )
        allowed.add("settings")
        if g.user.manages_staff:
            allowed.add("account")
    if page not in allowed:
        abort(403)
    if action == "account" and not g.user.manages_staff:
        abort(403)
    if action and not staff and action not in {"password", "revoke-others"}:
        abort(403)
