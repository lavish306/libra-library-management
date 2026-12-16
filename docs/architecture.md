# LIBRA 2.0 — design and operations

The product name and description come from `libra/__init__.py`. The
workspace reads the selected library's name from `policy.name`. The Demo
seed sets it to CGC Library; Production registration requires a name.
Changing the display name does not rename the library ID or its database.

`main.py` launches a local Waitress server. `libra.app:create_app` configures
Flask, a private session key, trusted hosts, cookie flags, request limits and
the allowed deployment. The earlier `library/` CLI modules remain as historical
source and are never imported by the web application. The `libra` module
and `LIBRA_*` environment variables retain their original names for upgrades.

## Request lifecycle

1. Validate CSRF on POST. Local mode reads a signed session choice, default
    demo. Hosted-demo and shared-production each pin one database and reject switching.
   The client cannot submit a database path or select a database by query.
2. Open one SQLAlchemy session on the selected engine. `access.py` authenticates
   its user and checks the role. `services.py` validates mutations. Session
   exit commits on success or rolls back on exception. Forms use 303 redirects.
3. `views.py` builds presentation data. Member loan queries are scoped to the
   signed-in ID and only aggregate availability is shown for other checkouts.
   Jinja autoescapes output. `reports.py` shares the same report rows between
   tables and full CSV downloads. Chart.js plots server-counted period buckets.
   Catalogue searches use a bound Unicode case-folded filter, SQL pagination
   and eager loading of only the selected page's stock and open checkouts.

## Identity and access

Migration 003 requires SQLite 3.35 or later. It maps the old privileged role
to Librarian, preserves the ability to manage staff for those accounts and
restricts the role column to Librarian or Member. The person table stays in
place, so identity keys, hashes, loan links, balances and contacts survive.
Existing operational librarians must sign in again after the permissions
change. They can now configure policy but cannot change other staff accounts.
New staff receive operational permissions. Members have personal read access,
catalogue browsing and self-service password changes only.

First setup commits policy, primary Librarian, scrypt hash and a fresh
random login token in one transaction. Only after commit is the prior cookie
state cleared and a fresh production session bound to that token with a new
CSRF value. Subsequent sign-ins require valid credentials; logout and leaving
production revoke the server token. Demo role switching has no production path.
SameSite Strict and HttpOnly apply locally; hosted modes also require Secure.
Migration 004 adds a session lookup index and a recovery table containing
one expiring code digest per recipient and the issuing Librarian's ID.
Redemption, password replacement and session invalidation share a single
immediate transaction. See [accounts and shared access](accounts.md).

## Schema

- One `policy` row per initialized library. `person` contains contact details,
  unique case-insensitive email, role, membership date/status and optional
  password hash. `login` and `attempt` store session and throttle state.
- `book` contains bibliographic information and optional unique normalized
  ISBN. `copy` is physical stock. Active inventory excludes archived titles.
  A copy is available iff no open loan references it. Physical inventory can
  grow; archive a title to retire it. Delete only never-loaned titles.
- `loan` links member and copy and records issue, due, renewal and return
  dates. A partial unique index prohibits two open loans on a copy. Renewals
  add the current loan period to the original due date, once, for active
  members on or before the due date. Dates use the machine's local calendar.
- Each late loan is its own fine record. The rate at issue is immutable.
  Charge = `max(0, (return date or today) − due date in days) × daily cents`.
  Payment rows are dated receipts linked to that loan. Remaining balance
  subtracts every receipt. Late open loans continue to accrue. Currency locks
  at first issue. All supported currencies use two fractional digits.
  INR defaults to Indian grouping. Dates are displayed as DD MMM YYYY;
  CSV amounts are machine-readable decimals with currency in the column name.

SQLite foreign keys are enabled per connection. Transactions use `BEGIN
IMMEDIATE`, serializing check-and-write operations, including bootstrap and
reset. This favors correctness on small installations over concurrency.
Dashboard/report processing loads records in memory; test scale before rollout.

## Migration and backup procedure

Each file has a distinct SQLite application ID. `db.py` checks it before
applying numbered SQL files in `libra/migrations` against `PRAGMA user_version`.
New versions append one contiguous `NNN.sql`; use simple semicolon-delimited
statements without embedded semicolons. Test upgrades on a private backup.
A newer schema or mode mismatch blocks opening. Production migrations run
only when that environment is entered.

Stop all processes using the installation. Copy the whole private data
directory to encrypted, access-controlled storage. Keep the installed code
version with the backup. To restore, stop the server, retain the current
directory separately, restore the complete matching backup to a private
directory and point `LIBRA_DATA` there. Verify login, inventory and receipts.
For a recovery that must invalidate existing cookies, move the restored
`session.key` aside while stopped so startup creates a new random key.
Do not exchange individual database files between modes.
