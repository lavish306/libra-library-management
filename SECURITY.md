# Security and access

Report suspected vulnerabilities privately through the repository's Security
tab if available, or contact the maintainer privately. Never attach real
records, session cookies, credentials or dumps to an issue.

Use fictional records on the public demonstration site. Host private
libraries on a managed installation with access controls, encrypted
off-site backups, key escrow and tested recovery. Hosted tenants share
one database role: compromise of the service or its credentials can expose
every tenant. Use independent deployments for separate trust boundaries.

Verify identity before issuing [invitations or recovery codes](docs/accounts.md).
No mail service is built in. Production logins last eight hours; the database
stores token digests. Upgrading from raw session tokens requires signing in
again. Rotate the site key after suspected compromise, invalidate existing
sessions and recovery codes, and rotate database credentials separately.

Keep the launcher on loopback. Follow the [hosting guide](docs/hosting.md)
for TLS and proxy settings. Apply upstream traffic controls for public
installations: in-process limits reset at restart and proxies may share them.
