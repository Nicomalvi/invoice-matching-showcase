import { reason } from '../reason.js';

// A hold, not a rejection: the supplier may have delivered before being deactivated,
// and the money may still be owed.
export default {
  id: 'supplier-inactive',
  stage: 'hold',
  title: 'The supplier is active',
  check({ reference, purchaseOrders }) {
    const supplierIds = [...new Set(purchaseOrders.map((po) => po.supplier_id))].sort();
    return supplierIds
      .map((id) => reference.supplier(id))
      .filter((supplier) => supplier.status !== 'active')
      .map((supplier) => reason('SUPPLIER_INACTIVE', `Supplier ${supplier.legal_name} is marked as ${supplier.status}.`));
  },
};
