"""Closed POs and amounts that must add up."""
import re
from pathlib import Path

from app.domain.engine import evaluate
from app.domain.explanations import REASON_TEXT, explain
from app.domain.models import ExtractedInvoice, Outcome, Reason
from app.domain.reference import ReferenceData, load_reference_data

ref = load_reference_data()

GRINDER = "Countertop burr grinder, 64 mm"
JUG = "Stainless steel milk jug, 600 ml"


def line(description, quantity, unit_price, line_total):
    return {"description": description, "quantity": quantity, "unit_price": unit_price, "line_total": line_total}


def make_invoice(**overrides) -> ExtractedInvoice:
    """FM26-2208 exactly as printed: 3296.00 + 420.00 = 3716.00, VAT 817.52, total 4533.52."""
    data = {
        "supplier_tax_id": "IT03927518461",
        "invoice_number": "FM26-2208",
        "invoice_date": "2026-03-06",
        "currency": "EUR",
        "po_references": ["PUR-4112"],
        "subtotal": "3716.00",
        "tax_amount": "817.52",
        "total_amount": "4533.52",
        "lines": [line(GRINDER, "8", "412.00", "3296.00"), line(JUG, "24", "17.50", "420.00")],
    }
    data.update(overrides)
    return ExtractedInvoice(**data)


def codes(result) -> list[str]:
    return [reason.code for reason in result.reasons]


def with_po_status(status: str) -> ReferenceData:
    pos = [
        po.model_copy(update={"status": status}) if po.po_number == "PUR-4112" else po
        for po in ref.purchase_orders.values()
    ]
    return ReferenceData(list(ref.suppliers.values()), pos, ref.grns)


def test_consistent_amounts_pass():
    assert evaluate(make_invoice(), ref).outcome == Outcome.AUTO_PAY


def test_line_total_that_does_not_match_quantity_times_price_is_held():
    invoice = make_invoice(lines=[line(GRINDER, "8", "412.00", "3269.00"), line(JUG, "24", "17.50", "420.00")])
    result = evaluate(invoice, ref)
    assert result.outcome == Outcome.HELD
    assert "AMOUNTS_DO_NOT_ADD_UP" in codes(result)
    assert "3296.00" in result.reasons[0].message


def test_subtotal_that_is_not_the_sum_of_the_lines_is_held():
    assert codes(evaluate(make_invoice(subtotal="3761.00", tax_amount="772.52"), ref)) == ["AMOUNTS_DO_NOT_ADD_UP"]


def test_total_that_is_not_subtotal_plus_tax_is_held():
    assert codes(evaluate(make_invoice(total_amount="4353.52"), ref)) == ["AMOUNTS_DO_NOT_ADD_UP"]


def test_one_cent_of_rounding_is_accepted():
    assert evaluate(make_invoice(total_amount="4533.53"), ref).outcome == Outcome.AUTO_PAY


def test_missing_amounts_skip_the_check():
    invoice = make_invoice(subtotal=None, tax_amount=None, lines=[
        {"description": GRINDER, "quantity": "8", "unit_price": "412.00"},
        {"description": JUG, "quantity": "24", "unit_price": "17.50"},
    ])
    assert evaluate(invoice, ref).outcome == Outcome.AUTO_PAY


def test_closed_po_is_held():
    result = evaluate(make_invoice(), with_po_status("closed"))
    assert result.outcome == Outcome.HELD
    assert codes(result) == ["PO_CLOSED"]


def test_partially_invoiced_po_is_normal():
    assert evaluate(make_invoice(), with_po_status("partially_invoiced")).outcome == Outcome.AUTO_PAY


# --- Plain-language explanations ---

def test_every_reason_code_of_the_engine_has_a_plain_sentence():
    source = (Path(__file__).parents[1] / "app" / "domain" / "engine.py").read_text(encoding="utf-8")
    engine_codes = set(re.findall(r'code="([A-Z_]+)"', source))
    assert engine_codes, "no reason codes found in engine.py"
    assert engine_codes <= set(REASON_TEXT)


def test_explanations_are_deduplicated():
    reasons = [
        Reason(code="MISSING_FIELD", message="Line 1: could not read the quantity."),
        Reason(code="MISSING_FIELD", message="Line 2: could not read the quantity."),
        Reason(code="PRICE_OUT_OF_TOLERANCE", message="Line 3: +4%"),
    ]
    assert explain(reasons) == [REASON_TEXT["MISSING_FIELD"], REASON_TEXT["PRICE_OUT_OF_TOLERANCE"]]
