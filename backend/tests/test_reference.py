from decimal import Decimal

from app.domain.reference import load_reference_data

ref = load_reference_data()


def test_counts():
    assert len(ref.suppliers) == 6
    assert len(ref.purchase_orders) == 10
    assert len(ref.grns) == 11


def test_received_quantity_sums_multiple_grns():
    # PUR-4112 line 1 arrived in two GRNs: 5 + 3
    assert ref.received_quantity("PUR-4112", 1) == Decimal("8")


def test_received_quantity_partial_delivery():
    # PUR-4142: 18 pallets were ordered and 14 arrived
    assert ref.received_quantity("PUR-4142", 1) == Decimal("14")


def test_received_quantity_is_zero_when_nothing_received():
    assert ref.received_quantity("PUR-9999", 1) == Decimal("0")


def test_inactive_supplier_and_lookup_by_tax_id():
    assert ref.suppliers["V-16"].status == "inactive"
    assert ref.supplier_by_tax_id("IT03927518461").supplier_id == "V-13"
    assert ref.supplier_by_tax_id("does-not-exist") is None


def test_unit_price_keeps_exact_decimal():
    line = ref.purchase_orders["PUR-4107"].lines[0]
    assert line.unit_price == Decimal("38.5")
