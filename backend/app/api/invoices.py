import json
import shutil
import uuid
from datetime import datetime, timezone
from typing import Annotated
from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Response, UploadFile
from pydantic import AfterValidator, BaseModel
from sqlalchemy.orm import Session

from app.api.auth import User, get_current_user, require_roles
from app.db.database import SessionLocal
from app.db.invoice_repo import (
    get_audit_trail,
    get_document,
    get_extraction_runs,
    get_invoice,
    get_latest_evaluation,
    list_invoices,
)
from app.db.rule_parameter_repo import get_current_parameters
from app.db.tables import InvoiceRow
from app.domain.explanations import explain, status_text
from app.domain.models import ExtractedInvoice, Reason
from app.extraction.choose import current_extractor
from app.services.intake import Extractor, process_document

router = APIRouter(prefix="/invoices", tags=["invoices"])

# backend/uploads/ (this file is backend/app/api/invoices.py). Only a scratch copy for the
# extractor: the file is kept in the database and the copy is deleted afterwards.
UPLOAD_DIR = Path(__file__).resolve().parents[2] / "uploads"
MAX_BYTES = 10 * 1024 * 1024

# The first bytes of each accepted format: the content must match the extension
SIGNATURES = {
    ".pdf": (b"%PDF",),
    ".png": (b"\x89PNG\r\n\x1a\n",),
    ".jpg": (b"\xff\xd8\xff",),
    ".jpeg": (b"\xff\xd8\xff",),
}
ALLOWED_SUFFIXES = set(SIGNATURES)

# --- What the API returns ---

def _as_utc(value: datetime) -> datetime:
    """Times are stored in UTC. SQLite drops the time zone on the way back; put it back so
    every time the API returns says it is UTC and browsers show it in local time."""
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


UtcDatetime = Annotated[datetime, AfterValidator(_as_utc)]

class InvoiceSummary(BaseModel):
    id: int
    file_name: str
    status: str
    document_type: str | None
    invoice_number: str | None
    created_at: UtcDatetime


class HumanDecisionOut(BaseModel):
    action: str
    comment: str
    decided_by: str
    decided_at: UtcDatetime


class InvoiceDetail(InvoiceSummary):
    status_text: str              # the status in plain words
    reasons: list[Reason]         # the rule engine's reasons, for AP staff
    explanation: list[str]        # the same reasons in plain words, for the intake user
    decision: HumanDecisionOut | None = None   # the last human decision and its comment
    returned_by_manager: HumanDecisionOut | None = None  # set while a returned request is held
    extracted: ExtractedInvoice | None
    pending_action: str | None = None
    has_document: bool = False


class ExtractionRunOut(BaseModel):
    raw_output: str | None
    usage: dict | None
    error: str | None
    created_at: UtcDatetime


class AuditEventOut(BaseModel):
    id: int
    event_type: str
    actor: str
    details: dict | None
    created_at: UtcDatetime


# --- Dependencies (tests replace them) ---

def get_session():
    with SessionLocal() as session:
        yield session


def get_extractor() -> Extractor:
    return current_extractor()


# --- Helpers ---

def build_detail(session: Session, row: InvoiceRow, user: User) -> InvoiceDetail:
    evaluation = get_latest_evaluation(session, row.id)
    reasons = [Reason(**r) for r in json.loads(evaluation.reasons_json)] if evaluation else []
    extracted = (
        ExtractedInvoice.model_validate_json(row.extracted_json)
        if row.extracted_json and user.role != "intake"
        else None
    )
    events = get_audit_trail(session, row.id)
    pending_events = [event for event in events if event.event_type == "manager_approval_requested"]
    decision_events = [event for event in events if event.event_type == "human_decision"]
    decision = None
    if decision_events:
        last = decision_events[-1]
        details = json.loads(last.details_json or "{}")
        decision = HumanDecisionOut(
            action=details.get("action", ""),
            comment=details.get("comment", ""),
            decided_by=last.actor,
            decided_at=last.created_at,
        )
    returned = None
    returned_events = [event for event in events if event.event_type == "manager_request_returned"]
    if row.status == "held_for_review" and returned_events:
        last = returned_events[-1]
        returned = HumanDecisionOut(
            action="return_to_review",
            comment=json.loads(last.details_json or "{}").get("comment", ""),
            decided_by=last.actor,
            decided_at=last.created_at,
        )
    pending_action = None
    if row.status == "pending_manager_approval" and pending_events:
        details = json.loads(pending_events[-1].details_json or "{}")
        pending_action = details.get("requested_action")
    summary = InvoiceSummary.model_validate(row, from_attributes=True)
    return InvoiceDetail(
        **summary.model_dump(),
        status_text=status_text(row.status),
        reasons=reasons,
        explanation=explain(reasons),
        decision=decision,
        returned_by_manager=returned,
        extracted=extracted,
        pending_action=pending_action,
        has_document=get_document(session, row.id) is not None,
    )


def get_or_404(session: Session, invoice_id: int) -> InvoiceRow:
    row = get_invoice(session, invoice_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Invoice not found")
    return row


def ensure_invoice_access(session: Session, row: InvoiceRow, user: User) -> None:
    if user.role != "intake":
        return
    is_owner = any(
        event.event_type == "uploaded" and event.actor == user.actor
        for event in get_audit_trail(session, row.id)
    )
    if not is_owner:
        raise HTTPException(status_code=403, detail="You can only view invoices you uploaded")


# --- Endpoints ---

@router.post("", response_model=InvoiceDetail, status_code=201)
def upload_invoice(
    file: UploadFile,
    session: Session = Depends(get_session),
    extract: Extractor = Depends(get_extractor),
    # Only intake uploads: whoever enters an invoice must not be the one who approves it
    # (segregation of duties)
    user: User = Depends(require_roles("intake")),
):
    """Upload a PDF or image and run the whole pipeline. Returns when the verdict is ready."""
    name = Path(file.filename or "").name  # drops any folder part of the client's name
    if Path(name).suffix.lower() not in ALLOWED_SUFFIXES:
        raise HTTPException(status_code=415, detail="Only PDF, PNG and JPEG files are accepted")

    data = file.file.read(MAX_BYTES + 1)
    if not data:
        raise HTTPException(status_code=400, detail="The file is empty")
    if len(data) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="The file is larger than 10 MB")
    suffix = Path(name).suffix.lower()
    if not data.startswith(SIGNATURES[suffix]):
        raise HTTPException(
            status_code=415,
            detail=f"The file content is not a {suffix[1:].upper()}, although its name ends in {suffix}",
        )

    # uploads/<random id>/<original name>: no collisions and the original name is kept
    folder = UPLOAD_DIR / uuid.uuid4().hex
    folder.mkdir(parents=True)
    path = folder / name
    path.write_bytes(data)

    try:
        parameters = get_current_parameters(session)
        row = process_document(session, path, user.actor, params=parameters, extract=extract)
    finally:
        shutil.rmtree(folder, ignore_errors=True)  # the database keeps the file
    return build_detail(session, row, user)


@router.get("", response_model=list[InvoiceSummary])
def list_all(
    status: str | None = None,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
):
    rows = list_invoices(session, status)
    if user.role == "intake":
        rows = [
            row for row in rows
            if any(
                event.event_type == "uploaded" and event.actor == user.actor
                for event in get_audit_trail(session, row.id)
            )
        ]
    return [InvoiceSummary.model_validate(r, from_attributes=True) for r in rows]


@router.get("/{invoice_id}", response_model=InvoiceDetail)
def get_one(
    invoice_id: int,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
):
    row = get_or_404(session, invoice_id)
    ensure_invoice_access(session, row, user)
    return build_detail(session, row, user)


@router.get("/{invoice_id}/audit", response_model=list[AuditEventOut])
def get_audit(
    invoice_id: int,
    session: Session = Depends(get_session),
    user: User = Depends(require_roles("analyst", "manager")),
):
    get_or_404(session, invoice_id)
    return [
        AuditEventOut(
            id=e.id,
            event_type=e.event_type,
            actor=e.actor,
            details=json.loads(e.details_json) if e.details_json else None,
            created_at=e.created_at,
        )
        for e in get_audit_trail(session, invoice_id)
    ]

@router.get("/{invoice_id}/document")
def get_original_document(
    invoice_id: int,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
):
    """The uploaded file, shown inline. Intake users only get their own uploads."""
    row = get_or_404(session, invoice_id)
    ensure_invoice_access(session, row, user)
    document = get_document(session, invoice_id)
    if document is None:
        raise HTTPException(status_code=404, detail="The original file is not stored for this invoice")
    return Response(
        content=document.content,
        media_type=document.content_type,
        headers={"Content-Disposition": f"inline; filename*=UTF-8''{quote(document.file_name)}"},
    )


@router.get("/{invoice_id}/extraction-runs", response_model=list[ExtractionRunOut])
def get_model_outputs(
    invoice_id: int,
    session: Session = Depends(get_session),
    user: User = Depends(require_roles("analyst", "manager")),
):
    """What the model returned for this invoice, or why the call failed."""
    get_or_404(session, invoice_id)
    return [
        ExtractionRunOut(
            raw_output=run.raw_output,
            usage=json.loads(run.usage_json) if run.usage_json else None,
            error=run.error,
            created_at=run.created_at,
        )
        for run in get_extraction_runs(session, invoice_id)
    ]
