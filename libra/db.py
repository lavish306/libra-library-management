from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import URL, create_engine, event
from sqlalchemy.orm import Session
from sqlalchemy.pool import NullPool

from . import PRODUCT_NAME


def connect(folder, mode, *, pooled=True):
    if mode not in ("demo", "production"):
        raise ValueError("Invalid database")
    path = Path(folder) / f"{mode}.sqlite"
    options = {} if pooled else {"poolclass": NullPool}
    engine = create_engine(
        URL.create("sqlite", database=str(path)), hide_parameters=True, **options
    )

    @event.listens_for(engine, "connect")
    def configure(conn, _):
        conn.isolation_level = None
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA busy_timeout=10000")
        if mode == "demo" and not pooled:
            conn.execute("PRAGMA max_page_count=2048")
        conn.create_function(
            "casefold", 1, lambda value: (value or "").casefold(), deterministic=True
        )

    @event.listens_for(engine, "begin")
    def begin(conn):
        conn.exec_driver_sql("BEGIN IMMEDIATE")

    with engine.begin() as conn:
        run = conn.exec_driver_sql
        identity = {"demo": 12001, "production": 12002}[mode]
        if run("PRAGMA application_id").scalar() not in (0, identity):
            raise RuntimeError("Database environment mismatch")
        run(f"PRAGMA application_id={identity}")
        version = run("PRAGMA user_version").scalar()
        files = sorted(Path(__file__).with_name("migrations").glob("*.sql"))
        if version > len(files):
            raise RuntimeError(f"Newer database: update {PRODUCT_NAME}")
        for i, file in enumerate(files[version:], version + 1):
            assert int(file.stem) == i
            for statement in file.read_text().split(";"):
                if statement.strip():
                    run(statement)
            run(f"PRAGMA user_version={i}")
    return engine


@contextmanager
def transaction(engine):
    with Session(engine) as db, db.begin():
        yield db
