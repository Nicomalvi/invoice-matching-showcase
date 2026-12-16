// Everything a rule needs to look at, computed once per evaluation.
// Rules only read from the context; they never change it.

import { matchLine } from './line-matcher.js';

export function buildContext({ invoice, reference, previousInvoices = [], parameters }) {
  // The referenced POs that exist, without repeats
  const purchaseOrders = [];
  for (const number of invoice.po_references ?? []) {
    const po = reference.findPurchaseOrder(number);
    if (po && !purchaseOrders.includes(po)) purchaseOrders.push(po);
  }

  // Each invoice line with its position (1, 2, ...) and the PO line it matches, if any
  const lines = (invoice.lines ?? []).map((line, index) => ({
    line,
    number: index + 1,
    match: purchaseOrders.length ? matchLine(line, purchaseOrders) : null,
  }));

  return {
    invoice,
    reference,
    previousInvoices, // [{ invoice, status }] processed before this one
    parameters,       // { price_tolerance, analyst_approval_limit }
    purchaseOrders,
    lines,
    unreadable: new Set(invoice.unreadable_fields ?? []),
  };
}
