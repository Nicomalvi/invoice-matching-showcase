import { reason } from '../reason.js';

// ISO dates ("2026-07-02") compare correctly as text.
export default {
  id: 'invoice-before-po',
  stage: 'reject',
  title: 'The invoice is not dated before the PO',
  check({ invoice, purchaseOrders }) {
    if (!invoice.invoice_date) return [];
    return purchaseOrders
      .filter((po) => invoice.invoice_date < po.po_date)
      .map((po) => reason(
        'INVOICE_BEFORE_PO',
        `Invoice date ${invoice.invoice_date} is earlier than the date of ${po.po_number} (${po.po_date}).`,
      ));
  },
};
