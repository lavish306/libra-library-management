# How LIBRA works

`main.py` starts Waitress on `127.0.0.1:5050`. Set `LIBRA_PORT` to use
another port or `LIBRA_NO_BROWSER=1` to skip opening a browser.
`libra.app.create_app` configures Flask, storage, sessions and routes.
The web app uses the `libra` package. The `library` folder contains the
separate command-line code.

## Choosing a library

| `LIBRA_DEPLOYMENT` | What the browser can open |
| --- | --- |
| `local` (default) | Demo and registered libraries on this computer |
| `hosted-demo` | A temporary sample library per browser |
| `hosted` | Demo and PostgreSQL libraries on one HTTPS site, via `libra.render_hosted` |
| `shared-production` | Registered libraries over HTTPS, with no demo |

Each local library has its own SQLite file. `policy.name` supplies the display
name. Changing the name does not change the library ID or move the file.
LIBRA uses the signed session to select the library. Requests cannot supply
a database path. Additional libraries are created in a temporary directory
and moved into place after setup succeeds.

On Render, visitors browse the same initial sample catalogue. The first
edit creates a private SQLite copy. A signed cookie selects it. Reset and
environment changes discard the copy. Idle copies expire after 30 minutes
and are cleaned up on the next demo request. One process supports 64 edited
workspaces at a time, each limited to 2,048 SQLite pages. New edits receive
HTTP 429 when all slots are in use.

Hosted Production uses a single PostgreSQL pool. Each library has a schema
derived from a validated ID. `SET LOCAL search_path` selects only that schema
for one transaction. A transaction-level advisory lock allows concurrent
reads and serializes writes within that library. A unique index also
prevents two open loans on the same copy. See [hosting](hosting.md).

## From request to response

1. Flask routes `/` and `/<page>` to `screen` in `libra/app.py`. Forms
   include an action and a CSRF token. The server checks the token on POST.
2. `access.py` checks the account and permissions. Members see their own
   loans, fines and receipts. Only a Librarian with staff management
   permission can manage other librarians.
3. `services.py` checks lending rules and validates changes. SQLAlchemy
   commits a successful transaction and rolls it back on an exception.
   Most successful forms redirect to a fresh page.
4. `views.py` prepares the page. The catalogue searches by title, author
   and ISBN, then loads the copies for the current page. Jinja escapes HTML.
   Chart.js draws the borrowing graph from counts supplied by the server.
   `reports.py` uses the same rows for the screen and the full CSV download.

## Records and lending rules

| Tables | Purpose |
| --- | --- |
| `policy` | One library name, currency, loan period, borrowing limit and daily fine |
| `person` | Contact details, role, staff permissions, account status and optional password hash. Email is unique within the library. |
| `login`, `attempt`, `recovery` | Sessions, failed sign-ins and a single expiring recovery code digest per recipient |
| `book`, `copy` | A title and its individual copies. A book can have an ISBN and an uploaded cover thumbnail. |
| `loan` | Links a member to a copy. Stores issue, due, renewal and return dates and the daily rate at checkout. |
| `payment` | One receipt per payment, linked to a loan |

A copy is available when it has no open loan. A unique index prevents two
open loans on one copy. A member with an active account can renew once,
up to and including the due date. The renewal adds the current loan period
to the due date. Dates follow the server's calendar.

Only titles with no loan history can be deleted. Return outstanding copies
before archiving a title. Archiving keeps its history.

The balance is **days late × the rate at checkout − payments**. It cannot
accrue before the due date and stops growing on return. For example, three
late days at ₹5 cost ₹15. A ₹6 payment leaves ₹9. Amounts are stored as
whole minor units, such as paise. Currency is locked after the first loan.

## Sessions and security

The first setup saves the policy, Librarian, password hash and login together.
Production uses Werkzeug's salted scrypt hashes. The signed cookie refers to
a server-side login that expires after eight hours. Sign-out revokes that
login. Changing a password or using a recovery code revokes all logins for
that account. See [accounts and recovery](accounts.md).

Cookies use HttpOnly and SameSite Strict. Hosted modes also require Secure.
Login failures are counted per email in the selected library. Additional request limits
are kept in memory per process. Cover uploads are limited to 500 KB. Pillow
checks the image and saves a small JPEG instead of the original file.

## Local storage, upgrades and backups

`LIBRA_DATA` selects a private folder. The default is `instance/`.
`libra/db.py` enables foreign keys and uses `BEGIN IMMEDIATE` to keep
simultaneous changes in order. Even reads can delay other requests.
Dashboard and report queries can load many rows into memory. Test with
your expected collection size before sharing the service.

Each database is checked when opened. SQLite's `application_id` separates
Demo from Production, not one Production library from another.
`user_version` tracks applied scripts in `libra/migrations/`. A newer
schema or a mode mismatch stops the application from opening the file.
Migration 003 needs SQLite 3.35 or newer. Add migrations in numeric order
and avoid embedded semicolons. Test upgrades on private copies first.

1. Stop all processes using the data folder. Back up the entire folder,
   including `libraries/` and `session.key`, to encrypted storage. Keep
   the matching software version. CSV exports are not complete backups.
2. To restore, keep the current folder intact. Restore the backup to a
   separate private directory and point `LIBRA_DATA` there. Never swap
   individual database files between libraries.
3. To invalidate old browser cookies, move the restored signing key to
   secure storage while stopped. LIBRA creates a new one on startup.
4. Start privately and check sign-in, stock, loans and receipts in every library.
