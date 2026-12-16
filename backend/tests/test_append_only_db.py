"""The append-only tables refuse UPDATE and DELETE even from raw SQL."""
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DatabaseError

from app.db.database import install_append_only_guards


def insert_event(connection):
    connection.execute(text(
        "INSERT INTO audit_events (event_type, actor, created_at) VALUES ('test', 'someone', CURRENT_TIMESTAMP)"
    ))


@pytest.mark.parametrize("statement", [
    "UPDATE audit_events SET actor = 'somebody else'",
    "DELETE FROM audit_events",
])
def test_raw_sql_cannot_change_the_audit_trail(db_engine, statement):
    with db_engine.begin() as connection:
        insert_event(connection)
    with pytest.raises(DatabaseError, match="append-only"):
        with db_engine.begin() as connection:
            connection.execute(text(statement))


def test_guards_can_be_installed_twice(db_engine):
    install_append_only_guards(db_engine)
    with pytest.raises(DatabaseError):
        with db_engine.begin() as connection:
            insert_event(connection)
            connection.execute(text("DELETE FROM audit_events"))
