import { reason } from '../reason.js';
import { toNumber } from '../../money.js';
import { approvedQuantity } from '../../quantities.js';

// Available = received (sum of GRNs) - already approved on earlier invoices.
// Lines invoicing the same PO line are added up first.
export default {
  id: 'quantity-available',
  stage: 'hold',
  title: 'Quantities are covered by goods received',
  check({ lines, reference, previousInvoices }) {
    const invoiced = new Map(); // "PUR-4112#1" -> { po, poLine, quantity }
    for (const { line, match } of lines) {
      const quantity = toNumber(line.quantity);
      if (!match || quantity === null) continue;
      const key = `${match.po.po_number}#${match.poLine.line_number}`;
      const entry = invoiced.get(key) ?? { po: match.po, poLine: match.poLine, quantity: 0 };
      entry.quantity += quantity;
      invoiced.set(key, entry);
    }

    const reasons = [];
    for (const { po, poLine, quantity } of invoiced.values()) {
      const received = reference.receivedQuantity(po.po_number, poLine.line_number);
      const already = approvedQuantity(po, poLine, previousInvoices, reference);
      const available = received - already;
      if (quantity > available) {
        reasons.push(reason('QUANTITY_EXCEEDS_AVAILABLE',
          `${po.po_number} line ${poLine.line_number} (${poLine.description}): invoiced ${quantity}, `
          + `but only ${available} available (received ${received}, already approved ${already}).`));
      }
    }
    return reasons;
  },
};
