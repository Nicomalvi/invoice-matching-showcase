from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, LargeBinary, Text, event
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base, DecimalString

class SupplierRow(Base):
    __tablename__ = "suppliers"

    supplier_id: Mapped[str] = mapped_column(primary_key=True)
    legal_name: Mapped[str]
    tax_id: Mapped[str]
    default_currency: Mapped[str]
    status: Mapped[str]
    address: Mapped[str]


class PurchaseOrderRow(Base):
    __tablename__ = "purchase_orders"

    po_number: Mapped[str] = mapped_column(primary_key=True)
    supplier_id: Mapped[str] = mapped_column(ForeignKey("suppliers.supplier_id"))
    po_date: Mapped[date] = mapped_column(Date)
    currency: Mapped[str]
    status: Mapped[str]


class POLineRow(Base):
    __tablename__ = "po_lines"

    po_number: Mapped[str] = mapped_column(ForeignKey("purchase_orders.po_number"), primary_key=True)
    line_number: Mapped[int] = mapped_column(primary_key=True)
    item_code: Mapped[str]
    description: Mapped[str]
    quantity_ordered: Mapped[Decimal] = mapped_column(DecimalString)
    unit_price: Mapped[Decimal] = mapped_column(DecimalString)


class GRNRow(Base):
    __tablename__ = "goods_received_notes"

    grn_number: Mapped[str] = mapped_column(primary_key=True)
    po_number: Mapped[str] = mapped_column(ForeignKey("purchase_orders.po_number"))
    received_date: Mapped[date] = mapped_column(Date)


class GRNLineRow(Base):
    __tablename__ = "grn_lines"

    grn_number: Mapped[str] = mapped_column(ForeignKey("goods_received_notes.grn_number"), primary_key=True)
    po_line_number: Mapped[int] = mapped_column(primary_key=True)
    quantity_received: Mapped[Decimal] = mapped_column(DecimalString)

def _now() -> datetime:
    return datetime.now(timezone.utc)


class InvoiceRow(Base):
    __tablename__ = "invoices"

    id: Mapped[int] = mapped_column(primary_key=True)
    file_name: Mapped[str]
    document_type: Mapped[str | None]
    # Includes automatic outcomes and final/pending human decisions.
    status: Mapped[str]
    invoice_number: Mapped[str | None]  # copied out of the JSON to make lists and searches easy
    supplier_tax_id: Mapped[str | None]
    extracted_json: Mapped[str | None] = mapped_column(Text)  # an ExtractedInvoice as JSON
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class EvaluationRow(Base):
    """Snapshot of one automatic evaluation. Never rewritten: a new evaluation is a new row."""

    __tablename__ = "evaluations"

    id: Mapped[int] = mapped_column(primary_key=True)
    invoice_id: Mapped[int] = mapped_column(ForeignKey("invoices.id"))
    outcome: Mapped[str]
    reasons_json: Mapped[str] = mapped_column(Text)
    parameters_json: Mapped[str] = mapped_column(Text)  # the rule parameters in force at that moment
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class AuditEventRow(Base):
    """Append-only: who did what, and when."""

    __tablename__ = "audit_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    invoice_id: Mapped[int | None] = mapped_column(ForeignKey("invoices.id"))
    event_type: Mapped[str]
    actor: Mapped[str]
    details_json: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class RuleParametersRow(Base):
    """Append-only history of the current manager-configured rule parameters."""

    __tablename__ = "rule_parameters"

    id: Mapped[int] = mapped_column(primary_key=True)
    price_tolerance: Mapped[Decimal] = mapped_column(DecimalString)
    analyst_approval_limit: Mapped[Decimal] = mapped_column(DecimalString)
    actor: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class DocumentRow(Base):
    """The uploaded file itself, kept in the database so it survives redeploys of a host
    whose disk is temporary. One per invoice, never changed."""

    __tablename__ = "documents"

    invoice_id: Mapped[int] = mapped_column(ForeignKey("invoices.id"), primary_key=True)
    file_name: Mapped[str]
    content_type: Mapped[str]
    content: Mapped[bytes] = mapped_column(LargeBinary)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class ExtractionRunRow(Base):
    """One call to the model for one invoice: the raw reply, token usage or the error.
    Lets an auditor see what the model actually returned. Append-only."""

    __tablename__ = "extraction_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    invoice_id: Mapped[int] = mapped_column(ForeignKey("invoices.id"))
    raw_output: Mapped[str | None] = mapped_column(Text)
    usage_json: Mapped[str | None] = mapped_column(Text)
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


@event.listens_for(AuditEventRow, "before_update")
def _audit_events_cannot_be_updated(mapper, connection, target):
    raise ValueError("Audit events are append-only and cannot be modified.")


@event.listens_for(AuditEventRow, "before_delete")
def _audit_events_cannot_be_deleted(mapper, connection, target):
    raise ValueError("Audit events are append-only and cannot be deleted.")


@event.listens_for(RuleParametersRow, "before_update")
@event.listens_for(RuleParametersRow, "before_delete")
def _rule_parameters_cannot_be_changed(mapper, connection, target):
    raise ValueError("Rule parameter history is append-only.")
