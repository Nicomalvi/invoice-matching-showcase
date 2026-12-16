from decimal import Decimal

from app.domain.models import ExtractedInvoice


def test_invoice_parses_from_dict():
    data = {
        "supplier_tax_id": "IT03927518461",
        "invoice_number": "FM26-2208",
        "invoice_date": "2026-03-06",
        "po_references": ["PUR-4112"],
        "total_amount": "4533.52",
        "lines": [
            {"description": "Stainless steel milk jug, 600 ml", "quantity": "24", "unit_price": "17.50"}
        ],
    }
    invoice = ExtractedInvoice(**data)
    assert invoice.total_amount == Decimal("4533.52")
    assert invoice.lines[0].quantity == Decimal("24")


def test_missing_fields_are_none():
    invoice = ExtractedInvoice()
    assert invoice.invoice_number is None
    assert invoice.lines == []
