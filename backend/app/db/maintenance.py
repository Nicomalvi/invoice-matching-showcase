"""Administrative operations on the database, used by scripts, never by the API."""
import json

from sqlalchemy import Engine, text

from app.db.database import install_guards_on, remove_guards_on

# Invoice data, children first because of the foreign keys
INVOICE_TABLES = ("documents", "extraction_runs", "evaluations", "audit_events", "invoices")


def _where(table: str) -> str:
    # Global audit events (parameter changes, earlier resets) have no invoice and are kept
    return " WHERE invoice_id IS NOT NULL" if table == "audit_events" else ""


def count_invoice_data(engine: Engine) -> dict[str, int]:
    with engine.connect() as connection:
        return {
            table: connection.execute(text(f"SELECT COUNT(*) FROM {table}{_where(table)}")).scalar()
            for table in INVOICE_TABLES
        }


def reset_invoice_data(engine: Engine, actor: str) -> dict[str, int]:
    """Delete every invoice and what belongs to it. Reference data, rule parameters and global
    audit events stay. The append-only triggers are removed and reinstalled inside the same
    transaction, and the reset itself is recorded as a global audit event."""
    counts = count_invoice_data(engine)
    with engine.begin() as connection:
        remove_guards_on(connection)
        for table in INVOICE_TABLES:
            connection.execute(text(f"DELETE FROM {table}{_where(table)}"))
        install_guards_on(connection)
        connection.execute(
            text(
                "INSERT INTO audit_events (invoice_id, event_type, actor, details_json, created_at) "
                "VALUES (NULL, 'invoices_reset', :actor, :details, CURRENT_TIMESTAMP)"
            ),
            {"actor": actor, "details": json.dumps({"deleted": counts})},
        )
    return counts
