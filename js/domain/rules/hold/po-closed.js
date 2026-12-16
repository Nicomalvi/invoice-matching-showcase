import { reason } from '../reason.js';

export default {
  id: 'po-closed',
  stage: 'hold',
  title: 'The PO is still open',
  check({ purchaseOrders }) {
    return purchaseOrders
      .filter((po) => po.status === 'closed')
      .map((po) => reason('PO_CLOSED', `${po.po_number} is closed in procurement; confirm the invoice is still due.`));
  },
};
