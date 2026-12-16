from datetime import date
from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, Field, field_validator

class ExtractedLine(BaseModel):
    description: str | None = None
    quantity: Decimal | None = None
    unit_price: Decimal | None = None
    line_total: Decimal | None = None
    po_line_reference: int | None = None
    # Item code / SKU, only when printed on the invoice line
    item_code: str | None = None

class ExtractedInvoice(BaseModel):
    supplier_name: str | None = None
    supplier_tax_id: str | None = None
    invoice_number: str | None = None
    invoice_date: date | None = None
    due_date: date | None = None
    po_references: list[str] = []
    currency: str | None = None
    subtotal: Decimal | None = None
    tax_amount: Decimal | None = None
    total_amount: Decimal | None = None
    lines: list[ExtractedLine] = []
    # Fields the model could see but not read with confidence
    unreadable_fields: list[str] = []

class Outcome(str, Enum):
    AUTO_PAY = "auto_pay"
    REJECTED = "rejected"
    HELD = "held_for_review"

class Reason(BaseModel):
    code: str
    message: str

class EvaluationResult(BaseModel):
    outcome: Outcome
    reasons: list[Reason] = []

class ProcessedInvoice(BaseModel):
    """An invoice already processed earlier, used for duplicate detection."""
    invoice: ExtractedInvoice
    status: str  # "auto_pay", "rejected", "held_for_review"... (will grow later)

class RuleParameters(BaseModel):
    """Business parameters stored with each automatic evaluation."""
    price_tolerance: Decimal = Field(default=Decimal("0.03"), ge=0)
    analyst_approval_limit: Decimal = Field(default=Decimal("4000"), ge=0)

    @field_validator("price_tolerance", "analyst_approval_limit")
    @classmethod
    def parameter_must_be_finite(cls, value: Decimal) -> Decimal:
        if not value.is_finite():
            raise ValueError("Rule parameters must be finite numbers")
        return value


class HumanAction(str, Enum):
    APPROVE = "approve"
    REJECT = "reject"
    REQUEST_CREDIT_NOTE = "request_credit_note"
    # Manager only, on an escalated request: send it back to the analyst queue
    RETURN_TO_REVIEW = "return_to_review"


class HumanDecision(BaseModel):
    action: HumanAction
    comment: str = Field(min_length=1, max_length=2000)

    @field_validator("comment")
    @classmethod
    def comment_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("A comment is required")
        return value
