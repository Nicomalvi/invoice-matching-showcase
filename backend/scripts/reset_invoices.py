"""Delete every uploaded invoice and what belongs to it, keeping everything else.

    python -m scripts.reset_invoices                                   # shows the counts, asks to confirm
    python -m scripts.reset_invoices --yes                             # no question
    python -m scripts.reset_invoices --database-url "<External Database URL>"   # the Render database

Deleted: invoices, their stored documents, model outputs, evaluations and audit events.
Kept: reference data (suppliers, POs, GRNs), rule parameters and their change history, and
global audit events such as parameter changes.

The audit tables are append-only, protected by database triggers. The reset
removes the triggers, deletes, reinstalls them and records an "invoices_reset" audit event,
all in one transaction: either everything happens or nothing does.
"""
import argparse
import getpass
import os
import sys


def main() -> int:
    parser = argparse.ArgumentParser(description="Delete all uploaded invoices; keep reference data and parameters.")
    parser.add_argument("--database-url", help="database to clear (default: DATABASE_URL or local SQLite)")
    parser.add_argument("--yes", action="store_true", help="do not ask for confirmation")
    args = parser.parse_args()
    if args.database_url:
        os.environ["DATABASE_URL"] = args.database_url  # before the app's database module is imported

    from sqlalchemy.exc import OperationalError

    from app.db.database import engine, init_db
    from app.db.maintenance import INVOICE_TABLES, count_invoice_data, reset_invoice_data

    try:
        init_db()
        counts = count_invoice_data(engine)
    except OperationalError as error:
        print(f"Could not connect to the database: {error.orig}", file=sys.stderr)
        return 1

    print(f"Database: {engine.url.render_as_string(hide_password=True)}")
    print("To delete: " + ", ".join(f"{counts[t]} {t}" for t in INVOICE_TABLES))
    print("Kept: reference data, rule parameters and their history, global audit events.")
    if not any(counts.values()):
        print("There are no invoices: nothing to do.")
        return 0
    if not args.yes and input("Type 'delete' to confirm: ").strip().lower() != "delete":
        print("Cancelled, nothing was changed.")
        return 1

    actor = f"{getpass.getuser()}@reset-script"
    reset_invoice_data(engine, actor)
    print(f"Done: {counts['invoices']} invoices deleted. The reset is recorded in the audit trail as {actor}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
