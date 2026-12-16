import csv
from collections import defaultdict
from io import StringIO

from flask import Response, abort

REPORTS = {
    "inventory": "Inventory",
    "borrowing": "Borrowing",
    "overdue": "Overdue",
    "members": "Member activity",
    "popular": "Popular books",
    "payments": "Fine collection",
    "monthly": "Monthly summary",
    "yearly": "Yearly summary",
}


def report(kind, books, members, loans, overdue, popular, today, currency, amount=None):
    def decimal_amount(value):
        return f"{value // 100}.{value % 100:02}"

    amount = amount or decimal_amount
    if kind not in REPORTS:
        abort(400)
    if kind == "inventory":
        return ("Title", "Author", "ISBN", "Category", "Copies", "Available"), [
            (b.title, b.author, b.isbn or "", b.category, len(b.copies), len(b.available))
            for b in books
        ]
    if kind in ("overdue", "borrowing"):
        return (
            "Title",
            "Copy",
            "Member",
            "Issued",
            "Due",
            "Returned",
            "Days late",
            "Balance " + currency,
        ), [
            (
                l.copy.book.title,
                l.copy_id,
                l.member.name,
                l.issued,
                l.due,
                l.returned or "On loan",
                l.late(today),
                amount(l.balance(today)),
            )
            for l in (overdue if kind == "overdue" else loans)
        ]
    if kind == "members":
        return ("ID", "Name", "Joined", "Total loans", "On loan", "Balance " + currency), [
            (
                u.id,
                u.name,
                u.joined,
                len(u.loans),
                sum(not l.returned for l in u.loans),
                amount(sum(l.balance(today) for l in u.loans)),
            )
            for u in members
        ]
    if kind == "popular":
        return ("Title", "Author", "Loans"), [
            (b.title, b.author, n) for b, n in popular.most_common()
        ]
    if kind == "payments":
        rows = [
            (p.paid, p.id, l.member.name, l.copy.book.title, amount(p.amount))
            for l in loans
            for p in l.payments
        ]
        return ("Date", "Receipt", "Member", "Title", "Collected " + currency), sorted(
            rows, reverse=True
        )
    buckets = defaultdict(lambda: [0, 0, 0, 0])

    def key(day):
        return day.isoformat()[: 7 if kind == "monthly" else 4]

    for l in loans:
        buckets[key(l.issued)][0] += 1
        if l.returned:
            buckets[key(l.returned)][1] += 1
        if l.renewed:
            buckets[key(l.renewed)][2] += 1
        for p in l.payments:
            buckets[key(p.paid)][3] += p.amount
    return ("Period", "Issued", "Returned", "Renewals", "Collected " + currency), [
        (k, a, b, c, amount(paid)) for k, (a, b, c, paid) in sorted(buckets.items(), reverse=True)
    ]


def export(kind, headings, rows):
    def safe(value):
        if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
            return "'" + value
        return value

    stream = StringIO(newline="")
    writer = csv.writer(stream, quoting=csv.QUOTE_ALL)
    writer.writerow(headings)
    writer.writerows(
        [safe(v.strftime("%d %b %Y") if hasattr(v, "strftime") else v) for v in row] for row in rows
    )
    return Response(
        "\ufeff" + stream.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename=libra-{kind}.csv"},
    )
