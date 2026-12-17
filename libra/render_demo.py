"""Render Free entry point. Only serve disposable, synthetic Demo data."""

import os
from tempfile import TemporaryDirectory

from waitress import serve

from .app import create_app
from .db import transaction
from .models import Policy


def demo_app(folder):
    os.environ["LIBRA_HOST"] = os.environ["RENDER_EXTERNAL_HOSTNAME"]
    app = create_app(folder, "hosted-demo")

    @app.get("/healthz")
    def health():
        with transaction(app.extensions["engines"]["demo"]) as db:
            return ("ok", 200) if db.get(Policy, 1) else ("unavailable", 503)

    return app


if __name__ == "__main__":
    with TemporaryDirectory(prefix="libra-demo-") as folder:
        app = demo_app(folder)
        try:
            serve(
                app,
                host="0.0.0.0",
                port=int(os.environ["PORT"]),
                max_request_body_size=700001,
            )
        finally:
            app.extensions["workspaces"].close()
            app.extensions["engines"]["demo"].dispose()
