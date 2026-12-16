import json
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from app.db.invoice_repo import get_audit_trail
from app.db.reference_repo import save_reference_data
from app.domain.models import ExtractedInvoice
from app.domain.reference import load_reference_data
from app.extraction.extractor import ExtractionError, ExtractionResult
from app.services.intake import process_document


@pytest.fixture(autouse=True)
def documents_in_tmp(tmp_path, monkeypatch):
    """Tests refer to documents by name; they are created in a temporary folder."""
    monkeypatch.chdir(tmp_path)


def doc(name: str) -> Path:
    path = Path(name)
    path.write_bytes(b"%PDF-fake")
    return path


@pytest.fixture
def session(db_engine):
    with Session(db_engine) as s:
        save_reference_data(s, load_reference_data())
        yield s


def clean_invoice(**overrides) -> ExtractedInvoice:
    """A clean FM26-2208 invoice (PUR-4112): 8 grinders and 24 jugs, all received."""
    data = {
        "supplier_tax_id": "IT03927518461",
        "invoice_number": "FM26-2208",
        "invoice_date": "2026-03-06",
        "currency": "EUR",
        "po_references": ["PUR-4112"],
        "total_amount": "4533.52",
        "lines": [
            {"description": "Countertop burr grinder, 64 mm", "quantity": "8", "unit_price": "412.00"},
            {"description": "Stainless steel milk jug, 600 ml", "quantity": "24", "unit_price": "17.50"},
        ],
    }
    data.update(overrides)
    return ExtractedInvoice(**data)


def fake_extractor(invoice: ExtractedInvoice | None, document_type: str = "invoice"):
    """Stands in for the model: always returns the same reading."""
    def extract(path: Path) -> ExtractionResult:
        return ExtractionResult(
            is_invoice=invoice is not None, document_type=document_type, invoice=invoice
        )
    return extract


def event_types(session, row) -> list[str]:
    return [e.event_type for e in get_audit_trail(session, row.id)]


def test_clean_invoice_ends_auto_pay_with_full_audit_trail(session):
    row = process_document(session, doc("a.pdf"), "intake@example.com", extract=fake_extractor(clean_invoice()))
    assert row.status == "auto_pay"
    assert row.invoice_number == "FM26-2208"
    assert event_types(session, row) == ["uploaded", "extracted", "evaluated"]
    trail = get_audit_trail(session, row.id)
    assert trail[0].actor == "intake@example.com"
    assert json.loads(trail[2].details_json) == {"outcome": "auto_pay", "reason_codes": []}


def test_second_copy_is_rejected_as_duplicate(session):
    extract = fake_extractor(clean_invoice())
    first = process_document(session, doc("a.pdf"), "intake", extract=extract)
    second = process_document(session, doc("b.pdf"), "intake", extract=extract)
    assert first.status == "auto_pay"
    assert second.status == "rejected"
    details = json.loads(get_audit_trail(session, second.id)[-1].details_json)
    assert details["reason_codes"] == ["DUPLICATE_INVOICE"]


def test_invoice_is_not_a_duplicate_of_itself(session):
    # Regression guard: the history must exclude the invoice being evaluated
    row = process_document(session, doc("a.pdf"), "intake", extract=fake_extractor(clean_invoice()))
    assert row.status != "rejected"


def test_quotation_is_stopped_at_intake(session):
    row = process_document(session, doc("q.pdf"), "intake", extract=fake_extractor(None, "quotation"))
    assert row.status == "not_invoice"
    assert row.document_type == "quotation"
    assert event_types(session, row) == ["uploaded", "stopped_not_invoice"]


def test_extraction_failure_is_recorded_not_raised(session):
    def broken(path: Path) -> ExtractionResult:
        raise ExtractionError("Model call failed (500)")

    row = process_document(session, doc("a.pdf"), "intake", extract=broken)
    assert row.status == "extraction_failed"
    assert event_types(session, row) == ["uploaded", "extraction_failed"]
    assert "500" in json.loads(get_audit_trail(session, row.id)[-1].details_json)["error"]


def test_unknown_po_is_rejected(session):
    invoice = clean_invoice(po_references=["PUR-4198"])
    row = process_document(session, doc("a.pdf"), "intake", extract=fake_extractor(invoice))
    assert row.status == "rejected"

def test_unexpected_extractor_error_ends_in_extraction_failed(session):
    def crashing(path):
        raise RuntimeError("bug in the extractor")

    row = process_document(session, doc("a.pdf"), "intake", extract=crashing)
    assert row.status == "extraction_failed"
    events = get_audit_trail(session, row.id)
    assert events[-1].event_type == "extraction_failed"
    assert "RuntimeError" in json.loads(events[-1].details_json)["error"]


def test_document_and_model_output_are_stored(session):
    from app.db.invoice_repo import get_document, get_extraction_runs
    from app.extraction.extractor import ExtractionResult

    def with_raw(path):
        return ExtractionResult(
            is_invoice=True, document_type="invoice", invoice=clean_invoice(),
            raw_output='{"is_invoice": true}', usage={"total_tokens": 1200},
        )

    row = process_document(session, doc("a.pdf"), "intake", extract=with_raw)
    assert get_document(session, row.id).content == b"%PDF-fake"
    run = get_extraction_runs(session, row.id)[0]
    assert run.raw_output == '{"is_invoice": true}'
    assert json.loads(run.usage_json) == {"total_tokens": 1200}
