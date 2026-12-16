from decimal import Decimal

from app.domain.engine import evaluate
from app.domain.models import ExtractedInvoice, Outcome, ProcessedInvoice, RuleParameters
from app.domain.reference import ReferenceData, load_reference_data

ref = load_reference_data()

GRINDER = "Countertop burr grinder, 64 mm"
JUG = "Stainless steel milk jug, 600 ml"


def line(description, quantity, unit_price):
    return {"description": description, "quantity": quantity, "unit_price": unit_price}


def make_invoice(**overrides) -> ExtractedInvoice:
    """A clean FM26-2208 invoice (PUR-4112, Ferrolume): 8 grinders and 24 jugs, all received."""
    data = {
        "supplier_tax_id": "IT03927518461",
        "invoice_number": "FM26-2208",
        "invoice_date": "2026-03-06",
        "currency": "EUR",
        "po_references": ["PUR-4112"],
        "total_amount": "4533.52",
        "lines": [line(GRINDER, "8", "412.00"), line(JUG, "24", "17.50")],
    }
    data.update(overrides)
    return ExtractedInvoice(**data)


def codes(result) -> list[str]:
    return [reason.code for reason in result.reasons]


def test_clean_invoice_is_auto_pay():
    result = evaluate(make_invoice(), ref)
    assert result.outcome == Outcome.AUTO_PAY
    assert result.reasons == []


def test_price_just_beyond_tolerance_is_held():
    # 18.05 vs 17.50 = +3.14%
    result = evaluate(make_invoice(lines=[line(GRINDER, "8", "412.00"), line(JUG, "24", "18.05")]), ref)
    assert result.outcome == Outcome.HELD
    assert codes(result) == ["PRICE_OUT_OF_TOLERANCE"]


def test_price_exactly_at_tolerance_passes():
    # 18.025 vs 17.50 = exactly +3%, which is not "beyond" the tolerance
    result = evaluate(make_invoice(lines=[line(GRINDER, "8", "412.00"), line(JUG, "24", "18.025")]), ref)
    assert result.outcome == Outcome.AUTO_PAY


def test_price_below_the_po_is_also_held():
    # 16.75 vs 17.50 = -4.29%: the tolerance applies in both directions
    result = evaluate(make_invoice(lines=[line(GRINDER, "8", "412.00"), line(JUG, "24", "16.75")]), ref)
    assert result.outcome == Outcome.HELD
    assert "PRICE_OUT_OF_TOLERANCE" in codes(result)


def test_tolerance_is_a_parameter():
    # The same +3.14% passes if the manager raises the tolerance to 5%
    invoice = make_invoice(lines=[line(GRINDER, "8", "412.00"), line(JUG, "24", "18.05")])
    result = evaluate(invoice, ref, params=RuleParameters(price_tolerance=Decimal("0.05")))
    assert result.outcome == Outcome.AUTO_PAY


def test_quantity_above_received_holds_the_whole_invoice():
    # 9 grinders invoiced, 8 received (5 + 3 in two GRNs)
    result = evaluate(make_invoice(lines=[line(GRINDER, "9", "412.00"), line(JUG, "24", "17.50")]), ref)
    assert result.outcome == Outcome.HELD
    assert codes(result) == ["QUANTITY_EXCEEDS_AVAILABLE"]


def test_partial_delivery_is_held():
    # KL.26.0385: 18 pallets invoiced, 14 received
    invoice = make_invoice(
        supplier_tax_id="NL862049172B01",
        invoice_number="KL.26.0385",
        invoice_date="2026-05-04",
        po_references=["PUR-4142"],
        lines=[line("Refrigerated pallet, port to roastery", "18", "96.00")],
    )
    result = evaluate(invoice, ref)
    assert result.outcome == Outcome.HELD
    assert "QUANTITY_EXCEEDS_AVAILABLE" in codes(result)


def test_previously_approved_quantity_is_deducted():
    earlier = make_invoice(
        invoice_number="FM26-2190",
        invoice_date="2026-03-05",
        lines=[line(GRINDER, "5", "412.00")],
    )
    previous = [ProcessedInvoice(invoice=earlier, status="auto_pay")]
    # 5 grinders already approved, so only 3 remain; this invoice bills 8
    result = evaluate(make_invoice(), ref, previous)
    assert result.outcome == Outcome.HELD
    assert "QUANTITY_EXCEEDS_AVAILABLE" in codes(result)


def test_quantity_on_a_held_invoice_is_not_deducted():
    earlier = make_invoice(
        invoice_number="FM26-2190",
        invoice_date="2026-03-05",
        lines=[line(GRINDER, "5", "412.00")],
    )
    previous = [ProcessedInvoice(invoice=earlier, status="held_for_review")]
    result = evaluate(make_invoice(), ref, previous)
    assert result.outcome == Outcome.AUTO_PAY


def test_unmatched_line_is_held():
    invoice = make_invoice(lines=[line("Drum roaster, 15 kg, gas", "1", "18400.00")])
    result = evaluate(invoice, ref)
    assert result.outcome == Outcome.HELD
    assert codes(result) == ["LINE_UNMATCHED"]


def test_description_match_ignores_case_and_spacing():
    invoice = make_invoice(
        lines=[line("countertop  BURR grinder, 64 MM", "8", "412.00"), line(JUG, "24", "17.50")]
    )
    assert evaluate(invoice, ref).outcome == Outcome.AUTO_PAY


def test_inactive_supplier_is_held():
    # No PO in the sample data belongs to the inactive supplier, so deactivate Ferrolume here
    inactive_ref = ReferenceData(
        suppliers=[
            s.model_copy(update={"status": "inactive"}) if s.supplier_id == "V-13" else s
            for s in ref.suppliers.values()
        ],
        purchase_orders=list(ref.purchase_orders.values()),
        grns=ref.grns,
    )
    result = evaluate(make_invoice(), inactive_ref)
    assert result.outcome == Outcome.HELD
    assert codes(result) == ["SUPPLIER_INACTIVE"]


def test_unreadable_quantity_is_held():
    # DD90588: the quantity was stained, so the model returned null
    invoice = make_invoice(
        supplier_tax_id="IE3907254T",
        invoice_number="DD90588",
        invoice_date="2026-05-11",
        po_references=["PUR-4149"],
        lines=[line("Whole milk, 10 L bag-in-box", None, "11.40")],
    )
    result = evaluate(invoice, ref)
    assert result.outcome == Outcome.HELD
    assert "MISSING_FIELD" in codes(result)


def test_unreadable_key_field_is_held():
    result = evaluate(make_invoice(invoice_number=None), ref)
    assert result.outcome == Outcome.HELD
    assert "MISSING_FIELD" in codes(result)


def test_currency_mismatch_is_held():
    result = evaluate(make_invoice(currency="USD"), ref)
    assert result.outcome == Outcome.HELD
    assert codes(result) == ["CURRENCY_MISMATCH"]


def test_same_date_and_total_with_different_number_is_held():
    twin = make_invoice(invoice_number="FM26-2209")
    previous = [ProcessedInvoice(invoice=twin, status="auto_pay")]
    result = evaluate(make_invoice(), ref, previous)
    assert result.outcome == Outcome.HELD
    assert "SAME_AMOUNT_AND_DATE" in codes(result)


def test_invoice_without_lines_is_held():
    result = evaluate(make_invoice(lines=[]), ref)
    assert result.outcome == Outcome.HELD
    assert codes(result) == ["NO_LINES"]


def test_rejection_takes_precedence_over_holds():
    # An unknown PO is a rejection; hold rules are not even evaluated
    result = evaluate(make_invoice(po_references=["PUR-4198"]), ref)
    assert result.outcome == Outcome.REJECTED
    assert codes(result) == ["PO_NOT_FOUND"]
