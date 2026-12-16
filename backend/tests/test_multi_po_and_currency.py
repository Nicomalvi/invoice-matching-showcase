"""Invoices referencing several POs, and the currency in the same-date/same-amount check."""
from app.domain.engine import evaluate
from app.domain.models import ExtractedInvoice, Outcome, ProcessedInvoice
from app.domain.reference import ReferenceData, load_reference_data

ref = load_reference_data()

GRINDER = "Countertop burr grinder, 64 mm"
MACHINE = "Two-group espresso machine, 11 L boiler"


def line(description, quantity, unit_price):
    return {"description": description, "quantity": quantity, "unit_price": unit_price}


def two_po_invoice(**overrides) -> ExtractedInvoice:
    """Ferrolume (V-13) bills PUR-4112 (grinders) and PUR-4136 (espresso machines) on one invoice."""
    data = {
        "supplier_tax_id": "IT03927518461",
        "invoice_number": "FM26-2300",
        "invoice_date": "2026-04-27",
        "currency": "EUR",
        "po_references": ["PUR-4112", "PUR-4136"],
        "total_amount": "9596.00",
        "lines": [line(GRINDER, "8", "412.00"), line(MACHINE, "2", "3150.00")],
    }
    data.update(overrides)
    return ExtractedInvoice(**data)


def codes(result) -> list[str]:
    return [reason.code for reason in result.reasons]


def with_po(update_po: str, **fields) -> ReferenceData:
    """A copy of the reference data with one PO changed."""
    pos = [
        po.model_copy(update=fields) if po.po_number == update_po else po
        for po in ref.purchase_orders.values()
    ]
    return ReferenceData(list(ref.suppliers.values()), pos, ref.grns)


def test_each_line_is_matched_to_its_own_po():
    assert evaluate(two_po_invoice(), ref).outcome == Outcome.AUTO_PAY


def test_quantity_is_checked_against_the_po_of_each_line():
    # 3 machines invoiced, 2 received on PUR-4136
    result = evaluate(two_po_invoice(lines=[line(GRINDER, "8", "412.00"), line(MACHINE, "3", "3150.00")]), ref)
    assert codes(result) == ["QUANTITY_EXCEEDS_AVAILABLE"]
    assert "PUR-4136" in result.reasons[0].message


def test_pos_of_different_suppliers_are_rejected():
    # PUR-4107 belongs to V-11, not to the supplier on the invoice
    result = evaluate(two_po_invoice(po_references=["PUR-4112", "PUR-4107"]), ref)
    assert result.outcome == Outcome.REJECTED
    assert codes(result) == ["SUPPLIER_MISMATCH"]


def test_pos_in_different_currencies_are_held():
    result = evaluate(two_po_invoice(), with_po("PUR-4136", currency="USD"))
    assert result.outcome == Outcome.HELD
    assert "CURRENCY_MISMATCH" in codes(result)


def test_invoice_dated_before_any_of_its_pos_is_rejected():
    # 2026-03-10 is after PUR-4112 (02-12) but before PUR-4136 (04-07)
    result = evaluate(two_po_invoice(invoice_date="2026-03-10"), ref)
    assert codes(result) == ["INVOICE_BEFORE_PO"]


def test_same_date_and_amount_in_another_currency_is_not_flagged():
    earlier = ProcessedInvoice(
        invoice=two_po_invoice(invoice_number="FM26-2299", currency="USD"), status="held_for_review"
    )
    assert "SAME_AMOUNT_AND_DATE" not in codes(evaluate(two_po_invoice(), ref, [earlier]))


def test_same_date_amount_and_currency_is_flagged():
    earlier = ProcessedInvoice(invoice=two_po_invoice(invoice_number="FM26-2299"), status="held_for_review")
    assert "SAME_AMOUNT_AND_DATE" in codes(evaluate(two_po_invoice(), ref, [earlier]))
