import { reason } from '../reason.js';

// A blurred PO number is not the same as no PO: that case is held, not rejected (see hold/unreadable-po.js).
export default {
  id: 'no-po-reference',
  stage: 'reject',
  title: 'The invoice quotes a purchase order',
  check({ invoice, unreadable }) {
    const hasPo = (invoice.po_references ?? []).length > 0;
    if (hasPo || unreadable.has('po_references')) return [];
    return [reason('NO_PO_REFERENCE', 'The invoice does not reference any purchase order.')];
  },
};
