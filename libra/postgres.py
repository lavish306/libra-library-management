"""Production libraries share a connection pool, never a search path."""

import os
import re
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from .services import ValidationError, require


class UnknownLibrary(ValidationError):
    pass


def connect_postgres():
    url = make_url(os.environ["DATABASE_URL"])
    if (
        url.drivername not in {"postgres", "postgresql", "postgresql+psycopg"}
        or not url.database
    ):
        raise ValueError("Use a dedicated PostgreSQL database.")
    if url.host not in {"localhost", "127.0.0.1", "::1"} and url.query.get(
        "sslmode"
    ) != "verify-full":
        raise ValueError("Require verified TLS for remote PostgreSQL.")
    if url.host not in {"localhost", "127.0.0.1", "::1"} and url.query.get("channel_binding") != "require":
        raise ValueError("Require channel binding for remote PostgreSQL.")
    # Binary libpq may not find the host's distribution-specific CA directory.
    if (url.host or "").endswith(".neon.tech") and url.query.get("sslrootcert") == "system":
        import certifi

        url = url.update_query_dict({"sslrootcert": certifi.where()})
    return create_engine(
        url.set(drivername="postgresql+psycopg"),
        pool_size=4,
        max_overflow=0,
        pool_pre_ping=True,
        pool_timeout=10,
        connect_args={"connect_timeout": 8, "prepare_threshold": None},
        hide_parameters=True,
    )


def bootstrap(engine):
    """One-time, explicit setup. Refuse to adopt an existing installation."""
    with engine.begin() as conn:
        if conn.exec_driver_sql(
            "SELECT 1 FROM pg_catalog.pg_tables WHERE schemaname NOT IN "
            "('pg_catalog', 'information_schema') LIMIT 1"
        ).first():
            raise RuntimeError("Initialize a new empty database, not an existing database.")
        conn.exec_driver_sql("CREATE SCHEMA libra_registry")
        conn.exec_driver_sql(
            "CREATE TABLE libra_registry.libraries "
            "(slug text PRIMARY KEY, version integer NOT NULL)"
        )


def check_registry(engine):
    with engine.connect() as conn:
        if conn.exec_driver_sql(
            "SELECT 1 FROM libra_registry.libraries WHERE version <> 1 LIMIT 1"
        ).first():
            raise RuntimeError("Unsupported LIBRA database version.")


@contextmanager
def library(engine, slug, *, create=False, write=False):
    if (
        not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug)
        or len(slug) > 40
        or slug == "default"
    ):
        raise ValueError("Invalid library ID.")
    schema = "libra_site_" + slug.replace("-", "_")
    with Session(engine) as db, db.begin():
        db.execute(text("SET LOCAL lock_timeout = '10s'"))
        db.execute(text("SET LOCAL statement_timeout = '20s'"))
        if create:
            db.execute(text("SELECT pg_advisory_xact_lock(12002, 0)"))
        # Lock before reading stock, limits, balances or login state.
        lock = (
            "pg_advisory_xact_lock"
            if create or write
            else "pg_advisory_xact_lock_shared"
        )
        db.execute(text(f"SELECT {lock}(12002, hashtext(:slug))"), {"slug": slug})
        version = db.scalar(
            text("SELECT version FROM libra_registry.libraries WHERE slug=:slug"),
            {"slug": slug},
        )
        if create:
            require(
                version is None, "That library ID is already in use. Choose another."
            )
            require(
                db.scalar(text("SELECT count(*) FROM libra_registry.libraries")) < 25,
                "This site has reached its library limit. Contact the site operator.",
            )
            db.execute(text(f'CREATE SCHEMA "{schema}"'))
        else:
            if version != 1:
                raise UnknownLibrary("Check your library ID and sign-in details.")
        db.execute(text(f'SET LOCAL search_path TO "{schema}"'))
        if create:
            sql = (
                Path(__file__)
                .with_name("postgres")
                .joinpath("001.sql")
                .read_text("utf8")
            )
            for statement in sql.split(";"):
                if statement.strip():
                    db.execute(text(statement))
            db.execute(
                text("INSERT INTO libra_registry.libraries VALUES (:slug, 1)"),
                {"slug": slug},
            )
        yield db


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--init-empty", required=True, action="store_true")
    parser.parse_args()
    bootstrap(connect_postgres())
