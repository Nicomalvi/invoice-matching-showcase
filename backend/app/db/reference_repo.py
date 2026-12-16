import json
from collections import defaultdict
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.tables import GRNLineRow, GRNRow, InvoiceRow, POLineRow, PurchaseOrderRow, SupplierRow
from app.domain.reference import (
    GoodsReceivedNote,
    GRNLine,
    POLine,
    PurchaseOrder,
    ReferenceData,
    Supplier,
    load_reference_data,
)


def save_reference_data(session: Session, ref: ReferenceData) -> None:
    """Upsert the reference data. Running it twice leaves the same rows (merge = insert or update)."""
    for supplier in ref.suppliers.values():
        session.merge(SupplierRow(**supplier.model_dump()))
    for po in ref.purchase_orders.values():
        session.merge(PurchaseOrderRow(
            po_number=po.po_number,
            supplier_id=po.supplier_id,
            po_date=po.po_date,
            currency=po.currency,
            status=po.status,
        ))
        for line in po.lines:
            session.merge(POLineRow(po_number=po.po_number, **line.model_dump()))
    for grn in ref.grns:
        session.merge(GRNRow(
            grn_number=grn.grn_number,
            po_number=grn.po_number,
            received_date=grn.received_date,
        ))
        for line in grn.lines:
            session.merge(GRNLineRow(grn_number=grn.grn_number, **line.model_dump()))
    session.commit()


def ensure_reference_data(session: Session) -> None:
    """Seed the bundled reference set when starting with an empty database."""
    if session.scalar(select(SupplierRow.supplier_id).limit(1)) is None:
        save_reference_data(session, load_reference_data())


def load_reference_from_db(session: Session) -> ReferenceData:
    """Rebuild the same ReferenceData the rule engine already knows, from the database."""
    suppliers = [
        Supplier.model_validate(row, from_attributes=True)
        for row in session.scalars(select(SupplierRow))
    ]

    po_lines = defaultdict(list)
    for row in session.scalars(select(POLineRow).order_by(POLineRow.po_number, POLineRow.line_number)):
        po_lines[row.po_number].append(POLine.model_validate(row, from_attributes=True))
    purchase_orders = [
        PurchaseOrder(
            po_number=row.po_number,
            supplier_id=row.supplier_id,
            po_date=row.po_date,
            currency=row.currency,
            status=row.status,
            lines=po_lines[row.po_number],
        )
        for row in session.scalars(select(PurchaseOrderRow))
    ]

    grn_lines = defaultdict(list)
    for row in session.scalars(select(GRNLineRow).order_by(GRNLineRow.grn_number, GRNLineRow.po_line_number)):
        grn_lines[row.grn_number].append(GRNLine.model_validate(row, from_attributes=True))
    grns = [
        GoodsReceivedNote(
            grn_number=row.grn_number,
            po_number=row.po_number,
            received_date=row.received_date,
            lines=grn_lines[row.grn_number],
        )
        for row in session.scalars(select(GRNRow).order_by(GRNRow.grn_number))
    ]

    return ReferenceData(suppliers, purchase_orders, grns)


# --- Replacing the reference data ---

class ReferenceInUse(Exception):
    """A replacement would delete reference records that existing invoices point to."""


@dataclass
class ReplacementPlan:
    """What a replacement would delete. Everything else in the new data is upserted."""

    suppliers: list[str] = field(default_factory=list)
    purchase_orders: list[str] = field(default_factory=list)
    po_lines: list[tuple[str, int]] = field(default_factory=list)
    grns: list[str] = field(default_factory=list)
    grn_lines: list[tuple[str, int]] = field(default_factory=list)
    # POs whose records would be deleted although an invoice references them
    blocking_pos: list[str] = field(default_factory=list)

    @property
    def deletes_anything(self) -> bool:
        return any([self.suppliers, self.purchase_orders, self.po_lines, self.grns, self.grn_lines])


def po_numbers_used_by_invoices(session: Session) -> set[str]:
    used = set()
    for extracted in session.scalars(select(InvoiceRow.extracted_json).where(InvoiceRow.extracted_json.is_not(None))):
        used.update(number.strip().upper() for number in json.loads(extracted).get("po_references") or [])
    return used


def plan_replacement(session: Session, ref: ReferenceData) -> ReplacementPlan:
    """Compare the database with the new data and list what would disappear."""
    new_po_lines = {(po.po_number, line.line_number) for po in ref.purchase_orders.values() for line in po.lines}
    new_grns = {grn.grn_number: grn for grn in ref.grns}
    new_grn_lines = {(grn.grn_number, line.po_line_number) for grn in ref.grns for line in grn.lines}

    plan = ReplacementPlan(
        suppliers=sorted(s for s in session.scalars(select(SupplierRow.supplier_id)) if s not in ref.suppliers),
        purchase_orders=sorted(p for p in session.scalars(select(PurchaseOrderRow.po_number)) if p not in ref.purchase_orders),
        po_lines=sorted(
            (row.po_number, row.line_number) for row in session.scalars(select(POLineRow))
            if (row.po_number, row.line_number) not in new_po_lines
        ),
        grns=sorted(g for g in session.scalars(select(GRNRow.grn_number)) if g not in new_grns),
        grn_lines=sorted(
            (row.grn_number, row.po_line_number) for row in session.scalars(select(GRNLineRow))
            if (row.grn_number, row.po_line_number) not in new_grn_lines
        ),
    )

    # Which POs lose something: removed POs, POs that lose lines, POs of removed GRNs and GRN lines
    grn_po = {row.grn_number: row.po_number for row in session.scalars(select(GRNRow))}
    touched = set(plan.purchase_orders) | {po for po, _ in plan.po_lines}
    touched |= {grn_po[g] for g in plan.grns} | {grn_po[g] for g, _ in plan.grn_lines}
    # A removed supplier touches every PO it had
    for row in session.scalars(select(PurchaseOrderRow)):
        if row.supplier_id in plan.suppliers:
            touched.add(row.po_number)
    plan.blocking_pos = sorted(touched & po_numbers_used_by_invoices(session))
    return plan


def replace_reference_data(session: Session, ref: ReferenceData) -> ReplacementPlan:
    """Make the reference tables equal to `ref`: delete what is not in it, upsert the rest.
    Refused, with nothing changed, if an existing invoice references a PO that would lose
    records: its evaluations and audit trail must stay explainable."""
    plan = plan_replacement(session, ref)
    if plan.blocking_pos:
        raise ReferenceInUse(
            "Existing invoices reference purchase orders that the new data removes or shortens: "
            + ", ".join(plan.blocking_pos)
        )
    # Children before parents, because of the foreign keys
    for grn_number, line_number in plan.grn_lines:
        session.delete(session.get(GRNLineRow, (grn_number, line_number)))
    for grn_number in plan.grns:
        for row in session.scalars(select(GRNLineRow).where(GRNLineRow.grn_number == grn_number)):
            session.delete(row)
        session.delete(session.get(GRNRow, grn_number))
    for po_number, line_number in plan.po_lines:
        row = session.get(POLineRow, (po_number, line_number))
        if row is not None:
            session.delete(row)
    for po_number in plan.purchase_orders:
        session.delete(session.get(PurchaseOrderRow, po_number))
    for supplier_id in plan.suppliers:
        session.delete(session.get(SupplierRow, supplier_id))
    session.flush()
    save_reference_data(session, ref)  # upserts and commits the whole replacement
    return plan
