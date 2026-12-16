import argparse
import json
import time
from pathlib import Path

from sqlalchemy import select

from app.db import tables
from app.db.database import Base, SessionLocal, engine, init_db
from app.db.invoice_repo import get_audit_trail
from app.db.reference_repo import save_reference_data
from app.domain.reference import load_reference_data
from app.services.intake import process_document
from scripts.process import EXPECTED, REPO_ROOT, extract_cached


def reset_invoices() -> None:
    """Drop only the invoice tables; the reference tables stay."""
    Base.metadata.drop_all(
        engine,
        tables=[
            tables.DocumentRow.__table__,
            tables.ExtractionRunRow.__table__,
            tables.AuditEventRow.__table__,
            tables.EvaluationRow.__table__,
            tables.InvoiceRow.__table__,
        ],
    )


def reasons_of(session, row) -> list[str]:
    """Reasons of the last evaluation, or the last audit detail if there was none."""
    stmt = (
        select(tables.EvaluationRow)
        .where(tables.EvaluationRow.invoice_id == row.id)
        .order_by(tables.EvaluationRow.id.desc())
    )
    evaluation = session.scalars(stmt).first()
    if evaluation is not None:
        return [f"{r['code']}: {r['message']}" for r in json.loads(evaluation.reasons_json)]
    last = get_audit_trail(session, row.id)[-1]
    return [last.details_json] if last.details_json else []


def main() -> int:
    parser = argparse.ArgumentParser(description="Run documents through the full pipeline and the database.")
    parser.add_argument("directory", nargs="?", type=Path, default=REPO_ROOT / "data" / "invoices")
    parser.add_argument("--reset", action="store_true", help="recreate the invoice tables first")
    parser.add_argument("--no-cache", action="store_true", help="call the model again for every file")
    parser.add_argument("--pause", type=float, default=12.0, help="seconds to wait between model calls")
    args = parser.parse_args()

    files = sorted(
        p for p in args.directory.iterdir() if p.suffix.lower() in {".pdf", ".png", ".jpg", ".jpeg"}
    )

    if args.reset:
        reset_invoices()
    init_db()

    matches = 0
    with SessionLocal() as session:
        save_reference_data(session, load_reference_data())  # idempotent

        for index, path in enumerate(files):
            was_cached = [False]  # stays False if extraction raises, so we still pause

            def extract(p: Path, was_cached=was_cached):
                result, cached = extract_cached(p, not args.no_cache)
                was_cached[0] = cached
                return result

            row = process_document(session, path, "cli@local", extract=extract)

            expected = EXPECTED.get(path.name)
            check = "" if expected is None else ("OK" if row.status == expected else f"MISMATCH (expected {expected})")
            matches += check == "OK"
            print(f"{path.name:<12} {(row.invoice_number or '-'):<18} {row.status:<17} {check}")
            for reason in reasons_of(session, row):
                print(f"    - {reason}")

            if not was_cached[0] and index < len(files) - 1:
                time.sleep(args.pause)  # stay under the tokens-per-minute limit

    print(f"\n{matches} of {len(files)} match the expected verdict.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
