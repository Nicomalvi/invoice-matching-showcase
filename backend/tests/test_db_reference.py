import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import tables
from app.db.reference_repo import ensure_reference_data, load_reference_from_db, save_reference_data
from app.domain.engine import evaluate
from app.domain.models import ExtractedInvoice, Outcome
from app.domain.reference import load_reference_data

json_ref = load_reference_data()


@pytest.fixture
def session(db_engine):
    with Session(db_engine) as s:
        yield s


def count(session, table) -> int:
    return session.scalar(select(func.count()).select_from(table))


def test_saving_twice_does_not_duplicate_rows(session):
    save_reference_data(session, json_ref)
    save_reference_data(session, json_ref)
    assert count(session, tables.SupplierRow) == 6
    assert count(session, tables.PurchaseOrderRow) == 10
    assert count(session, tables.POLineRow) == 14
    assert count(session, tables.GRNRow) == 11
    assert count(session, tables.GRNLineRow) == 15


def test_ensure_reference_data_seeds_an_empty_database_once(session):
    ensure_reference_data(session)
    assert count(session, tables.SupplierRow) == 6

    supplier = session.get(tables.SupplierRow, "V-11")
    supplier.legal_name = "Updated locally"
    session.commit()

    ensure_reference_data(session)
    assert session.get(tables.SupplierRow, "V-11").legal_name == "Updated locally"


def test_round_trip_keeps_the_data(session):
    save_reference_data(session, json_ref)
    db_ref = load_reference_from_db(session)
    assert len(db_ref.suppliers) == 6
    assert db_ref.suppliers["V-16"].status == "inactive"
    assert db_ref.purchase_orders["PUR-4136"].lines[1].unit_price == json_ref.purchase_orders["PUR-4136"].lines[1].unit_price
    assert db_ref.received_quantity("PUR-4112", 1) == json_ref.received_quantity("PUR-4112", 1)


def test_engine_gives_the_same_verdict_with_database_data(session):
    save_reference_data(session, json_ref)
    db_ref = load_reference_from_db(session)
    invoice = ExtractedInvoice(
        supplier_tax_id="IT03927518461",
        invoice_number="FM26-2208",
        invoice_date="2026-03-06",
        currency="EUR",
        po_references=["PUR-4112"],
        lines=[
            {"description": "Countertop burr grinder, 64 mm", "quantity": "8", "unit_price": "412.00"},
            {"description": "Stainless steel milk jug, 600 ml", "quantity": "24", "unit_price": "17.50"},
        ],
    )
    assert evaluate(invoice, db_ref).outcome == Outcome.AUTO_PAY
