# LIBRA 2.0 on Render Free

This is a **disposable public demo** of CGC Library. Visitors can choose the
Librarian or Member role without a password. They share the same records and
can reset the sample library. Use fictional names and data only.

## Set up the web service

1. Sign in to the [Render Dashboard](https://dashboard.render.com/).
2. Choose **New → Web Service → Public Git Repository**. Paste
   `https://github.com/lavish306/library-management` and click **Connect**.
3. Set **Name** to `libra-2-demo` (choose a unique suffix if taken). Select
   **Python 3**, a nearby region, and **main** after the LIBRA pull request
   has been merged. To preview the PR first, select `feature/libra-2` instead.
   Leave **Root Directory** blank.
4. Choose **Free**. Set **Build Command** to `python -m pip install -r requirements.txt`
   and **Start Command** to `python -m libra.render_demo`.
5. Add one environment variable: `PYTHON_VERSION` = `3.14.10`. Render supplies
   `PORT` and `RENDER_EXTERNAL_HOSTNAME`. Do not add a database, disk,
   `DATABASE_URL`, `SECRET_KEY`, credentials or private files.
6. Under **Advanced**, set **Health Check Path** to `/healthz` and
   **Auto-Deploy** to **Off**. These settings can also be edited under
   **Settings** after creation. Click **Deploy Web Service**.
7. Open **Deploys** and click the deploy to see its build log. Check **Events**
   for service changes and **Logs** for start errors.
   Check the deployed commit. Once **Live**, open the HTTPS URL Render gives
   you. `/healthz` should return `ok`. Do not share log lines containing
   private values.

The same settings are provided in [render.yaml](../render.yaml) for a
Blueprint deployment from the merged repository. Use **one** setup method.

## How it works

`libra/render_demo.py` uses Waitress on `0.0.0.0:$PORT` and restricts Flask
to the Render hostname. It explicitly selects `hosted-demo` and creates a
new temporary folder on each launch. `create_app` generates a random signing
key, migrates a blank SQLite database and loads the synthetic catalogue.
No local Production file or original account is needed. The health check
reads the demo policy. Use the assigned `onrender.com` hostname; custom
domains require a trusted-host configuration change.

Render terminates HTTPS. Flask uses Secure, HttpOnly, SameSite Strict cookies
and validates CSRF tokens. The app does not trust client-supplied forwarding
headers. Visitors behind the same proxy can share request limits.

## Verify the deployment

- Check **LIBRA 2.0** and **CGC Library**, both role views, mobile layout,
  sample loans, returns, renewals, overdue charges, receipts and CSV downloads.
- `/environment`, `/libraries` and `/register-library` must return 403.
  Real login, signup and new libraries are tested locally in Production.
- Add a fictional title, choose **Manual Deploy → Restart service**, and
  check it disappears once the new process is serving traffic.
  Repeat with **Manual Deploy → Deploy latest commit**. A reset on restart
  or redeploy is expected. Refresh stale forms after a restart.
- [Render Free](https://render.com/docs/free) sleeps after 15 idle minutes.
  The first visit can take around a minute. Free disks are temporary and
  free Render Postgres expires after 30 days. For persistent library records
  use a separate [private installation](accounts.md).

References: [Flask on Render](https://render.com/docs/deploy-flask),
[Python versions](https://render.com/docs/python-version),
[health checks](https://render.com/docs/health-checks).
