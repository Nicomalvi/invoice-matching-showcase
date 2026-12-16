import { reason } from '../reason.js';

export default {
  id: 'po-not-found',
  stage: 'reject',
  title: 'Every referenced purchase order exists',
  check({ invoice, reference }) {
    return (invoice.po_references ?? [])
      .filter((number) => !reference.findPurchaseOrder(number))
      .map((number) => reason('PO_NOT_FOUND', `Purchase order ${number} does not exist.`));
  },
};
