# LIBRA 2.0 — Library Management System

LIBRA helps a librarian answer three everyday questions: Which copies are
available? Who borrowed a book? When is it due? Members can also look up
books and check their own loans, returns and fines.

**[Try the live demo](https://libra-2-demo.onrender.com/)** · No password needed.
If the demo is asleep, the first visit can take about a minute.

## Screenshots

![CGC Library dashboard showing loans, returns and popular books](docs/dashboard.png)

| Catalogue | Current loans | Member profile |
| --- | --- | --- |
| ![Search the catalogue](docs/catalogue.png) | ![Renew or return a copy](docs/loans.png) | ![Lavish's sample borrowing history](docs/member.png) |

[Add a book](docs/book.png) · [View reports](docs/reports.png) · [Set up a library](docs/setup.png)

## Features

- Search by title, author or ISBN. Track each physical copy separately.
- Register members and give librarians their own accounts.
- Issue a book, renew it once or record its return.
- Calculate overdue fines and record full or partial payments. LIBRA does not charge cards.
- See borrowing trends and download eight reports as CSV files.
- Run several libraries at one address. Each has its own name, accounts, catalogue and lending rules.

## Technology

Python, Flask and Waitress serve the application. SQLAlchemy connects to
SQLite. Jinja renders the pages, with CSS and JavaScript for the interface.
Chart.js draws the graphs. Pillow prepares uploaded book covers.

## Run locally

Install Python 3.11 or newer with `pip`, `venv` and SQLite 3.35 or newer.
Download the source from GitHub or clone it:

```sh
git clone https://github.com/lavish306/libra-library-management.git
cd libra-library-management
```

On Windows, run `.\start.bat`. On Linux or macOS, run `sh start.sh`.
The launcher creates a virtual environment, installs the packages and
opens [localhost](http://127.0.0.1:5050/). Press **Ctrl+C** to stop the server.

### Manual installation

Use these commands instead of the launcher if you prefer to install the packages yourself.

**Windows (PowerShell)**

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

**Linux or macOS**

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python main.py
```

You need internet access to download packages. Once installed, the local
app works offline. Some demo covers come from [Open Library](docs/collection.md).

### Register your own library

1. On your local copy, choose **Demo mode → Confirm switch**.
2. Choose **Register your library**. Enter the library name, first Librarian's
   details, currency, loan period, borrowing limit and daily fine.
3. Choose **Create library**. You'll be signed in to an empty library.
4. Add a book and register a member. Open **Issue book** to lend a copy.

Use **Register a new library** for another collection. Share its ID with
readers so they can **Choose a library** before signing in. The first
library uses `default`. See [accounts and recovery](docs/accounts.md).

## Database and backups

Local installations use SQLite. LIBRA creates the files and applies
migrations automatically. [Hosted Production](docs/hosting.md) uses PostgreSQL.

| Location | Contents |
| --- | --- |
| `instance/demo.sqlite` | Local sample library |
| `instance/production.sqlite` | First registered library |
| `instance/libraries/library-<id>/production.sqlite` | One database per additional library |
| `instance/session.key` | Private key used to sign browser sessions |

Uploaded cover thumbnails are stored with the books. To back up your data,
stop the server and copy the **whole private folder** to secure storage.
See [how storage and backups work](docs/architecture.md).

## Explore CGC Library

The [public demo](https://libra-2-demo.onrender.com/) opens as **Prachi**,
the Librarian. Open the initials menu and choose **Member** to see what
**Lavish** can borrow. Both are fictional profiles. Try searching for a book,
then check **My profile** for past loans.

Use fictional details and sample covers only. **Reset demo data** restores
the sample collection. It does not affect registered libraries.

## Deployment

On a full installation, choose **Switch environment → Confirm switch**.
Register a new library with an operator-issued code or enter a library ID
to sign in. Readers need a [Librarian invitation](docs/accounts.md) to
activate a new account. The hosted demo
keeps edits in a temporary workspace for your browser. Production stores
accounts, book covers and borrowing records in PostgreSQL.

[Host LIBRA on Render](docs/hosting.md) · [Share a library over HTTPS](docs/accounts.md#one-service-for-several-devices)

## Security

Production uses password hashes, role checks, expiring sessions and
protection against forged form submissions. Email addresses are not verified.
Check a member's identity before lending or giving out a recovery code.
LIBRA does not encrypt SQLite files. Keep databases, keys, backups and
reports private.

## Development

Run `python -m unittest discover -v` in the activated environment.
For browser tests, install Chrome and run `python -m pip install playwright`
then `python -m tests.mobile`. The default tests use temporary databases.
See [PostgreSQL tests](docs/hosting.md#postgresql-tests) for the optional integration suite.
To contribute, branch from `main`, add regression coverage for changed
behaviour and open a pull request with test results. Use fictional records
in examples and screenshots. See [security guidance](SECURITY.md).

[Architecture](docs/architecture.md) · [Troubleshooting](docs/troubleshooting.md)

## License

The application code uses the [MIT License](LICENSE). See the
[third-party notices](third_party/) and [book cover credits](docs/collection.md)
for the separate terms that apply to fonts, icons, charts and images.

## Author

[lavish306](https://github.com/lavish306)
