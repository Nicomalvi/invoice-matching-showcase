import logging
import threading
from pathlib import Path
from typing import Callable

from sqlalchemy.orm import Session

from app.db.invoice_repo import (
    append_audit_event,
    attach_extraction,
    create_invoice,
    load_previous_invoices,
    record_evaluation,
    record_extraction_run,
    save_document,
    set_status,
)
from app.db.reference_repo import load_reference_from_db
from app.db.tables import InvoiceRow
from app.domain.engine import evaluate
from app.domain.models import RuleParameters
from app.extraction.extractor import ExtractionError, ExtractionResult, extract_invoice

logger = logging.getLogger(__name__)

Extractor = Callable[[Path], ExtractionResult]

# Two uploads of the same invoice at the same moment must not both pass the duplicate check.
# The model call runs in parallel; only "read history, evaluate, store verdict" is serialised.
# A lock in memory is enough for the single instance this app runs on.
EVALUATION_LOCK = threading.Lock()


def fail_extraction(session: Session, row: InvoiceRow, message: str) -> InvoiceRow:
    set_status(session, row, "extraction_failed")
    record_extraction_run(session, row, None, None, message)
    append_audit_event(session, row.id, "extraction_failed", "system", {"error": message})
    session.commit()
    return row


def process_document(
    session: Session,
    path: Path,
    actor: str,
    params: RuleParameters | None = None,
    extract: Extractor = extract_invoice,
) -> InvoiceRow:
    """Run one uploaded document through the whole automatic pipeline and save every step.

    `extract` is a parameter so tests can pass a fake extractor and never call the model.
    Each stage commits, so a crash later never loses what already happened.
    """
    params = params or RuleParameters()

    # 1. Register the upload and keep the file: even if extraction fails, there is a record.
    row = create_invoice(session, path.name, None, None, "received")
    save_document(session, row, path.name, path.read_bytes())
    append_audit_event(session, row.id, "uploaded", actor, {"file_name": path.name})
    session.commit()

    # 2. Extraction (the only step that talks to the model). Any failure, expected or not,
    #    ends in extraction_failed: an invoice never stays in "received".
    try:
        extraction = extract(path)
    except ExtractionError as error:
        return fail_extraction(session, row, str(error))
    except Exception as error:
        logger.exception("Unexpected extraction error for invoice %s", row.id)
        session.rollback()
        return fail_extraction(session, row, f"Unexpected error while reading the document: {error.__class__.__name__}")

    record_extraction_run(session, row, extraction.raw_output, extraction.usage, None)
    attach_extraction(session, row, extraction.document_type, extraction.invoice)

    # 3. Not an invoice (a quotation, for example): stop at intake, no verdict
    if not extraction.is_invoice:
        set_status(session, row, "not_invoice")
        append_audit_event(
            session, row.id, "stopped_not_invoice", "system",
            {"document_type": extraction.document_type},
        )
        session.commit()
        return row

    append_audit_event(session, row.id, "extracted", "system")
    session.commit()

    with EVALUATION_LOCK:
        # 4. Reference data and history come from the database; this invoice is excluded
        #    from its own history, otherwise it would be a duplicate of itself.
        ref = load_reference_from_db(session)
        previous = load_previous_invoices(session, exclude_invoice_id=row.id)

        # 5. The rule engine decides (pure code, no network, no database)
        result = evaluate(extraction.invoice, ref, previous, params)

        # 6. Save the verdict with the parameters used, plus the audit event
        record_evaluation(session, row, result, params)
        append_audit_event(
            session, row.id, "evaluated", "system",
            {"outcome": result.outcome.value, "reason_codes": [r.code for r in result.reasons]},
        )
        session.commit()
    return row
