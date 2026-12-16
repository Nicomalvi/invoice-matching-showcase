"""Plain-language texts for the intake user.

The rule engine's messages are written for AP staff ("PUR-4112 line 1 ... +4.00%").
An intake user needs to know what happens to the invoice and why, in words an accounts
clerk would use. Every reason code of the engine has a sentence here.
"""
from app.domain.models import Reason

STATUS_TEXT = {
    "received": "Received. The document is being read.",
    "extraction_failed": (
        "We could not read this document. Upload it again or a clearer copy; "
        "if it keeps failing, contact Accounts Payable."
    ),
    "not_invoice": "This document is not an invoice (for example a quotation), so it was not processed for payment.",
    "auto_pay": "Approved for payment: it matches the purchase order and the goods received.",
    "rejected": "Rejected: this invoice will not be paid.",
    "held_for_review": "On hold: an Accounts Payable analyst will review it before it can be paid.",
    "pending_manager_approval": "Waiting for approval by the Accounts Payable manager.",
    "approved": "Approved for payment by Accounts Payable.",
    "credit_note_requested": "Accounts Payable has asked the supplier for a credit note.",
}

REASON_TEXT = {
    "NO_PO_REFERENCE": "The invoice does not quote a purchase order number. The supplier must reissue it with the PO number.",
    "PO_NOT_FOUND": "The purchase order number on the invoice does not exist in our records.",
    "SUPPLIER_MISMATCH": "The supplier on the invoice is not the supplier the purchase order was issued to.",
    "DUPLICATE_INVOICE": "This invoice was already received. It will not be paid twice.",
    "INVOICE_BEFORE_PO": "The invoice is dated before the purchase order was issued.",
    "QUANTITY_EXCEEDS_AVAILABLE": "The invoice charges for more units than we have received so far.",
    "PRICE_OUT_OF_TOLERANCE": "A price on the invoice is different from the price agreed on the purchase order.",
    "LINE_UNMATCHED": "An item on the invoice could not be found on the purchase order.",
    "LINE_MATCH_UNCERTAIN": "An item on the invoice is described differently from the purchase order and must be confirmed.",
    "MISSING_FIELD": "Some information on the invoice could not be read clearly.",
    "UNREADABLE_FIELD": "The purchase order number on the invoice could not be read clearly.",
    "NO_LINES": "No items could be read on the invoice.",
    "CURRENCY_MISMATCH": "The invoice is in a different currency from the purchase order.",
    "SUPPLIER_INACTIVE": "The supplier is no longer active in our records.",
    "SAME_AMOUNT_AND_DATE": "Another invoice from this supplier has the same date and amount; it is being checked for duplication.",
    "PO_CLOSED": "The purchase order is already closed.",
    "AMOUNTS_DO_NOT_ADD_UP": "The amounts on the invoice do not add up.",
}


def status_text(status: str) -> str:
    return STATUS_TEXT.get(status, status.replace("_", " ").capitalize() + ".")


def explain(reasons: list[Reason]) -> list[str]:
    """One sentence per kind of problem, in the order found; repeats are dropped."""
    sentences: list[str] = []
    for reason in reasons:
        sentence = REASON_TEXT.get(reason.code, reason.message)
        if sentence not in sentences:
            sentences.append(sentence)
    return sentences
