import re
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from difflib import SequenceMatcher

from app.domain.models import (
    EvaluationResult,
    ExtractedInvoice,
    Outcome,
    ProcessedInvoice,
    Reason,
    RuleParameters,
)
from app.domain.reference import POLine, PurchaseOrder, ReferenceData

# Statuses whose invoiced quantity counts as already approved for payment
APPROVED_STATUSES = {"auto_pay", "approved"}

# The company's base currency: every PO and every supplier in the reference data uses it.
# The analyst approval limit is expressed in it.
BASE_CURRENCY = "EUR"

# Rounding allowed when checking that the amounts on the invoice add up
AMOUNT_TOLERANCE = Decimal("0.01")
CENT = Decimal("0.01")

# Header fields that must be readable for an invoice to be evaluated
KEY_FIELDS = ("supplier_tax_id", "invoice_number", "invoice_date", "currency")


def normalize_invoice_number(value: str) -> str:
    """Lowercase and drop whitespace and separators (- / . _).
    Leading zeros are kept on purpose: "0631" and "631" may be different numbers."""
    return re.sub(r"[\s\-/._]", "", value).lower()


def normalize_tax_id(value: str) -> str:
    """Uppercase and drop whitespace, hyphens and dots, so formatting differences don't matter."""
    return re.sub(r"[\s\-.]", "", value).upper()


def normalize_description(value: str) -> str:
    """Lowercase and collapse whitespace, so "Milk  Jug" matches "milk jug"."""
    return " ".join(value.lower().split())


def same_currency(a: str | None, b: str | None) -> bool:
    """False only when both currencies are known and different."""
    return a is None or b is None or a.strip().upper() == b.strip().upper()


def find_po(ref: ReferenceData, po_number: str) -> PurchaseOrder | None:
    return ref.purchase_orders.get(po_number.strip().upper())


def check_rejections(
    invoice: ExtractedInvoice,
    ref: ReferenceData,
    previous_invoices: list[ProcessedInvoice],
) -> list[Reason]:
    """Return every rejection reason that applies. An empty list means no rejection."""
    reasons: list[Reason] = []

    # 1. The invoice must reference at least one PO (unless the reference was unreadable,
    # in which case it is held instead of rejected)
    if not invoice.po_references and "po_references" not in invoice.unreadable_fields:
        reasons.append(Reason(
            code="NO_PO_REFERENCE",
            message="The invoice does not reference any purchase order.",
        ))

    for po_number in invoice.po_references:
        # 2. The referenced PO must exist
        po = find_po(ref, po_number)
        if po is None:
            reasons.append(Reason(
                code="PO_NOT_FOUND",
                message=f"Purchase order {po_number} does not exist.",
            ))
            continue  # the checks below need the PO

        # 3. The invoice supplier must be the supplier of the PO (compared by tax ID)
        if invoice.supplier_tax_id is not None:
            po_supplier = ref.suppliers[po.supplier_id]
            if normalize_tax_id(invoice.supplier_tax_id) != normalize_tax_id(po_supplier.tax_id):
                reasons.append(Reason(
                    code="SUPPLIER_MISMATCH",
                    message=(
                        f"Supplier tax ID {invoice.supplier_tax_id} does not match "
                        f"the supplier of {po.po_number} ({po_supplier.legal_name})."
                    ),
                ))

        # 4. The invoice cannot be dated before the PO
        if invoice.invoice_date is not None and invoice.invoice_date < po.po_date:
            reasons.append(Reason(
                code="INVOICE_BEFORE_PO",
                message=(
                    f"Invoice date {invoice.invoice_date} is earlier than "
                    f"the date of {po.po_number} ({po.po_date})."
                ),
            ))

    # 5. Duplicate: same supplier and same normalized invoice number as one already processed.
    # A previous invoice that was rejected does not count.
    if invoice.invoice_number is not None and invoice.supplier_tax_id is not None:
        number = normalize_invoice_number(invoice.invoice_number)
        tax_id = normalize_tax_id(invoice.supplier_tax_id)
        for previous in previous_invoices:
            if previous.status == "rejected":
                continue
            prev = previous.invoice
            if prev.invoice_number is None or prev.supplier_tax_id is None:
                continue
            if (
                normalize_tax_id(prev.supplier_tax_id) == tax_id
                and normalize_invoice_number(prev.invoice_number) == number
            ):
                reasons.append(Reason(
                    code="DUPLICATE_INVOICE",
                    message=f"Invoice {invoice.invoice_number} was already processed for this supplier.",
                ))
                break

    return reasons


def loose_description(value: str) -> str:
    """Stronger normalization for the fallback comparison: punctuation becomes a space and
    a number is glued to its unit, so "Oat drink, 1L" and "oat drink 1 l" are equal."""
    text = re.sub(r"[^a-z0-9]+", " ", value.lower())
    text = re.sub(r"(\d) (?=[a-z])", r"\1", text)
    return " ".join(text.split())


def normalize_item_code(value: str) -> str:
    """Uppercase and drop whitespace and hyphens: "grd-64 ct" matches "GRD-64-CT"."""
    return re.sub(r"[\s\-]", "", value).upper()


# Line matching. A fuzzy match needs this similarity and must beat the
# second-best candidate by this margin; even then the invoice is held for a person to confirm.
FUZZY_MIN_SIMILARITY = 0.85
FUZZY_MIN_MARGIN = 0.05


@dataclass(frozen=True)
class LineMatch:
    po: PurchaseOrder
    po_line: POLine
    # "po_line_reference" | "item_code" | "description" (certain) or "fuzzy" (needs a person)
    method: str
    similarity: float = 1.0

    @property
    def key(self) -> tuple[str, int]:
        return (self.po.po_number, self.po_line.line_number)


def _only(candidates: list[tuple[PurchaseOrder, POLine]]) -> tuple[PurchaseOrder, POLine] | None:
    return candidates[0] if len(candidates) == 1 else None


def match_line(line, pos: list[PurchaseOrder]) -> LineMatch | None:
    """Find the PO line an invoice line refers to. Strongest evidence first:
      1. the PO line number printed on the invoice,
      2. the item code printed on the invoice,
      3. the description, equal after normalization,
      4. the description, merely similar -> method "fuzzy", which the caller must hold.
    Returns None when nothing matches, when a step finds several candidates, or when the
    printed number/code points to one PO line but the description names a different one."""
    all_lines = [(po, po_line) for po in pos for po_line in po.lines]

    # What the description says, used to cross-check steps 1 and 2 and as step 3
    by_description: list[tuple[PurchaseOrder, POLine]] = []
    if line.description is not None:
        wanted = normalize_description(line.description)
        by_description = [c for c in all_lines if normalize_description(c[1].description) == wanted]
        if not by_description:
            loose = loose_description(line.description)
            by_description = [c for c in all_lines if loose_description(c[1].description) == loose]
    described = _only(by_description)

    def confirmed(candidate, method: str) -> LineMatch | None:
        # A printed number or code that contradicts a clear description is not trusted
        if described is not None and described != candidate:
            return None
        return LineMatch(candidate[0], candidate[1], method)

    # 1. PO line number printed on the invoice
    if line.po_line_reference is not None:
        found = _only([c for c in all_lines if c[1].line_number == line.po_line_reference])
        if found is not None:
            return confirmed(found, "po_line_reference")

    # 2. Item code printed on the invoice
    if line.item_code:
        code = normalize_item_code(line.item_code)
        found = _only([c for c in all_lines if normalize_item_code(c[1].item_code) == code])
        if found is not None:
            return confirmed(found, "item_code")

    # 3. Same description. Several equal descriptions is ambiguous: no guessing.
    if by_description:
        return LineMatch(described[0], described[1], "description") if described else None

    # 4. Similar description: proposed, never trusted on its own
    if line.description is None or not all_lines:
        return None
    loose = loose_description(line.description)
    scored = sorted(
        (
            (SequenceMatcher(None, loose, loose_description(po_line.description)).ratio(), po, po_line)
            for po, po_line in all_lines
        ),
        key=lambda item: item[0],
        reverse=True,
    )
    best, po, po_line = scored[0]
    runner_up = scored[1][0] if len(scored) > 1 else 0.0
    if best >= FUZZY_MIN_SIMILARITY and best - runner_up >= FUZZY_MIN_MARGIN:
        return LineMatch(po, po_line, "fuzzy", round(best, 2))
    return None


def approved_quantity(
    po: PurchaseOrder,
    po_line: POLine,
    previous_invoices: list[ProcessedInvoice],
    ref: ReferenceData,
) -> Decimal:
    """Quantity of a PO line already invoiced on earlier invoices approved for payment.
    Earlier lines are matched with the same match_line as new ones, so a line approved
    through its printed PO line number or item code is counted too."""
    total = Decimal("0")
    for previous in previous_invoices:
        if previous.status not in APPROVED_STATUSES:
            continue
        previous_pos = [p for p in (find_po(ref, n) for n in previous.invoice.po_references) if p]
        if po.po_number not in {p.po_number for p in previous_pos}:
            continue
        for line in previous.invoice.lines:
            if line.quantity is None:
                continue
            found = match_line(line, previous_pos)
            # A fuzzy match on an approved invoice was confirmed by the person who approved it
            if found is not None and found.key == (po.po_number, po_line.line_number):
                total += line.quantity
    return total


def check_amounts(invoice: ExtractedInvoice) -> list[Reason]:
    """The printed amounts must be consistent with each other. A difference
    usually means the model misread a digit, so a person should look before paying.
    Each check runs only when all the values it needs were read."""
    reasons: list[Reason] = []
    for index, line in enumerate(invoice.lines, start=1):
        if line.quantity is None or line.unit_price is None or line.line_total is None:
            continue
        expected = (line.quantity * line.unit_price).quantize(CENT, rounding=ROUND_HALF_UP)
        if abs(expected - line.line_total) > AMOUNT_TOLERANCE:
            reasons.append(Reason(
                code="AMOUNTS_DO_NOT_ADD_UP",
                message=(
                    f"Line {index}: {line.quantity} x {line.unit_price} = {expected}, "
                    f"but the line total reads {line.line_total}."
                ),
            ))

    line_totals = [line.line_total for line in invoice.lines]
    if invoice.lines and invoice.subtotal is not None and all(t is not None for t in line_totals):
        lines_sum = sum(line_totals, Decimal("0"))
        # one cent of rounding per line is accepted
        if abs(lines_sum - invoice.subtotal) > AMOUNT_TOLERANCE * len(line_totals):
            reasons.append(Reason(
                code="AMOUNTS_DO_NOT_ADD_UP",
                message=f"The lines add up to {lines_sum}, but the subtotal reads {invoice.subtotal}.",
            ))

    if None not in (invoice.subtotal, invoice.tax_amount, invoice.total_amount):
        expected_total = invoice.subtotal + invoice.tax_amount
        if abs(expected_total - invoice.total_amount) > AMOUNT_TOLERANCE:
            reasons.append(Reason(
                code="AMOUNTS_DO_NOT_ADD_UP",
                message=(
                    f"Subtotal {invoice.subtotal} + tax {invoice.tax_amount} = {expected_total}, "
                    f"but the total reads {invoice.total_amount}."
                ),
            ))
    return reasons


def check_holds(
    invoice: ExtractedInvoice,
    ref: ReferenceData,
    previous_invoices: list[ProcessedInvoice],
    params: RuleParameters,
) -> list[Reason]:
    """Return every reason to hold the invoice for review. Assumes it was not rejected,
    so every referenced PO exists."""
    reasons: list[Reason] = []

    # 1. Key fields the model could not read: never guess, send to a person
    for field in KEY_FIELDS:
        if getattr(invoice, field) is None:
            reasons.append(Reason(
                code="MISSING_FIELD",
                message=f"Could not read '{field}' from the document.",
            ))

    # An unreadable PO reference is a reason to hold, not to reject
    if "po_references" in invoice.unreadable_fields:
        reasons.append(Reason(
            code="UNREADABLE_FIELD",
            message="The purchase order number could not be read from the document.",
        ))

    pos = {find_po(ref, n).po_number: find_po(ref, n) for n in invoice.po_references}
    pos = list(pos.values())  # deduplicated by PO number

    # 2. Inactive supplier
    for supplier_id in sorted({po.supplier_id for po in pos}):
        supplier = ref.suppliers[supplier_id]
        if supplier.status != "active":
            reasons.append(Reason(
                code="SUPPLIER_INACTIVE",
                message=f"Supplier {supplier.legal_name} is marked as {supplier.status}.",
            ))

    # 3. Currency must match the PO
    if invoice.currency is not None:
        for po in pos:
            if invoice.currency.upper() != po.currency.upper():
                reasons.append(Reason(
                    code="CURRENCY_MISMATCH",
                    message=f"Invoice currency {invoice.currency} differs from {po.po_number} ({po.currency}).",
                ))

    # 3b. A PO that procurement has closed is not expected to receive invoices
    for po in pos:
        if po.status == "closed":
            reasons.append(Reason(
                code="PO_CLOSED",
                message=f"{po.po_number} is closed in procurement; confirm the invoice is still due.",
            ))

    # 3c. The amounts printed on the invoice must add up
    reasons.extend(check_amounts(invoice))

    if not pos:
        # No PO to match the lines against; the reasons above already explain why
        return reasons

    # 4. Line by line: match to the PO, check price, accumulate quantities
    if not invoice.lines:
        reasons.append(Reason(code="NO_LINES", message="The invoice has no readable lines."))

    invoiced_qty: dict[tuple[str, int], Decimal] = {}
    matched: dict[tuple[str, int], tuple[PurchaseOrder, POLine]] = {}

    for index, line in enumerate(invoice.lines, start=1):
        found = match_line(line, pos)
        if found is None:
            label = f" ('{line.description}')" if line.description else ""
            reasons.append(Reason(
                code="LINE_UNMATCHED",
                message=f"Line {index}{label}: could not be matched to a single PO line.",
            ))
            continue
        po, po_line = found.po, found.po_line
        if found.method == "fuzzy":
            # Price and quantity are still checked against the proposed line, so the
            # analyst sees every problem at once
            reasons.append(Reason(
                code="LINE_MATCH_UNCERTAIN",
                message=(
                    f"Line {index} ('{line.description}') looks like {po.po_number} line "
                    f"{po_line.line_number} ('{po_line.description}'), {found.similarity:.0%} similar. "
                    f"Confirm it by setting the PO line on the invoice line."
                ),
            ))

        if line.unit_price is None:
            reasons.append(Reason(
                code="MISSING_FIELD",
                message=f"Line {index}: could not read the unit price.",
            ))
        else:
            deviation = abs(line.unit_price - po_line.unit_price) / po_line.unit_price
            if deviation > params.price_tolerance:
                pct = (line.unit_price - po_line.unit_price) / po_line.unit_price * 100
                reasons.append(Reason(
                    code="PRICE_OUT_OF_TOLERANCE",
                    message=(
                        f"Line {index}: unit price {line.unit_price} vs PO {po_line.unit_price} "
                        f"({pct:+.2f}%), tolerance is ±{(params.price_tolerance * 100).normalize():f}%."
                    ),
                ))

        if line.quantity is None:
            reasons.append(Reason(
                code="MISSING_FIELD",
                message=f"Line {index}: could not read the quantity.",
            ))
        else:
            key = (po.po_number, po_line.line_number)
            matched[key] = (po, po_line)
            invoiced_qty[key] = invoiced_qty.get(key, Decimal("0")) + line.quantity

    # 5. Quantity: cannot exceed what was received minus what was already approved
    for key, quantity in invoiced_qty.items():
        po, po_line = matched[key]
        received = ref.received_quantity(po.po_number, po_line.line_number)
        already = approved_quantity(po, po_line, previous_invoices, ref)
        available = received - already
        if quantity > available:
            reasons.append(Reason(
                code="QUANTITY_EXCEEDS_AVAILABLE",
                message=(
                    f"{po.po_number} line {po_line.line_number} ({po_line.description}): "
                    f"invoiced {quantity}, but only {available} available "
                    f"(received {received}, already approved {already})."
                ),
            ))

    # 6. Same supplier, date, total and currency as an earlier invoice, but a different
    # number. An unknown currency on either side counts as the same.
    if (
        invoice.supplier_tax_id is not None
        and invoice.invoice_number is not None
        and invoice.invoice_date is not None
        and invoice.total_amount is not None
    ):
        tax_id = normalize_tax_id(invoice.supplier_tax_id)
        number = normalize_invoice_number(invoice.invoice_number)
        for previous in previous_invoices:
            if previous.status == "rejected":
                continue
            prev = previous.invoice
            if prev.supplier_tax_id is None or prev.invoice_number is None:
                continue
            if (
                normalize_tax_id(prev.supplier_tax_id) == tax_id
                and normalize_invoice_number(prev.invoice_number) != number
                and prev.invoice_date == invoice.invoice_date
                and prev.total_amount == invoice.total_amount
                and same_currency(prev.currency, invoice.currency)
            ):
                reasons.append(Reason(
                    code="SAME_AMOUNT_AND_DATE",
                    message=(
                        f"Same date and total as invoice {prev.invoice_number}, "
                        f"but a different invoice number."
                    ),
                ))
                break

    return reasons


def evaluate(
    invoice: ExtractedInvoice,
    ref: ReferenceData,
    previous_invoices: list[ProcessedInvoice] | None = None,
    params: RuleParameters | None = None,
) -> EvaluationResult:
    """Precedence: any rejection reason -> Rejected; else any hold reason -> Held; else Auto-Pay."""
    previous_invoices = previous_invoices or []
    params = params or RuleParameters()

    rejections = check_rejections(invoice, ref, previous_invoices)
    if rejections:
        return EvaluationResult(outcome=Outcome.REJECTED, reasons=rejections)

    holds = check_holds(invoice, ref, previous_invoices, params)
    if holds:
        return EvaluationResult(outcome=Outcome.HELD, reasons=holds)

    return EvaluationResult(outcome=Outcome.AUTO_PAY)
