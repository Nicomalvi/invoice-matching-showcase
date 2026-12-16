import { reason } from '../reason.js';
import { normalizeTaxId } from '../../normalize.js';

// Suppliers are compared by tax ID, not by name: names are printed in many ways.
export default {
  id: 'supplier-mismatch',
  stage: 'reject',
  title: 'The supplier is the one the PO was issued to',
  check({ invoice, reference, purchaseOrders }) {
    if (invoice.supplier_tax_id == null) return [];
    const taxId = normalizeTaxId(invoice.supplier_tax_id);
    return purchaseOrders
      .map((po) => ({ po, supplier: reference.supplier(po.supplier_id) }))
      .filter(({ supplier }) => normalizeTaxId(supplier.tax_id) !== taxId)
      .map(({ po, supplier }) => reason(
        'SUPPLIER_MISMATCH',
        `Supplier tax ID ${invoice.supplier_tax_id} does not match the supplier of ${po.po_number} (${supplier.legal_name}).`,
      ));
  },
};
