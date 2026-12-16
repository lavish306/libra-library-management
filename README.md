# LIBRA 2.0 — Library Management System

**[Open the live demo](https://libra-2-demo.onrender.com/)** · No login required.
Use fictional data only. Everyone shares the demo, and changes are temporary.
The first visit after 15 idle minutes can take about a minute.

LIBRA 2.0 helps colleges, schools and independent libraries manage catalogues,
physical copies, members, loans, overdue fines and payments. Each library
has its own name, accounts, records and borrowing policy.

The first local visit opens **CGC Library**, the demo library, without login.
Explore 50 titles, 96 synthetic student members and an editable INR policy,
or [register your own library](#start-a-real-library). This independent
project does not represent institutional endorsement.

![LIBRA 2.0 dashboard for the CGC Library demo](docs/dashboard.png)

## Features

- Search by title, author or ISBN. Track each physical copy separately.
- Register members, issue books, renew once and record returns.
- Calculate overdue charges and record full or partial payments.
- View borrowing trends and export eight reports as CSV.
- Manage separate libraries with their own accounts, catalogues and policies.

[Catalogue](docs/catalogue.png) · [Loans](docs/loans.png) · [Reports](docs/reports.png) · [Register a library](docs/setup.png)

## Technology

Python, Flask and Waitress serve HTML pages rendered with Jinja. SQLAlchemy
connects to SQLite. The browser uses CSS, JavaScript and Chart.js. Pillow
processes uploaded covers. No separate database server or Node build is required.

## Install and run locally

Install 64-bit Python 3.11 or newer with `pip`, `venv` and SQLite 3.35+
(tested locally on Python 3.15.2). Download and extract the source or run:

```sh
git clone https://github.com/lavish306/library-management.git
cd library-management
```

Open a terminal in the project folder and choose your launcher:

| System | Command |
| --- | --- |
| Windows | Double-click `start.bat` or run `.\start.bat` |
| Linux / macOS | `sh start.sh` |

The launcher builds `.venv`, installs requirements on first use or when
the list changes, starts Waitress on loopback, and opens the browser.
Installing Python packages requires a package index or a prefilled local
wheel cache. The desk works offline. Demo browsers request selected
[sample covers](docs/collection.md) from Open Library when online;
Production uses only local images. If no window opens, visit
**http://127.0.0.1:5050/**. Stop with Ctrl+C.

Manual alternative on Windows (PowerShell):

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

On Linux or macOS:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python main.py
```

## Try the demo

No demo password is needed. Use fictional details only. On a hosted demo
everyone shares the same sample data and anyone can reset it. Library
registration and real sign-in are available in Production, not in the public demo.

1. Tap the initials at top right to switch between **Librarian** and
   **Member**. Members can search available books and see their own profile,
   due dates, history and payments. Try searching for “Grewal” or “Deep Learning”.
   On desktop press `/`; on a phone tap the magnifier. Use the menu at top left
   to navigate; close with ×, the backdrop or Escape. Tables become labelled cards.
2. As Librarian, register a member under **Members**, then **Add book**. A title
   can represent multiple copies. **Issue book** chooses an available copy;
   the due date appears before checkout.
3. Under **Loans**, renew once or return the book. **History** retains the
   record. **Overdue** and **Fines** show real late days, daily rates and
   outstanding amounts. **Pay** records a payment already received; it
   does not charge a bank card.
4. Choose a report and **Export CSV**. **Settings** manages policy and staff.
5. **Reset demo data** at the bottom of the sidebar restores the sample
   library, discarding all demo edits. Command-line equivalent inside
   the activated environment: `python -m flask --app libra.app reset-demo`.
   If upgrading from an older demo, back up any edits and reset once to load
   the new seed. Startup never silently converts existing balances.

## Start a real library

Use **Demo mode → Confirm switch** on a trusted local computer. On the
Production welcome screen, choose **Register your library** for first setup
or **Create member account** to join the selected library as a Member. Returning users
choose **Sign in**. Use **Register a new library** to set up a separate library
at the same URL. Share its library ID so users can select it via **Choose a
library**. The original library ID is `default`; existing accounts are unchanged.
For setup, enter your own library name in the blank **Library name** field.
It appears alongside LIBRA 2.0 in the workspace and browser title. Changing
the name in Settings does not change the library ID. Enter the primary Librarian details,
password, currency, checkout period, member limit and daily fine (zero
disables new charges). INR is preselected; choose a different currency
before issuing the first loan if needed. **Create library** signs you in
immediately and opens an empty dashboard. After signing out, use your
registered email and password on the ordinary production sign-in screen.
Demo changes are never imported. After leaving Production, use **Choose a
library** to return to an additional library by ID.
Switching out logs the production account out. An expired browser cookie or
a new browser returns to demo; switch again to sign in.

The primary Librarian can create staff logins in **Settings → Add librarian**.
Librarians create members under **Members → Register member**. A record without
a password supports borrowing; use **Edit member → Set up or recover sign-in**
to let that member choose a password. Use a unique email for each account.

**My profile → Active sessions** shows your logins and signs out other devices.
Signing out normally ends only the current session. Changing your password
signs you out everywhere. **Forgot password?** uses an in-person code, not
email. See [recovery and shared HTTPS access](docs/accounts.md).
Keep the primary credentials secure. Protect the local OS account
and back up production before upgrades.

## Database and backups

LIBRA creates SQLite files and applies numbered migrations automatically.
The demo uses `instance/demo.sqlite`. The original library uses
`instance/production.sqlite`. Each additional library has its own
`instance/libraries/library-<id>/production.sqlite`. Uploaded thumbnails are
stored in the database. Stop the server before copying the entire private
data folder, including `session.key`, to secure backup storage.

## Deployment

For a disposable demo on Render Free, follow the [Render guide](docs/hosting.md).
The demo starts with fictional data each time the process starts. Render Free
can lose local files on sleep, restart or redeploy. Never use this setup for
real records. For shared access to a real library, see [HTTPS and persistent
storage](docs/accounts.md).

## Security

Production uses password hashes, role checks, expiring login records and
CSRF-protected forms. Member signup does not verify email ownership. Verify
identity before lending or giving out a recovery code. Protect the host and
backups: the SQLite files are not encrypted by the app. Never publish databases,
keys, exports or private screenshots.

## Configuration and tests

- Default private storage: `instance/` (`demo.sqlite`, optional
  `production.sqlite`, `session.key`). Never publish this directory.
- `LIBRA_DATA`: absolute private storage directory. `LIBRA_PORT`: local
  port. `LIBRA_NO_BROWSER=1`: suppress automatic launch.
- Run tests in the activated environment: `python -m unittest discover -v`.
- Browser checks: install Chrome and `python -m pip install playwright`, then
  `python -m tests.mobile`. Use `--screenshots` to refresh sample captures without remote covers.
  Both suites use temporary databases.
- [Architecture and backups](docs/architecture.md) · [Troubleshooting](docs/troubleshooting.md)
  · [Hosted demo](docs/hosting.md)
- [Mobile dashboard](docs/mobile.png) · [Tablet](docs/tablet.png) · [Loans](docs/loans.png) · [Book entry](docs/book.png)

## Author and license

Created by [lavish306](https://github.com/lavish306).

Application code: [MIT](LICENSE). See `third_party/` for software/font notices
and [sample collection and cover credits](docs/collection.md) for separate
artwork licences. Never include private data or keys in a contribution.
