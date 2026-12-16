import json
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.tables import AuditEventRow, DocumentRow, EvaluationRow, ExtractionRunRow, InvoiceRow
from app.domain.models import (
    EvaluationResult,
    ExtractedInvoice,
    ProcessedInvoice,
    RuleParameters,
)

# These functions flush (so ids are available) but never commit: the caller decides
# when the whole unit of work is saved.


def create_invoice(
    session: Session,
    file_name: str,
    document_type: str | None,
    invoice: ExtractedInvoice | None,
    status: str,
) -> InvoiceRow:
    row = InvoiceRow(
        file_name=file_name,
        document_type=document_type,
        status=status,
        invoice_number=invoice.invoice_number if invoice else None,
        supplier_tax_id=invoice.supplier_tax_id if invoice else None,
        extracted_json=invoice.model_dump_json() if invoice else None,
    )
    session.add(row)
    session.flush()
    return row


def record_evaluation(
    session: Session,
    invoice_row: InvoiceRow,
    result: EvaluationResult,
    params: RuleParameters,
) -> EvaluationRow:
    """Store the verdict with the parameters used, and move the invoice to that status."""
    row = EvaluationRow(
        invoice_id=invoice_row.id,
        outcome=result.outcome.value,
        reasons_json=json.dumps([reason.model_dump() for reason in result.reasons]),
        parameters_json=params.model_dump_json(),
    )
    invoice_row.status = result.outcome.value
    session.add(row)
    session.flush()
    return row


def append_audit_event(
    session: Session,
    invoice_id: int | None,
    event_type: str,
    actor: str,
    details: dict | None = None,
) -> AuditEventRow:
    row = AuditEventRow(
        invoice_id=invoice_id,
        event_type=event_type,
        actor=actor,
        details_json=json.dumps(details, default=str) if details is not None else None,
    )
    session.add(row)
    session.flush()
    return row


def get_audit_trail(session: Session, invoice_id: int) -> list[AuditEventRow]:
    stmt = select(AuditEventRow).where(AuditEventRow.invoice_id == invoice_id).order_by(AuditEventRow.id)
    return list(session.scalars(stmt))


def load_previous_invoices(
    session: Session,
    exclude_invoice_id: int | None = None,
) -> list[ProcessedInvoice]:
    """The history the rule engine needs, rebuilt from the database.
    Documents that were not invoices have no extracted data, so they are not included.
    Pass exclude_invoice_id when re-checking an invoice that is already stored."""
    stmt = select(InvoiceRow).where(InvoiceRow.extracted_json.is_not(None)).order_by(InvoiceRow.id)
    if exclude_invoice_id is not None:
        stmt = stmt.where(InvoiceRow.id != exclude_invoice_id)
    return [
        ProcessedInvoice(
            invoice=ExtractedInvoice.model_validate_json(row.extracted_json),
            status=row.status,
        )
        for row in session.scalars(stmt)
    ]

def attach_extraction(
    session: Session,
    invoice_row: InvoiceRow,
    document_type: str | None,
    invoice: ExtractedInvoice | None,
) -> None:
    """Fill in what extraction found on an invoice that was registered earlier."""
    invoice_row.document_type = document_type
    if invoice is not None:
        invoice_row.invoice_number = invoice.invoice_number
        invoice_row.supplier_tax_id = invoice.supplier_tax_id
        invoice_row.extracted_json = invoice.model_dump_json()
    session.flush()


def set_status(session: Session, invoice_row: InvoiceRow, status: str) -> None:
    invoice_row.status = status
    session.flush()

def get_invoice(session: Session, invoice_id: int) -> InvoiceRow | None:
    return session.get(InvoiceRow, invoice_id)


def list_invoices(session: Session, status: str | None = None) -> list[InvoiceRow]:
    """Newest first, optionally only one status (the analyst's queue is 'held_for_review')."""
    stmt = select(InvoiceRow).order_by(InvoiceRow.id.desc())
    if status is not None:
        stmt = stmt.where(InvoiceRow.status == status)
    return list(session.scalars(stmt))


def get_latest_evaluation(session: Session, invoice_id: int) -> EvaluationRow | None:
    stmt = (
        select(EvaluationRow)
        .where(EvaluationRow.invoice_id == invoice_id)
        .order_by(EvaluationRow.id.desc())
    )
    return session.scalars(stmt).first()

CONTENT_TYPES = {".pdf": "application/pdf", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}


def save_document(session: Session, invoice_row: InvoiceRow, file_name: str, content: bytes) -> DocumentRow:
    """Keep the uploaded file in the database."""
    suffix = Path(file_name).suffix.lower()
    row = DocumentRow(
        invoice_id=invoice_row.id,
        file_name=file_name,
        content_type=CONTENT_TYPES.get(suffix, "application/octet-stream"),
        content=content,
    )
    session.add(row)
    session.flush()
    return row


def get_document(session: Session, invoice_id: int) -> DocumentRow | None:
    return session.get(DocumentRow, invoice_id)


def record_extraction_run(
    session: Session,
    invoice_row: InvoiceRow,
    raw_output: str | None,
    usage: dict | None,
    error: str | None,
) -> ExtractionRunRow:
    """What the model returned for this invoice, or why the call failed."""
    row = ExtractionRunRow(
        invoice_id=invoice_row.id,
        raw_output=raw_output,
        usage_json=json.dumps(usage) if usage is not None else None,
        error=error,
    )
    session.add(row)
    session.flush()
    return row


def get_extraction_runs(session: Session, invoice_id: int) -> list[ExtractionRunRow]:
    stmt = select(ExtractionRunRow).where(ExtractionRunRow.invoice_id == invoice_id).order_by(ExtractionRunRow.id)
    return list(session.scalars(stmt))
