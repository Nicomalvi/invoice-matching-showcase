"""Clearing demo invoices without touching anything else."""
import json

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import DatabaseError
from sqlalchemy.orm import Session

from app.db import tables
from app.db.invoice_repo import append_audit_event
from app.db.maintenance import count_invoice_data, reset_invoice_data
from app.db.reference_repo import save_reference_data
from app.db.rule_parameter_repo import add_parameter_version
from app.domain.models import ExtractedInvoice, RuleParameters
from app.domain.reference import load_reference_data
from app.services.intake import process_document
from app.extraction.extractor import ExtractionResult


def count(session, table) -> int:
    return session.scalar(select(func.count()).select_from(table))


@pytest.fixture
def filled(db_engine, tmp_path):
    """Reference data, one parameter change and two processed invoices."""
    invoice = ExtractedInvoice(
        supplier_tax_id="IT03927518461", invoice_number="FM26-2208", invoice_date="2026-03-06",
        currency="EUR", po_references=["PUR-4112"], total_amount="4533.52",
        lines=[{"description": "Countertop burr grinder, 64 mm", "quantity": "8", "unit_price": "412.00"}],
    )
    def extract(path):
        return ExtractionResult(is_invoice=True, document_type="invoice", invoice=invoice, raw_output="{}")
    with Session(db_engine) as s:
        save_reference_data(s, load_reference_data())
        add_parameter_version(s, RuleParameters(), "manager@local")
        append_audit_event(s, None, "rule_parameters_changed", "manager@local", {"to": "defaults"})
        s.commit()
        for name in ("a.pdf", "b.pdf"):
            path = tmp_path / name
            path.write_bytes(b"%PDF-fake")
            process_document(s, path, "intake@local", extract=extract)
    return db_engine


def test_reset_deletes_invoices_and_keeps_everything_else(filled):
    before = count_invoice_data(filled)
    assert before["invoices"] == 2 and before["documents"] == 2

    reset_invoice_data(filled, "admin@reset-script")

    assert not any(count_invoice_data(filled).values())
    with Session(filled) as s:
        assert count(s, tables.SupplierRow) == 6
        assert count(s, tables.PurchaseOrderRow) == 10
        assert count(s, tables.RuleParametersRow) == 1
        global_events = [e.event_type for e in s.scalars(select(tables.AuditEventRow))]
        assert global_events == ["rule_parameters_changed", "invoices_reset"]
        reset = s.scalars(select(tables.AuditEventRow).where(tables.AuditEventRow.event_type == "invoices_reset")).one()
        assert reset.actor == "admin@reset-script"
        assert json.loads(reset.details_json)["deleted"]["invoices"] == 2


def test_the_audit_trail_is_protected_again_after_a_reset(filled):
    reset_invoice_data(filled, "admin@reset-script")
    with pytest.raises(DatabaseError, match="append-only"):
        with filled.begin() as connection:
            connection.execute(text("DELETE FROM audit_events"))


def test_a_duplicate_is_no_longer_found_after_a_reset(filled, tmp_path):
    reset_invoice_data(filled, "admin@reset-script")
    invoice = ExtractedInvoice(
        supplier_tax_id="IT03927518461", invoice_number="FM26-2208", invoice_date="2026-03-06",
        currency="EUR", po_references=["PUR-4112"],
        lines=[{"description": "Countertop burr grinder, 64 mm", "quantity": "8", "unit_price": "412.00"}],
    )
    path = tmp_path / "again.pdf"
    path.write_bytes(b"%PDF-fake")
    with Session(filled) as s:
        row = process_document(s, path, "intake@local", extract=lambda p: ExtractionResult(
            is_invoice=True, document_type="invoice", invoice=invoice))
        assert row.status == "auto_pay"
