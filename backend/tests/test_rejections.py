from app.domain.engine import evaluate
from app.domain.models import ExtractedInvoice, Outcome, ProcessedInvoice
from app.domain.reference import load_reference_data

ref = load_reference_data()


def make_invoice(**overrides) -> ExtractedInvoice:
    """A valid FM26-2208 invoice (PUR-4112, Ferrolume). Override fields per test."""
    data = {
        "supplier_tax_id": "IT03927518461",
        "invoice_number": "FM26-2208",
        "invoice_date": "2026-03-06",
        "po_references": ["PUR-4112"],
    }
    data.update(overrides)
    return ExtractedInvoice(**data)


def codes(result) -> list[str]:
    return [reason.code for reason in result.reasons]


def test_valid_invoice_is_not_rejected():
    result = evaluate(make_invoice(), ref)
    assert result.outcome != Outcome.REJECTED


def test_no_po_reference():
    result = evaluate(make_invoice(po_references=[]), ref)
    assert result.outcome == Outcome.REJECTED
    assert "NO_PO_REFERENCE" in codes(result)


def test_po_not_found():
    # TP/0758 references PUR-4198, which is not in the data
    result = evaluate(
        make_invoice(
            supplier_tax_id="PT517382043",
            invoice_number="TP/0758",
            po_references=["PUR-4198"],
        ),
        ref,
    )
    assert result.outcome == Outcome.REJECTED
    assert codes(result) == ["PO_NOT_FOUND"]


def test_supplier_mismatch():
    # PUR-4112 belongs to Ferrolume, but the invoice carries Tavrela's tax ID
    result = evaluate(make_invoice(supplier_tax_id="PT517382043"), ref)
    assert result.outcome == Outcome.REJECTED
    assert "SUPPLIER_MISMATCH" in codes(result)


def test_tax_id_formatting_is_ignored():
    result = evaluate(make_invoice(supplier_tax_id="it 03927518461"), ref)
    assert "SUPPLIER_MISMATCH" not in codes(result)


def test_invoice_dated_before_po():
    # PUR-4112 is dated 2026-02-12
    result = evaluate(make_invoice(invoice_date="2026-02-11"), ref)
    assert result.outcome == Outcome.REJECTED
    assert "INVOICE_BEFORE_PO" in codes(result)


def test_invoice_dated_same_day_as_po_is_valid():
    result = evaluate(make_invoice(invoice_date="2026-02-12"), ref)
    assert "INVOICE_BEFORE_PO" not in codes(result)


def test_duplicate_invoice():
    previous = [ProcessedInvoice(invoice=make_invoice(), status="auto_pay")]
    result = evaluate(make_invoice(), ref, previous)
    assert result.outcome == Outcome.REJECTED
    assert "DUPLICATE_INVOICE" in codes(result)


def test_duplicate_with_different_spelling():
    previous = [ProcessedInvoice(invoice=make_invoice(), status="auto_pay")]
    result = evaluate(make_invoice(invoice_number="fm 26/2208"), ref, previous)
    assert "DUPLICATE_INVOICE" in codes(result)


def test_same_number_from_another_supplier_is_not_a_duplicate():
    other = make_invoice(supplier_tax_id="PT517382043")
    previous = [ProcessedInvoice(invoice=other, status="auto_pay")]
    result = evaluate(make_invoice(), ref, previous)
    assert "DUPLICATE_INVOICE" not in codes(result)


def test_previously_rejected_invoice_does_not_count_as_duplicate():
    previous = [ProcessedInvoice(invoice=make_invoice(), status="rejected")]
    result = evaluate(make_invoice(), ref, previous)
    assert "DUPLICATE_INVOICE" not in codes(result)


def test_leading_zeros_are_not_stripped():
    previous = [ProcessedInvoice(invoice=make_invoice(invoice_number="FM26-208"), status="auto_pay")]
    result = evaluate(make_invoice(invoice_number="FM26-0208"), ref, previous)
    assert "DUPLICATE_INVOICE" not in codes(result)


def test_unknown_po_skips_supplier_check():
    # Without the PO there is no supplier to compare against
    result = evaluate(
        make_invoice(supplier_tax_id="PT517382043", po_references=["PUR-4198"]),
        ref,
    )
    assert codes(result) == ["PO_NOT_FOUND"]
