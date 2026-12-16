# LIBRA 2.0 on Render Free

The [live demo](https://libra-2-demo.onrender.com/) lets visitors explore
CGC Library without a password. Everyone shares the same sample records.
Anyone can change or reset them. Keep personal information out of the demo.

## Set up the web service

1. Sign in to the [Render Dashboard](https://dashboard.render.com/).
2. Choose **New → Web Service → Public Git Repository**. Paste
   `https://github.com/lavish306/libra-library-management` and click **Connect**.
3. Choose a unique service name. Select **Python 3**, a nearby region and **main**.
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

You can also use the [Render Blueprint](../render.yaml) instead of manual setup.
For an existing service, choose **Manual Deploy → Deploy latest commit**.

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

- Open the dashboard as Prachi. Choose **Member** from the initials menu
  to see Lavish's profile. Both accounts are fictional.
- `/environment`, `/libraries` and `/register-library` return 403.
  Sign-in and registration are only available in Production.
- The sample library starts fresh after a restart or redeploy.
  Reload any forms you had open.
- [Render Free](https://render.com/docs/free) sleeps after 15 idle minutes.
  The first visit can take around a minute. Free disks are temporary and
  free Render Postgres expires after 30 days. For persistent library records
  use a separate [private installation](accounts.md).

References: [Flask on Render](https://render.com/docs/deploy-flask),
[Python versions](https://render.com/docs/python-version),
[health checks](https://render.com/docs/health-checks).
