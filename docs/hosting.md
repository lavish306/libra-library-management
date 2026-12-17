# Host LIBRA on Render

One web service can serve both environments. Open the site to explore CGC
Library. Choose **Switch environment → Confirm switch** to register a library
or sign in. Each hosted library has a unique ID. Give that ID to staff and
members. A library ID identifies the catalogue; it is not a password.

## Production storage

Use a dedicated, durable PostgreSQL database with backups. The web service
needs a direct connection and a dedicated non-superuser role that can create
schemas in that database. Restrict database access to trusted networks.
Require verified TLS and channel binding for remote connections.
See the [Neon Free pilot guide](neon.md) for region selection, role setup,
connection checks, Render settings and a separate backup and restore drill.

Render's [Free web service](https://render.com/docs/free) sleeps after 15 idle
minutes and loses local files on restart. Free Render Postgres expires after
30 days. Neither is suitable for storing real records. A web service can
connect to a separately managed database without a persistent disk.

## Set up a new database

1. Use Python 3.14 and `python -m pip install -r requirements-hosted.txt`
   in an isolated environment. Set `DATABASE_URL` privately to the **empty**
   database's PostgreSQL connection URL. For remote hosts set `sslmode` to
   `verify-full` with a trusted CA and set `channel_binding=require`.
2. Run `python -m libra.postgres --init-empty` once from a trusted machine.
   This creates `libra_registry.libraries`. Do not put this command in the
   build or start command. It refuses databases with existing user tables.
3. A new library's registration creates its schema, tables, policy, owner
   and login in one transaction. Schema version 1 is in
   [`libra/postgres/001.sql`](../libra/postgres/001.sql). Startup checks
   versions without upgrading existing libraries. Never run SQLite migrations
   against PostgreSQL or reuse a local library's files.

## Approve a hosted library

On a private operator machine run `python -m libra.admission` in the
installed environment. Enter the approved ID and verified contact email.
Use the site's `LIBRA_SECRET_KEY` from a secret manager. Share **only**
the resulting 24-hour code privately with the approved owner. They enter
it on **Register a new library** with the same ID and email. An ID can be
registered only once. Local first-library setup needs no code.

The hosted service caps creation at 25 libraries. At 24 MiB of table storage
per library it stops book, account and checkout writes. This is a guardrail,
not a disk quota: track total space including history, indexes and other writes.

## Configure the web service

Open the existing service in the [Render Dashboard](https://dashboard.render.com/).
Use Python 3, branch `main`, manual deploys, one instance and no root directory.

| Setting | Value |
| --- | --- |
| Build command | `python -m pip install -r requirements-hosted.txt` |
| Start command | `python -m libra.render_hosted` |
| Health check | `/healthz` |
| `PYTHON_VERSION` | `3.14.10` |
| `DATABASE_URL` | Private connection URL for the initialized database |
| `LIBRA_SECRET_KEY` | A stable random signing key, generated privately with `secrets.token_urlsafe(48)` |

Keep both secrets out of Git, logs, screenshots and build output. Render
supplies `PORT` and `RENDER_EXTERNAL_HOSTNAME`. The entry point assumes
Render terminates HTTPS and only accepts the assigned hostname. Never expose
the Waitress port directly. Cookies require HTTPS. Proxy addresses can share
rate limits. Monitor database usage, response times and failed registrations.

Deploy the reviewed revision. Check `/healthz`, both roles, registration,
sign-in, [recovery](accounts.md), circulation and CSV exports. Test with
fictional records first. Restart, then redeploy and confirm that a new
browser can sign in and see the same books, covers and loan history.

## Demo storage

Each browser's edits are temporary. Tabs in the same browser profile share
a workspace. Use fictional names, `.example` email addresses and sample
images only. Reset, switching to Production, 30 minutes of inactivity or a
service restart ends the workspace. See [cover privacy](collection.md).

The [Blueprint](../render.yaml) configures both environments. For a separate
**demo only** installation use `requirements.txt` and `python -m libra.render_demo`.
It needs no database URL or signing secret.
Registration, sign-in and environment switching are disabled in that mode.

## Backups and recovery

- Enable provider backups and check the [recovery window](https://render.com/docs/postgresql-backups).
  Keep encrypted off-site exports on a schedule and before every upgrade.
  Use `pg_dump --format=custom --file=libra.dump` with private `PG*` settings
  for the entire database. Include the registry and all library schemas.
  Uploaded JPEG thumbnails are part of the database. CSV is not a backup.
- Verify a restore into a **different, empty database** using
  `pg_restore --exit-on-error --single-transaction --no-owner --no-acl --dbname=libra_restore libra.dump`.
  Use a compatible client version and the intended owner role. Check library
  counts, sign-in, inventory, covers, loans and receipts on the restored copy.
- Before a recovery cutover stop writes, preserve the current database and
  compare records since the restore point. Rotate the signing key and revoke
  restored logins and recovery codes. Switch the connection only after
  review. Test again before reopening. Keep the old database for rollback.
- Test future schema changes on a restored copy. Back up first, stop writes,
  use versioned transactions and verify every library before deployment.
  This installation does not import existing SQLite data.

## PostgreSQL tests

Use a disposable PostgreSQL server on `127.0.0.1` with a new database named
`libra_sandbox`. Initialize it as above. Set `LIBRA_TEST_POSTGRES` to its
local URL and run `python -m unittest discover -v`. The integration test
creates synthetic libraries with unique IDs. Discard the sandbox afterwards.
