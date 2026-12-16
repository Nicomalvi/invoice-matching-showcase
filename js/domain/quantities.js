// Quantity bookkeeping for one PO line: how much was already invoiced and approved for payment.
// Only approved invoices count: a held invoice may never be paid, so it should not block others.

import { matchLine } from './line-matcher.js';
import { toNumber } from './money.js';

export const APPROVED_STATUSES = new Set(['auto_pay', 'approved']);

export function approvedQuantity(po, poLine, previousInvoices, reference) {
  let total = 0;
  for (const previous of previousInvoices) {
    if (!APPROVED_STATUSES.has(previous.status)) continue;
    const previousPos = (previous.invoice.po_references ?? [])
      .map((number) => reference.findPurchaseOrder(number))
      .filter(Boolean);
    if (!previousPos.some((p) => p.po_number === po.po_number)) continue;

    for (const line of previous.invoice.lines ?? []) {
      const quantity = toNumber(line.quantity);
      if (quantity === null) continue;
      const found = matchLine(line, previousPos);
      if (found && found.po.po_number === po.po_number && found.poLine.line_number === poLine.line_number) {
        total += quantity;
      }
    }
  }
  return total;
}
