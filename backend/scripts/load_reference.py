"""Load the reference data (suppliers, purchase orders, goods received notes) into the database.

    python -m scripts.load_reference                       # the bundled data/ folder
    python -m scripts.load_reference path/to/folder        # a folder with the three JSON files
    python -m scripts.load_reference reference-data.zip    # a zip with the three files
    python -m scripts.load_reference --database-url "postgresql://..."   # e.g. Render's External URL
    python -m scripts.load_reference new.zip --replace --dry-run         # show what --replace would do
    python -m scripts.load_reference new.zip --replace                   # make the tables equal to new.zip

By default it is an upsert: records are inserted or updated by their key, so
it can be run any number of times, and records missing from the new files are kept.

With --replace, records missing from the new files are deleted, so the
reference tables end up exactly equal to the files. It is refused, and nothing changes, if an
existing invoice references a purchase order that would lose records. Invoices, evaluations
and the audit trail are never touched by either mode.

All three files are validated before anything is written, so a broken file changes nothing.
"""
import argparse
import os
import sys
import tempfile
import zipfile
from pathlib import Path

FILES = ("suppliers.json", "purchase_orders.json", "goods_received_notes.json")


def find_folder(root: Path) -> Path:
    """The folder that contains the three files: root itself or one level below (zips often
    wrap them in a folder)."""
    for candidate in [root, *sorted(p for p in root.iterdir() if p.is_dir())]:
        if all((candidate / name).is_file() for name in FILES):
            return candidate
    raise SystemExit(f"{root} does not contain {', '.join(FILES)}")


def print_plan(plan) -> None:
    if not plan.deletes_anything:
        print("Nothing to delete: every record in the database is also in the new files.")
        return
    print("Records not in the new files, to be deleted:")
    for label, items in [
        ("suppliers", plan.suppliers),
        ("purchase orders", plan.purchase_orders),
        ("PO lines", [f"{po} line {n}" for po, n in plan.po_lines]),
        ("goods received notes", plan.grns),
        ("GRN lines", [f"{grn} PO line {n}" for grn, n in plan.grn_lines]),
    ]:
        if items:
            print(f"  {label}: {', '.join(items)}")
    if plan.blocking_pos:
        print(f"  BLOCKED: invoices already reference {', '.join(plan.blocking_pos)}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Load reference data into the database.")
    parser.add_argument("source", nargs="?", type=Path, help="folder or .zip with the three JSON files")
    parser.add_argument("--database-url", help="database to load into (default: DATABASE_URL or local SQLite)")
    parser.add_argument("--replace", action="store_true", help="delete reference records that are not in the new files")
    parser.add_argument("--dry-run", action="store_true", help="with --replace: only show what would be deleted")
    args = parser.parse_args()

    if args.database_url:
        # Must be set before the app's database module is imported
        os.environ["DATABASE_URL"] = args.database_url

    from app.db.database import SessionLocal, engine, init_db
    from app.db.reference_repo import (
        ReferenceInUse,
        load_reference_from_db,
        plan_replacement,
        replace_reference_data,
        save_reference_data,
    )
    from app.domain.reference import DEFAULT_DIR, load_reference_data

    with tempfile.TemporaryDirectory() as unzip_dir:
        source = args.source or DEFAULT_DIR
        if source.suffix.lower() == ".zip":
            with zipfile.ZipFile(source) as archive:
                archive.extractall(unzip_dir)
            folder = find_folder(Path(unzip_dir))
        else:
            folder = find_folder(source)
        try:
            data = load_reference_data(folder)  # validates every record first
        except Exception as error:
            print(f"Reference data is not valid, nothing was written: {error}", file=sys.stderr)
            return 1

    from sqlalchemy.exc import OperationalError

    try:
        init_db()
        with SessionLocal() as session:
            if args.replace:
                plan = plan_replacement(session, data)
                print_plan(plan)
                if args.dry_run:
                    print("Dry run: nothing was written.")
                    return 0
                try:
                    replace_reference_data(session, data)
                except ReferenceInUse as error:
                    session.rollback()
                    print(f"Refused, nothing was changed: {error}", file=sys.stderr)
                    return 1
            else:
                save_reference_data(session, data)
            ref = load_reference_from_db(session)
    except OperationalError as error:
        print(f"Could not connect to the database: {error.orig}", file=sys.stderr)
        return 1
    print(f"Loaded from {source} into {engine.url.render_as_string(hide_password=True)}")
    print(
        f"Reference data now holds {len(ref.suppliers)} suppliers, "
        f"{len(ref.purchase_orders)} purchase orders, {len(ref.grns)} goods received notes."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
