"""Replacing the reference data with --replace."""
import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import tables
from app.db.invoice_repo import create_invoice
from app.db.reference_repo import (
    ReferenceInUse,
    load_reference_from_db,
    plan_replacement,
    replace_reference_data,
    save_reference_data,
)
from app.domain.models import ExtractedInvoice
from app.domain.reference import ReferenceData, load_reference_data

full = load_reference_data()


@pytest.fixture
def session(db_engine):
    with Session(db_engine) as s:
        save_reference_data(s, full)
        yield s


def without_po(po_number: str) -> ReferenceData:
    """The bundled data minus one PO and its GRNs."""
    return ReferenceData(
        list(full.suppliers.values()),
        [po for po in full.purchase_orders.values() if po.po_number != po_number],
        [grn for grn in full.grns if grn.po_number != po_number],
    )


def with_first_line_only(po_number: str) -> ReferenceData:
    pos = [
        po.model_copy(update={"lines": po.lines[:1]}) if po.po_number == po_number else po
        for po in full.purchase_orders.values()
    ]
    grns = [
        grn.model_copy(update={"lines": [l for l in grn.lines if l.po_line_number == 1]})
        if grn.po_number == po_number else grn
        for grn in full.grns
    ]
    return ReferenceData(list(full.suppliers.values()), pos, grns)


def invoice_referencing(session, po_number: str) -> None:
    create_invoice(session, "a.pdf", "invoice", ExtractedInvoice(po_references=[po_number.lower()]), "held_for_review")
    session.commit()


def count(session, table) -> int:
    return session.scalar(select(func.count()).select_from(table))


def test_same_data_deletes_nothing(session):
    plan = replace_reference_data(session, full)
    assert not plan.deletes_anything
    assert count(session, tables.PurchaseOrderRow) == 10


def test_records_missing_from_the_new_data_are_deleted(session):
    plan = replace_reference_data(session, without_po("PUR-4112"))
    assert plan.purchase_orders == ["PUR-4112"]
    assert plan.grns == ["REC-7209", "REC-7216"]
    ref = load_reference_from_db(session)
    assert "PUR-4112" not in ref.purchase_orders
    assert ref.received_quantity("PUR-4112", 1) == 0
    assert count(session, tables.PurchaseOrderRow) == 9


def test_a_shortened_po_loses_its_extra_lines(session):
    replace_reference_data(session, with_first_line_only("PUR-4112"))
    ref = load_reference_from_db(session)
    assert [line.line_number for line in ref.purchase_orders["PUR-4112"].lines] == [1]
    assert ref.received_quantity("PUR-4112", 2) == 0


def test_replacement_is_refused_when_an_invoice_uses_the_po(session):
    invoice_referencing(session, "PUR-4112")
    with pytest.raises(ReferenceInUse, match="PUR-4112"):
        replace_reference_data(session, with_first_line_only("PUR-4112"))
    session.rollback()
    assert len(load_reference_from_db(session).purchase_orders["PUR-4112"].lines) == 2


def test_other_pos_can_still_be_replaced_while_one_is_in_use(session):
    invoice_referencing(session, "PUR-4107")
    plan = replace_reference_data(session, without_po("PUR-4112"))
    assert plan.blocking_pos == []
    assert "PUR-4112" not in load_reference_from_db(session).purchase_orders


def test_plan_reports_what_would_block(session):
    invoice_referencing(session, "PUR-4112")
    plan = plan_replacement(session, without_po("PUR-4112"))
    assert plan.blocking_pos == ["PUR-4112"]
    assert count(session, tables.PurchaseOrderRow) == 10  # a plan changes nothing
