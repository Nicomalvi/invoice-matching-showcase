"""Matching invoice lines to PO lines.

PUR-4112 has line 1 GRD-64-CT "Countertop burr grinder, 64 mm"
and line 2 JUG-600-SS "Stainless steel milk jug, 600 ml". 8 grinders and 24 jugs were received.
"""
from decimal import Decimal

from app.domain.engine import evaluate, match_line
from app.domain.models import ExtractedInvoice, ExtractedLine, Outcome, ProcessedInvoice, RuleParameters
from app.domain.reference import load_reference_data

ref = load_reference_data()
PO_4112 = ref.purchase_orders["PUR-4112"]

GRINDER = "Countertop burr grinder, 64 mm"
JUG = "Stainless steel milk jug, 600 ml"


def line(description, quantity, unit_price, **extra):
    return {"description": description, "quantity": quantity, "unit_price": unit_price, **extra}


def make_invoice(**overrides) -> ExtractedInvoice:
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


# --- 1. Printed PO line number ---

def test_printed_po_line_number_matches_a_different_wording():
    invoice = make_invoice(lines=[
        line("Burr grinder", "8", "412.00", po_line_reference=1),
        line(JUG, "24", "17.50"),
    ])
    assert evaluate(invoice, ref).outcome == Outcome.AUTO_PAY


def test_printed_po_line_number_that_contradicts_the_description_is_unmatched():
    # The description is clearly the jug (line 2) but the printed number says line 1
    found = match_line(ExtractedLine(description=JUG, po_line_reference=1), [PO_4112])
    assert found is None


def test_printed_po_line_number_that_exists_on_two_pos_is_not_enough():
    # Both POs of the same supplier have a line 1: the number alone is ambiguous
    invoice = make_invoice(
        invoice_date="2026-04-10",
        po_references=["PUR-4112", "PUR-4136"],
        lines=[line("Hardware item", "1", "412.00", po_line_reference=1)],
    )
    result = evaluate(invoice, ref)
    assert result.outcome == Outcome.HELD
    assert codes(result) == ["LINE_UNMATCHED"]


# --- 2. Printed item code ---

def test_item_code_matches_regardless_of_formatting():
    invoice = make_invoice(lines=[
        line("Grinder", "8", "412.00", item_code="grd 64 ct"),
        line("Jug", "24", "17.50", item_code="JUG-600-SS"),
    ])
    assert evaluate(invoice, ref).outcome == Outcome.AUTO_PAY


# --- 3. Same description ---

def test_punctuation_and_unit_spacing_do_not_matter():
    invoice = make_invoice(lines=[line(GRINDER, "8", "412.00"), line("Stainless-steel milk jug 600ml", "24", "17.50")])
    assert evaluate(invoice, ref).outcome == Outcome.AUTO_PAY


# --- 4. Similar description: proposed, always held ---

def test_similar_description_is_held_as_uncertain():
    invoice = make_invoice(lines=[line("Counter-top burr grinder 64 mm", "8", "412.00"), line(JUG, "24", "17.50")])
    result = evaluate(invoice, ref)
    assert result.outcome == Outcome.HELD
    assert codes(result) == ["LINE_MATCH_UNCERTAIN"]
    assert "PUR-4112 line 1" in result.reasons[0].message


def test_uncertain_match_is_still_checked_for_price_and_quantity():
    invoice = make_invoice(lines=[line("Counter-top burr grinder 64 mm", "9", "450.00"), line(JUG, "24", "17.50")])
    assert codes(evaluate(invoice, ref)) == [
        "LINE_MATCH_UNCERTAIN",
        "PRICE_OUT_OF_TOLERANCE",
        "QUANTITY_EXCEEDS_AVAILABLE",
    ]


def test_analyst_confirms_an_uncertain_match_by_setting_the_po_line():
    # The correction an analyst would make: same text, plus the PO line number
    invoice = make_invoice(lines=[
        line("Counter-top burr grinder 64 mm", "8", "412.00", po_line_reference=1),
        line(JUG, "24", "17.50"),
    ])
    assert evaluate(invoice, ref).outcome == Outcome.AUTO_PAY


def test_vaguely_similar_description_is_unmatched():
    invoice = make_invoice(lines=[line("Grinder for the countertop", "8", "412.00"), line(JUG, "24", "17.50")])
    assert codes(evaluate(invoice, ref)) == ["LINE_UNMATCHED"]


# --- Quantity already approved uses the same matching ---

def test_approved_quantity_counts_lines_matched_by_po_line_number():
    earlier = make_invoice(
        invoice_number="FM26-2190",
        invoice_date="2026-03-05",
        lines=[line("Burr grinder", "5", "412.00", po_line_reference=1)],
    )
    previous = [ProcessedInvoice(invoice=earlier, status="approved")]
    result = evaluate(make_invoice(), ref, previous)
    assert result.outcome == Outcome.HELD
    assert codes(result) == ["QUANTITY_EXCEEDS_AVAILABLE"]


def test_tolerance_message_shows_decimals():
    invoice = make_invoice(lines=[line(GRINDER, "8", "412.00"), line(JUG, "24", "19.00")])
    result = evaluate(invoice, ref, params=RuleParameters(price_tolerance=Decimal("0.025")))
    assert "±2.5%" in result.reasons[0].message
