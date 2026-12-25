"""The connection to the database."""

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker


class Base(DeclarativeBase):
    pass


def connect(url):
    """Return the engine, and a factory that opens sessions on it."""
    if url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+psycopg://", 1)

    is_sqlite = url.startswith("sqlite")
    # A call moves between threads while it runs, and SQLite refuses that by default.
    options = {"connect_args": {"check_same_thread": False}} if is_sqlite else {"pool_pre_ping": True}
    engine = create_engine(url, **options)

    if is_sqlite:

        @event.listens_for(engine, "connect")
        def check_foreign_keys(connection, _):
            # SQLite ignores foreign keys unless we ask. PostgreSQL always checks them.
            connection.execute("PRAGMA foreign_keys=ON")

    return engine, sessionmaker(engine, expire_on_commit=False)
