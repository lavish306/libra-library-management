# Neon Free setup for LIBRA on Render

Use this for a small pilot with fictional records. The existing Render site
can keep its URL. This guide assumes the full hosted code in
`libra/render_hosted.py`, not the demo-only v2.0.1 release.

## Compatibility and limits

The existing Render service is in **Oregon (US West)**. Choose Neon
**AWS US West (Oregon)**, `aws-us-west-2`. This is a public TLS connection
between providers, not a Render private network.

| Neon Free, checked 17 December 2026 | Implication |
| --- | --- |
| 1 GB PostgreSQL storage per project; 20 GB total per account | All libraries, indexes and inline JPEG cover data share the allowance. |
| 100 CU-hours per project per month, up to 2 CU | At 0.25 CU this is 400 active hours, not continuous service. |
| Scale to zero after 5 idle minutes | The next query can be slower. Render Free can also sleep after 15 minutes. |
| 5 GB public transfer per project per month | Include queries, covers and off-site dumps. Exceeding this quota can suspend compute. |
| Up to 6 hours of restore history or 1 GB of changes, whichever is reached first | Check the configured history window. Keep independent backups. |
| 10 branches per project | A recovery branch shares the project's quotas. |
| 112 connections at 0.25 CU, about 105 usable by applications | LIBRA uses at most four direct connections per process. |

PostgreSQL 17 supports LIBRA's transactions, schemas, advisory locks, partial
indexes and upserts. The hosted requirements install SQLAlchemy and Psycopg 3.
`pool_pre_ping` checks a connection when borrowed. Startup checks the registry.
`/healthz` checks the local demo without waking PostgreSQL; a 200 response
alone does not establish Production availability. Test Production separately.
Neon Free does not include IP Allow. Do not rely on source IP restrictions.

## 1. Create a new project

1. Go to [Neon](https://console.neon.tech/), sign in or create an account.
   Secure the login with MFA where available. Select **Free**. Stop if a
   checkout, upgrade or paid feature is required.
2. Create a project named `libra-pilot`, PostgreSQL **17**, AWS,
   **Oregon**. Leave Neon Auth and the Data API disabled. Keep scale to zero
   enabled and the minimum compute at 0.25 CU. Use the project's primary
   read/write branch. Check the plan and usage page before continuing.
3. In **Branches → primary branch → Roles & Databases** (or **Databases**),
   create a database named `libra` owned by the default administrator.
   Use an empty database exclusively for LIBRA, not an existing library.
4. Select **Connect**, choose `libra` and the administrator, and turn
   **Connection pooling** off in the connection dialog. Copy the **hostname**
   only. It must not include `-pooler`, `https://`, a path or a password.
   Use the direct read/write endpoint on port 5432. Store credentials only
   in a password manager. Do not put the administrator URL in Render.

## 2. Create a restricted application login

Install the PostgreSQL 17 client tools (`psql`, `pg_dump`, `pg_restore`)
and Python 3.14. In a private Windows PowerShell session, from the reviewed
repository root, run:

```powershell
python -m venv .venv-neon
.\.venv-neon\Scripts\python.exe -m pip install -r requirements-hosted.txt certifi
$env:PGHOST = Read-Host 'Direct Neon hostname'
$env:PGPORT = '5432'
$env:PGDATABASE = 'libra'
$env:PGUSER = Read-Host 'Neon administrator role'
$env:PGSSLMODE = 'verify-full'
$env:PGSSLROOTCERT = (.\.venv-neon\Scripts\python.exe -m certifi).Trim()
$env:PGCHANNELBINDING = 'require'
psql -X -W
```

Enter the admin password only at the hidden prompt. Check `\conninfo`
and `SELECT current_database(), current_user;` before running anything.
Use a **new** project. Stop on an unexpected target or existing objects.
Run the following in `psql`:

```sql
\set ON_ERROR_STOP on
CREATE ROLE libra_app LOGIN NOCREATEDB NOCREATEROLE;
GRANT CONNECT, CREATE ON DATABASE libra TO libra_app;
\q
```

Neon rejects `\password` because it sends a precomputed verifier.
Use [Neon's role guidance](https://neon.com/docs/manage/roles) to set the
password with `ALTER ROLE` over the same verified connection. Use a trusted
private client that quotes a password-manager value in memory without
recording the SQL. Never type credentials in query history. SQL-created roles
avoid the elevated privileges of Neon Console-created roles. Database-level
CREATE is needed for a new schema at library registration. The role does
not need to create roles or databases.

## 3. Verify and initialize once

Keep the same PowerShell window. Use the **application** password now.

```powershell
$env:PGUSER = 'libra_app'
psql -X -W -c '\conninfo' -c 'SHOW max_connections;' -c "SELECT current_database(), current_user, has_database_privilege(current_database(), 'CREATE') AS can_create, pg_has_role(current_user, 'neon_superuser', 'member') AS elevated;"
```

Confirm `libra`, `libra_app`, TLS, `can_create = t` and `elevated = f`.
The following runs the same initializer as `python -m libra.postgres
--init-empty` without placing a password in the command line, file or
PowerShell history. Use a normal interactive terminal; cancel if the
password prompt is not hidden.

```powershell
.\.venv-neon\Scripts\python.exe -c "import os,getpass; from libra.postgres import connect_postgres,bootstrap,check_registry; os.environ['DATABASE_URL']='postgresql://libra_app@'+os.environ['PGHOST']+':5432/libra?sslmode=verify-full&channel_binding=require'; os.environ['PGPASSWORD']=getpass.getpass('Application password: '); e=connect_postgres(); bootstrap(e); check_registry(e); e.dispose(); print('Registry ready')"
```

This creates `libra_registry.libraries` only. Registration later creates
the individual library schemas. Never add bootstrap to the Render build
or start command. On a repeat run or unexpected existing tables, stop and
inspect rather than dropping anything. Use the following read-only check:

```powershell
psql -X -W -c 'SELECT count(*) FROM libra_registry.libraries;'
```

A new registry returns zero. **Stop here before deployment approval.**
No existing SQLite users or records have been imported.

## 4. Configure Render only after release approval

1. Confirm the approved revision is on GitHub and includes
   `requirements-hosted.txt`, `libra/postgres/001.sql`, `libra/postgres.py`,
   `libra/demo.py` and `libra/render_hosted.py`. Do not apply these settings
   to the current demo-only revision.
2. Open the existing `libra-2-demo` service. Keep Oregon, one instance,
   Python `3.14.10`, `main`, manual deploys, and `/healthz`. Record the
   previous commands before making changes. Saving settings can restart
   the service. Use **Save only** if available and coordinate the cutover.
3. Under **Environment**, set `DATABASE_URL` privately using this format.
   Replace both placeholders. A hex password needs no URL escaping.
   Use the direct hostname. For Neon URLs with `sslrootcert=system`, LIBRA
   supplies the packaged Certifi CA bundle to libpq for consistent trust
   across hosts. Do not copy the local Windows certificate path.

   ```text
   postgresql+psycopg://libra_app:<APP_PASSWORD>@<DIRECT_HOST>:5432/libra?sslmode=verify-full&sslrootcert=system&channel_binding=require
   ```

4. Add `LIBRA_SECRET_KEY` with a separate random 64-character hexadecimal
   value. Save it securely and keep it stable across deployments. Do not
   set `PORT` or `RENDER_EXTERNAL_HOSTNAME` manually. Never print the URL,
   passwords, cookies or key in build logs or share them in chat.
5. Set **Build Command** to `python -m pip install -r requirements-hosted.txt`
   and **Start Command** to `python -m libra.render_hosted`. Use the existing
   service, not a new Blueprint. Do not weaken certificate verification if
   a connection fails; check hostname, CA roots and client versions.
6. Only after deployment approval, deploy the reviewed commit. Check the
   SHA, `/healthz`, both demo roles and separate browser sessions. Switch
   to Production, register two synthetic libraries and check sign-in,
   recovery, borrowing, reports, covers and separation. Repeat after a
   restart and redeploy. Check Neon usage after idle time. If necessary,
   suspend writes, preserve PostgreSQL and restore the prior demo-only
   revision and commands. This does not undo database changes.

## Security before real use

Each library has its own schema selected by a validated ID, a signed
session and a transaction-local search path. A shared database role owns
all library schemas. This is application-level separation, not a separate
database credential per tenant. Protect the role and do not share it.

Use an [operator registration code](hosting.md#approve-a-hosted-library)
for new libraries and [Librarian invitations](accounts.md) for readers.
Verify identities separately. Monitor storage and use synthetic records
until independent recovery and operational safeguards are in place.

## Independent backup and restore

Use the same direct connection settings and `PGUSER=libra_app` from step 3.
The role must own all LIBRA objects. Use a trusted machine, outside the
repository, and an encrypted destination. Archive files contain password
hashes, sessions and private records. `pg_dump` compression is not encryption.

```powershell
$dir = Read-Host 'Existing encrypted backup directory outside the repository'
$file = Join-Path $dir ("libra-" + (Get-Date -Format 'yyyyMMdd-HHmmss') + ".dump")
if (Test-Path $file) { throw 'Choose a new filename' }
pg_dump -W --format=custom --file=$file --dbname=libra
if ($LASTEXITCODE) { throw 'Backup failed' }
pg_restore --list $file | Out-Null
if ($LASTEXITCODE) { throw 'Archive check failed' }
(Get-FileHash $file -Algorithm SHA256).Hash | Set-Content "$file.sha256"
```

Keep a second encrypted copy and the checksum outside Neon, with separate
access control. Back up before changes and at least daily for a small pilot.
Budget for egress: `pg_dump` receives data before local compression. If
the schedule and app traffic approach 5 GB/month, Free is unsuitable.
Do not reduce the backup schedule below the required recovery objective.

For a drill, use a **different isolated PostgreSQL 17 server**. Create a
new empty database `libra_restore` owned by a dedicated restore role there.
Use a new PowerShell session with that server's `PGHOST`, `PGPORT`,
`PGUSER`, TLS settings and CA. Never use the live endpoint. Do not bootstrap
the restore target. Verify the backup from a trusted copy:

```powershell
$file = Read-Host 'Path to the verified archive'
if ((Get-FileHash $file -Algorithm SHA256).Hash -ne (Get-Content "$file.sha256" -Raw).Trim()) { throw 'Checksum mismatch' }
psql -X -W -d libra_restore -c '\conninfo' -c 'SELECT current_database(), current_user;'
```

Confirm the target independently before proceeding:

```powershell
pg_restore -W --exit-on-error --single-transaction --no-owner --no-acl --dbname=libra_restore $file
if ($LASTEXITCODE) { throw 'Restore failed' }
psql -X -W -d libra_restore -c 'SELECT version, count(*) FROM libra_registry.libraries GROUP BY version;'
```

Compare the registry, records in every schema, loan balances, cover contents
and a test login in an isolated copy of the app. Record restore time and
results. Repeat regularly. For an incident, preserve the source, stop writes,
review changes since the backup and obtain approval before any cutover.
Invalidate restored sessions and recovery codes and rotate signing secrets.
For a recent error, Neon can also create a recovery branch within its
available history window. Inspect the branch first; never rewind the live
branch as a test.

Sources: [plans](https://neon.com/docs/introduction/plans),
[regions](https://neon.com/docs/introduction/regions),
[connections](https://neon.com/docs/connect/connection-pooling),
[TLS](https://neon.com/docs/connect/connect-securely),
[roles](https://neon.com/docs/manage/roles),
[sleep](https://neon.com/docs/manage/computes),
[recovery](https://neon.com/docs/guides/branch-restore),
[PostgreSQL backup](https://www.postgresql.org/docs/17/app-pgdump.html).
