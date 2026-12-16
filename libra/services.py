import re
from datetime import timedelta

from .models import Book, Copy, Loan, Payment, Person, Policy


class ValidationError(ValueError):
    """A deliberately user-facing validation message."""


def require(ok, message):
    if not ok:
        raise ValidationError(message)


def text(form, key, optional=False, size=150):
    value = form.get(key, "").strip()
    require("\x00" not in value, "Remove invalid characters from the form.")
    require((value or optional) and len(value) <= size, f"Check {key} (maximum {size} characters).")
    return value


def number(form, key, low=1, high=10000):
    value = form.get(key, "")
    require(
        re.fullmatch(r"[0-9]{1,9}", value) and low <= int(value) <= high,
        f"Enter {key} between {low} and {high}.",
    )
    return int(value)


def cents(form, key):
    raw = form.get(key, "")
    require(re.fullmatch(r"[0-9]{1,7}(\.[0-9]{1,2})?", raw), "Enter a valid monetary amount.")
    whole, _, fraction = raw.partition(".")
    return int(whole) * 100 + int(fraction.ljust(2, "0"))


def policy(db, f):
    p = db.get(Policy, 1) or Policy(id=1)
    currency = text(f, "currency")
    require(currency in ("USD", "GBP", "EUR", "INR", "CAD", "AUD"), "Unknown currency.")
    require(
        not p.currency or currency == p.currency or not db.query(Loan).first(),
        "Currency is locked after the first loan.",
    )
    p.name, p.contact = text(f, "library"), text(f, "contact", True)
    p.currency, p.days = currency, number(f, "days", 1, 365)
    p.ceiling, p.rate = number(f, "limit", 1, 100), cents(f, "rate")
    db.add(p)


def person(db, f, today, role="Member", user=None):
    u = user or Person(joined=today, role=role, active=True, revision=1)
    u.name, u.email = text(f, "name"), text(f, "email").lower()
    require(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", u.email), "Enter a valid email.")
    u.phone = text(f, "phone", True)
    if user:
        u.active = f.get("active") == "yes"
        u.revision += 1
    db.add(u)
    return u


def book(db, f, today, item=None):
    b = item or Book()
    b.title, b.author, b.category = [text(f, k) for k in ("title", "author", "category")]
    b.publisher = text(f, "publisher", True)
    b.description = text(f, "description", True, 2000)
    b.year = number(f, "year", 1, today.year + 1) if f.get("year") else None
    b.isbn = re.sub("[- ]", "", text(f, "isbn", True)).upper() or None
    if b.isbn:
        isbn = b.isbn
        valid = (
            re.fullmatch(r"\d{9}[\dX]", isbn)
            and sum((10 - i) * int(x.replace("X", "10")) for i, x in enumerate(isbn)) % 11 == 0
        )
        valid = valid or (
            re.fullmatch(r"97[89]\d{10}", isbn)
            and sum(int(x) * (1 + 2 * (i % 2)) for i, x in enumerate(isbn)) % 10 == 0
        )
        require(valid, "Invalid ISBN checksum.")
    count = number(f, "copies", 1, 1000)
    require(
        count >= len(b.copies),
        "Copies with inventory IDs cannot be removed. Archive the title instead.",
    )
    b.copies.extend(Copy() for _ in range(count - len(b.copies)))
    db.add(b)
    return b


def archive(b):
    require(len(b.available) == len(b.copies), "Return outstanding copies first.")
    b.archived = not b.archived


def issue(db, b, u, today):
    p = db.get(Policy, 1)
    require(u.active and u.role == "Member", "Choose an active member.")
    require(not b.archived and b.available, "No available copy.")
    require(sum(not l.returned for l in u.loans) < p.ceiling, "Borrowing limit reached.")
    db.add(
        Loan(
            member=u,
            copy=b.available[0],
            issued=today,
            rate=p.rate,
            due=today + timedelta(days=p.days),
        )
    )


def circulate(db, loan, action, today, amount=0):
    require(today >= loan.issued, "Check the system date.")
    if action == "pay":
        require(
            0 < amount <= loan.balance(today), "Payment must be positive and within the balance."
        )
        db.add(Payment(loan=loan, amount=amount, paid=today))
        return
    require(not loan.returned, "Already returned.")
    if action == "return":
        loan.returned = today
    elif action == "renew":
        require(
            not loan.renewed and today <= loan.due and loan.member.active,
            "Only active members can renew once, before a loan becomes overdue.",
        )
        loan.renewed = today
        loan.due += timedelta(days=db.get(Policy, 1).days)
    else:
        raise ValidationError("Unknown operation.")
