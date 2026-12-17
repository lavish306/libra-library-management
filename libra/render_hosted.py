"""Single-site entry point behind Render's HTTPS terminator."""

import os
from tempfile import TemporaryDirectory

from sqlalchemy.exc import SQLAlchemyError
from waitress import serve

from .app import create_app
from .db import transaction
from .models import Policy


def hosted_app(folder):
    os.environ["LIBRA_HOST"] = os.environ["RENDER_EXTERNAL_HOSTNAME"]
    app = create_app(folder, "hosted")
    engines = app.extensions["engines"]

    @app.get("/healthz")
    def health():
        try:
            # Startup checks the registry. Routine probes must let Neon sleep.
            with transaction(engines["demo"]) as db:
                if db.get(Policy, 1):
                    return "ok", 200
        except SQLAlchemyError:
            pass
        return "unavailable", 503

    return app


if __name__ == "__main__":
    with TemporaryDirectory(prefix="libra-demo-") as folder:
        app = hosted_app(folder)
        try:
            serve(
                app,
                host="0.0.0.0",
                port=int(os.environ["PORT"]),
                url_scheme="https",
                max_request_body_size=700001,
            )
        finally:
            app.extensions["workspaces"].close()
            for engine in app.extensions["engines"].values():
                engine.dispose()
