# LIBRA 2.0 — accounts, recovery and shared access

Enter your own library name during registration. The name shown in the
workspace and at sign-in belongs to the selected library. Its ID is the
stable identifier used to select it, even if the name changes in Settings.

Use **Register a new library** to create another independent library at
the same URL. Choose a unique library ID and share it with readers and staff.
At **Choose a library**, enter that ID before signing in. The original
library uses `default`; existing accounts keep their credentials. Each
library has its own accounts, catalogue, loans and recovery codes.

The first Librarian in each library has staff-management permission.
Use **Settings → Add librarian** for more staff. These Librarians
can manage members but cannot add or reset staff. Use **Members → Register
member** for readers. New readers can also choose **Create account** from
the welcome or sign-in screen. Self-registration creates only a Member and
signs them in immediately. It cannot claim an existing email or grant staff
permissions. Email ownership is not verified; verify identity before lending.

## Assisted recovery

1. Verify the person in person against a trusted library record. Do not rely on
   knowing a name or email. For a member open **Members → Edit**. For staff,
   a staff manager opens **Settings → Librarians → Manage**.
2. Expand **Set up or recover sign-in**. Enter your own current password.
   Give the code directly to the verified recipient, then select **Done**.
   Do not record it in a ticket, URL, log or screenshot.
3. On their device the recipient selects **Sign in → Forgot password?**,
   enters the code, sets a personal password and signs in. A code works once
   within 15 minutes. A replacement invalidates the old code. Successful
   recovery signs out all sessions of the recipient.

No mail provider is configured. A sole staff manager cannot issue their own
code; keep those credentials in a secure password manager. There is no default
password or unauthenticated owner recovery. To add email delivery later,
configure authenticated TLS delivery and a verified sender via a secret store,
verify recipient addresses, and use a fixed HTTPS origin. Queue requests with
uniform responses, throttle them, keep tokens out of logs, and consume a
short-lived digest only on successful password submission, not on link preview.

## One service for several devices

Accounts belong to a particular library database, not a computer. Every browser must
reach the **same service**. `127.0.0.1` is local to each device. Do not copy
databases between laptops or put SQLite on a network share.

The normal launcher stays local. For a separately managed internal HTTPS
service, first initialize the library locally, back it up, stop the local
launcher and use the same private `LIBRA_DATA` directory. Select
`LIBRA_DEPLOYMENT=shared-production` and set `LIBRA_HOST` to the exact
internal hostname without scheme or port. This mode requires an initialized
original library at startup, opens only Production, and rejects HTTP and
Demo switches. Additional libraries are stored under `LIBRA_DATA/libraries/`.
Back up this directory as well as the original database. For any public
service, enforce storage quotas and registration limits at the proxy.

Use a trusted same-host HTTPS reverse proxy with a valid certificate. Keep
Waitress bound to loopback, preserve Host, strip incoming forwarding headers
and set `X-Forwarded-Proto: https` and `X-Forwarded-For` to the actual client
address. Example backend invocation in the activated environment:

```sh
waitress-serve --listen=127.0.0.1:5050 --trusted-proxy=127.0.0.1 --trusted-proxy-headers="x-forwarded-proto x-forwarded-for" --call libra.app:create_app
```

Restrict backend access to the proxy. Enforce HTTPS, request and upload
limits, avoid request-body and cookie logging, and test the trusted client
address, cookie and sign-in flow in staging before admitting users.
Run a single instance; SQLite serializes writes. The session list shows UTC
start times, not device fingerprints. Each login expires after eight hours.
