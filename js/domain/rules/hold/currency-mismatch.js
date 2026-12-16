import { reason } from '../reason.js';

export default {
  id: 'currency-mismatch',
  stage: 'hold',
  title: 'The currency is the PO currency',
  check({ invoice, purchaseOrders }) {
    if (!invoice.currency) return [];
    return purchaseOrders
      .filter((po) => invoice.currency.toUpperCase() !== po.currency.toUpperCase())
      .map((po) => reason('CURRENCY_MISMATCH', `Invoice currency ${invoice.currency} differs from ${po.po_number} (${po.currency}).`));
  },
};
