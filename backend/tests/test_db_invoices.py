import json
from decimal import Decimal

import pytest
from sqlalchemy.orm import Session

from app.db.invoice_repo import (
    append_audit_event,
    create_invoice,
    get_audit_trail,
    load_previous_invoices,
    record_evaluation,
)
from app.domain.engine import evaluate
from app.domain.models import (
    EvaluationResult,
    ExtractedInvoice,
    Outcome,
    Reason,
    RuleParameters,
)
from app.domain.reference import load_reference_data

ref = load_reference_data()


@pytest.fixture
def session(db_engine):
    with Session(db_engine) as s:
        yield s


def make_invoice(**overrides) -> ExtractedInvoice:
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


def test_invoice_round_trip_keeps_exact_decimals(session):
    create_invoice(session, "a.pdf", "invoice", make_invoice(), "auto_pay")
    session.commit()
    previous = load_previous_invoices(session)
    assert len(previous) == 1
    assert previous[0].status == "auto_pay"
    assert previous[0].invoice.total_amount == Decimal("4533.52")
    assert previous[0].invoice.lines[0].quantity == Decimal("8")


def test_history_skips_non_invoices_and_can_exclude_one(session):
    create_invoice(session, "quote.pdf", "quotation", None, "not_invoice")
    first = create_invoice(session, "a.pdf", "invoice", make_invoice(), "auto_pay")
    second = create_invoice(session, "b.pdf", "invoice", make_invoice(invoice_number="FM26-2210"), "held_for_review")
    session.commit()
    assert len(load_previous_invoices(session)) == 2  # the quotation has no extracted data
    excluded = load_previous_invoices(session, exclude_invoice_id=second.id)
    assert len(excluded) == 1
    assert excluded[0].invoice.invoice_number == "FM26-2208"
    assert first.id != second.id


def test_evaluation_is_a_snapshot_with_its_parameters(session):
    row = create_invoice(session, "a.pdf", "invoice", make_invoice(), "received")
    result = EvaluationResult(
        outcome=Outcome.HELD,
        reasons=[Reason(code="PRICE_OUT_OF_TOLERANCE", message="Line 1: +4%")],
    )
    evaluation = record_evaluation(session, row, result, RuleParameters(price_tolerance=Decimal("0.05")))
    session.commit()
    assert row.status == "held_for_review"
    assert json.loads(evaluation.parameters_json)["price_tolerance"] == "0.05"
    assert json.loads(evaluation.reasons_json)[0]["code"] == "PRICE_OUT_OF_TOLERANCE"


def test_audit_trail_keeps_order_and_details(session):
    row = create_invoice(session, "a.pdf", "invoice", make_invoice(), "received")
    append_audit_event(session, row.id, "uploaded", "intake@example.com")
    append_audit_event(session, row.id, "evaluated", "system", {"outcome": "held_for_review"})
    session.commit()
    trail = get_audit_trail(session, row.id)
    assert [e.event_type for e in trail] == ["uploaded", "evaluated"]
    assert trail[0].actor == "intake@example.com"
    assert json.loads(trail[1].details_json) == {"outcome": "held_for_review"}


def test_audit_events_cannot_be_modified(session):
    row = append_audit_event(session, None, "uploaded", "system")
    session.commit()
    row.event_type = "tampered"
    with pytest.raises(ValueError):
        session.commit()
    session.rollback()


def test_audit_events_cannot_be_deleted(session):
    row = append_audit_event(session, None, "uploaded", "system")
    session.commit()
    session.delete(row)
    with pytest.raises(ValueError):
        session.commit()
    session.rollback()


def test_stored_history_detects_duplicates(session):
    """The engine rejects a second copy because the first one lives in the database."""
    invoice = make_invoice()
    first_result = evaluate(invoice, ref, load_previous_invoices(session))
    assert first_result.outcome == Outcome.AUTO_PAY

    row = create_invoice(session, "a.pdf", "invoice", invoice, "received")
    record_evaluation(session, row, first_result, RuleParameters())
    session.commit()

    second_result = evaluate(invoice, ref, load_previous_invoices(session))
    assert second_result.outcome == Outcome.REJECTED
    assert [r.code for r in second_result.reasons] == ["DUPLICATE_INVOICE"]
