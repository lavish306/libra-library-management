from collections import Counter
from datetime import datetime, timedelta
from urllib.parse import urlencode

from flask import abort, g, render_template, request
from sqlalchemy import func, or_
from sqlalchemy.orm import selectinload

from .models import Book, Copy, Loan, Person
from .reports import REPORTS, export, report

TREND_PERIODS = (("7", "7D"), ("30", "30D"), ("6", "6M"), ("12", "1Y"), ("all", "All"))


def money(value, currency=None):
    currency = currency or g.policy.currency
    prefix = {"USD": "$", "INR": "₹", "GBP": "£", "EUR": "€", "CAD": "CA$", "AUD": "A$"}[currency]
    whole, fraction = divmod(abs(value), 100)
    grouped = f"{whole:,}"
    if currency == "INR" and whole >= 1000:
        digits = str(whole)
        groups = [digits[-3:]]
        digits = digits[:-3]
        while digits:
            groups.append(digits[-2:])
            digits = digits[:-2]
        grouped = ",".join(reversed(groups))
    return f"{'-' if value < 0 else ''}{prefix}{grouped}.{fraction:02}"


def trend(loans, today, period):
    daily = period in {"7", "30"}
    first = min((loan.issued for loan in loans), default=today)
    months = (today.year - first.year) * 12 + today.month - first.month + 1
    yearly = period == "all" and months > 36
    if daily:
        dates = [today - timedelta(days=i) for i in range(int(period) - 1, -1, -1)]
        fmt = "%d %b"
    elif yearly:
        dates = [
            today.replace(year=year, month=1, day=1) for year in range(first.year, today.year + 1)
        ]
        fmt = "%Y"
    else:
        dates = [today.replace(day=1)]
        count = max(1, months) if period == "all" else int(period)
        for _ in range(count - 1):
            dates.insert(0, (dates[0] - timedelta(days=1)).replace(day=1))
        fmt = "%b %y" if period == "all" else "%b"

    def series(field):
        counts = Counter()
        for loan in loans:
            day = getattr(loan, field)
            if day and day <= today:
                bucket = day if daily else day.replace(day=1, month=1 if yearly else day.month)
                counts[bucket] += 1
        return [counts[d] for d in dates]

    return {
        "labels": [d.strftime(fmt) for d in dates],
        "titles": [d.strftime("%d %b %Y" if daily else "%Y" if yearly else "%b %Y") for d in dates],
        "issued": series("issued"),
        "returned": series("returned"),
    }


def query_id(args, key):
    if key not in args:
        return None
    value = args[key]
    if len(args.getlist(key)) != 1 or not (value.isascii() and value.isdigit() and len(value) <= 9):
        abort(400)
    if int(value) < 1:
        abort(400)
    return int(value)


def show(db, page):
    staff = g.user.role == "Librarian"
    today = g.today
    due = today + timedelta(days=g.policy.days)
    args = request.args
    q = args.get("q", "").strip().casefold()
    group = args.get("category", "")
    status = args.get("status", "")
    activity_view = page == "history" and args.get("view") == "activity"
    item_id = query_id(args, "id")
    stock = selectinload(Book.copies).selectinload(Copy.loans.and_(Loan.returned.is_(None)))
    needs_inventory = page in ("dashboard", "issue", "edit-book", "reports")
    books = (db.query(Book).options(stock).order_by(Book.title).all()) if needs_inventory else []
    if page == "book":
        books = db.query(Book).filter_by(id=item_id).all()
    catalogue = [b for b in books if not b.archived]
    users = (
        db.query(Person).order_by(Person.name).all()
        if staff
        and page
        in (
            "dashboard",
            "members",
            "issue",
            "member",
            "edit-member",
            "account",
            "settings",
            "reports",
        )
        else [g.user]
    )
    members = [u for u in users if u.role == "Member"]
    active = [u for u in members if u.active]
    if page == "issue":
        selected_member = query_id(args, "member")
        selected_book = query_id(args, "book")
        if selected_member and not any(u.id == selected_member for u in active):
            abort(404)
        if selected_book and not any(b.id == selected_book and b.available for b in catalogue):
            abort(409)
    query = db.query(Loan).options(
        selectinload(Loan.payments),
        selectinload(Loan.copy).selectinload(Copy.book),
        selectinload(Loan.member),
    )
    if not staff:
        query = query.filter_by(member_id=g.user.id)
    if page in ("member", "profile"):
        query = query.filter_by(member_id=item_id if page == "member" else g.user.id)
    show_loans = page in (
        "dashboard",
        "loans",
        "overdue",
        "history",
        "member",
        "profile",
        "fines",
        "pay",
        "reports",
    )
    if page in ("loans", "overdue"):
        query = query.filter_by(returned=None)
    if page == "loans" and status == "due-today":
        query = query.filter(Loan.due == today)
    if page == "loans" and status == "overdue":
        query = query.filter(Loan.due < today)
    if page in ("fines", "pay"):
        query = query.filter(Loan.due < today, Loan.rate > 0)
    loans = query.order_by(Loan.issued.desc(), Loan.id.desc()).all() if show_loans else []
    overdue_count = (
        db.query(Loan).filter(Loan.returned.is_(None), Loan.due < today).count() if staff else 0
    )
    out = [l for l in loans if not l.returned]
    overdue = sorted([l for l in out if l.due < today], key=lambda l: l.due)
    due_today = sum(l.due == today for l in out) if page == "dashboard" else 0
    fines = [l for l in loans if l.late(today) * l.rate]
    total = sum(l.balance(today) for l in fines)
    overdue_balance = sum(l.balance(today) for l in overdue) if page == "dashboard" else 0
    copies = sum(len(b.copies) for b in catalogue)
    available = sum(len(b.available) for b in catalogue)
    popular = (
        Counter(l.copy.book for l in loans if not l.copy.book.archived)
        if page in ("dashboard", "reports")
        else Counter()
    )
    categories = Counter(b.category for b in catalogue)
    events = []
    for l in loans if page == "dashboard" or activity_view else ():
        events.append((l.issued, "Issued", l))
        if l.returned:
            events.append((l.returned, "Returned", l))
        if l.renewed:
            events.append((l.renewed, "Renewed", l))
        events.extend((p.paid, "Paid " + money(p.amount), l) for p in l.payments)
    events.sort(key=lambda e: (e[0], e[2].id, e[1]), reverse=True)
    period = args.get("period", "6")
    if period not in dict(TREND_PERIODS):
        abort(400)
    chart = trend(loans, today, period) if page == "dashboard" else None
    trend_periods = TREND_PERIODS

    def find(items):
        item = next((x for x in items if x.id == item_id), None)
        if not item:
            abort(404)
        return item

    book = person = loan = None
    if page == "book" or page == "edit-book" and item_id:
        book = find(books if staff else catalogue)
    if page == "member" or page == "edit-member" and item_id:
        person = find(members)
    if page == "account" and item_id:
        person = find(users)
    if page == "profile":
        person = g.user
    if page == "pay":
        loan = find(fines)
    if page == "reports":
        choices = REPORTS
        kind = args.get("report", "inventory")
        headings, records = report(
            kind,
            catalogue,
            members,
            loans,
            overdue,
            popular,
            today,
            g.policy.currency,
            amount=None if args.get("csv") == "1" else money,
        )
        if args.get("csv") == "1":
            return export(kind, headings, records)
        records = [
            tuple(v.strftime("%d %b %Y") if hasattr(v, "strftime") else v for v in row)
            for row in records
        ]
    if person:
        loans = [l for l in loans if l.member == person]
    if page == "catalogue":
        # Keep off-page thumbnails, copy inventory and loan history out of search.
        archived = staff and status == "archived"
        categories = [
            name for (name,) in db.query(Book.category).filter_by(archived=archived).distinct()
        ]
        catalogue = db.query(Book).filter_by(archived=archived)
        if group:
            catalogue = catalogue.filter(Book.category == group)
        if q and db.get_bind().dialect.name == "postgresql":
            catalogue = catalogue.filter(
                or_(*(func.strpos(func.lower(c), args["q"].strip().lower()) > 0
                      for c in (Book.title, Book.author, Book.isbn)))
            )
        elif q:
            catalogue = catalogue.filter(
                or_(
                    *(
                        func.instr(func.casefold(column), q) > 0
                        for column in (Book.title, Book.author, Book.isbn)
                    )
                )
            )
        if status == "available":
            catalogue = catalogue.filter(Book.copies.any(~Copy.loans.any(Loan.returned.is_(None))))
    if page == "members":
        members = [
            u
            for u in members
            if q in f"{u.name} {u.email} M{u.id:04}".casefold()
            and (not status or u.active == (status == "active"))
        ]
    rows = {"overdue": overdue, "loans": out, "fines": fines}.get(page, loans)
    rows = [
        l
        for l in rows
        if q in f"{l.copy.book.title} {l.member.name} {l.copy_id}".casefold()
        and (page != "fines" or not status or bool(l.balance(today)) == (status == "unpaid"))
    ]
    greeting = (
        "morning"
        if datetime.now().hour < 12
        else "afternoon"
        if datetime.now().hour < 18
        else "evening"
    )
    if page in (
        "catalogue",
        "members",
        "history",
        "reports",
        "loans",
        "overdue",
        "fines",
        "profile",
        "member",
    ):
        items = (
            catalogue
            if page == "catalogue"
            else members
            if page == "members"
            else records
            if page == "reports"
            else events
            if activity_view
            else rows
        )
        size = 25
        count = items.count() if page == "catalogue" else len(items)
        pages = max(1, (count + size - 1) // size)
        current = min(pages, max(1, args.get("p", 1, type=int)))

        def page_link(n):
            return "?" + urlencode({**args.to_dict(), "p": n})

        if page == "catalogue":
            items = items.options(stock).order_by(Book.title, Book.id)
        visible = items[(current - 1) * size : current * size]
    return render_template("workspace.html", **locals())
