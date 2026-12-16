import os
from decimal import Decimal

from dotenv import load_dotenv
from sqlalchemy import Engine, String, create_engine, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from sqlalchemy.types import TypeDecorator

load_dotenv()


def normalize_database_url(url: str) -> str:
    """Render (and most hosts) hand out postgres:// or postgresql:// URLs. SQLAlchemy needs to be
    told to use the psycopg 3 driver, which is the one in requirements.txt."""
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


def make_engine(url: str) -> Engine:
    url = normalize_database_url(url)
    if url.startswith("sqlite"):
        return create_engine(url, connect_args={"check_same_thread": False})
    # pre_ping: a free Postgres closes idle connections; test each one before using it
    return create_engine(url, pool_pre_ping=True)


DATABASE_URL = normalize_database_url(os.getenv("DATABASE_URL", "sqlite:///./invoices.db"))

engine = make_engine(DATABASE_URL)
SessionLocal = sessionmaker(bind=engine)


class Base(DeclarativeBase):
    pass


class DecimalString(TypeDecorator):
    """Store a Decimal as text so it never goes through a float."""

    impl = String
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return None if value is None else str(value)

    def process_result_value(self, value, dialect):
        return None if value is None else Decimal(value)


# Tables whose rows can never change once written
APPEND_ONLY_TABLES = ("audit_events", "evaluations", "rule_parameters", "extraction_runs")


def install_append_only_guards(target: Engine) -> None:
    """Database triggers that refuse UPDATE and DELETE on the append-only tables, so the audit
    trail is protected even from SQL that bypasses the application.
    Safe to run many times. DROP TABLE is still possible (it is how tests and --reset work)."""
    with target.begin() as connection:
        install_guards_on(connection)


def remove_guards_on(connection) -> None:
    """Drop the append-only triggers. Only scripts/reset_invoices.py does this, inside the same
    transaction that reinstalls them, so they are never missing for other sessions."""
    for table in APPEND_ONLY_TABLES:
        if connection.dialect.name == "sqlite":
            for operation in ("update", "delete"):
                connection.execute(text(f"DROP TRIGGER IF EXISTS {table}_no_{operation}"))
        elif connection.dialect.name == "postgresql":
            connection.execute(text(f"DROP TRIGGER IF EXISTS {table}_append_only ON {table}"))


def install_guards_on(connection) -> None:
    """Create the append-only triggers on an open connection (see install_append_only_guards)."""
    if connection.dialect.name == "sqlite":
        for table in APPEND_ONLY_TABLES:
            for operation in ("UPDATE", "DELETE"):
                connection.execute(text(
                    f"CREATE TRIGGER IF NOT EXISTS {table}_no_{operation.lower()} "
                    f"BEFORE {operation} ON {table} "
                    f"BEGIN SELECT RAISE(ABORT, '{table} is append-only'); END"
                ))
    elif connection.dialect.name == "postgresql":
        connection.execute(text(
            "CREATE OR REPLACE FUNCTION forbid_change() RETURNS trigger AS $$ "
            "BEGIN RAISE EXCEPTION '% is append-only', TG_TABLE_NAME; END; "
            "$$ LANGUAGE plpgsql"
        ))
        for table in APPEND_ONLY_TABLES:
            connection.execute(text(f"DROP TRIGGER IF EXISTS {table}_append_only ON {table}"))
            connection.execute(text(
                f"CREATE TRIGGER {table}_append_only BEFORE UPDATE OR DELETE ON {table} "
                f"FOR EACH ROW EXECUTE FUNCTION forbid_change()"
            ))


def create_schema(target: Engine) -> None:
    """Create the tables that do not exist yet and install the append-only triggers."""
    from app.db import tables  # noqa: F401  (importing registers the tables on Base)

    Base.metadata.create_all(target)
    install_append_only_guards(target)


def init_db() -> None:
    create_schema(engine)


def database_is_reachable() -> bool:
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except Exception:
        return False
