import { reason } from '../reason.js';
import { normalizeInvoiceNumber, normalizeTaxId } from '../../normalize.js';

// Duplicate = same supplier and same invoice number, whatever the amount.
// A rejected invoice does not count, so a corrected one can be sent again.
export default {
  id: 'duplicate-invoice',
  stage: 'reject',
  title: 'The invoice was not processed before',
  check({ invoice, previousInvoices }) {
    if (invoice.invoice_number == null || invoice.supplier_tax_id == null) return [];
    const number = normalizeInvoiceNumber(invoice.invoice_number);
    const taxId = normalizeTaxId(invoice.supplier_tax_id);

    const duplicate = previousInvoices.some(({ invoice: prev, status }) =>
      status !== 'rejected'
      && prev.invoice_number != null && prev.supplier_tax_id != null
      && normalizeTaxId(prev.supplier_tax_id) === taxId
      && normalizeInvoiceNumber(prev.invoice_number) === number);

    return duplicate
      ? [reason('DUPLICATE_INVOICE', `Invoice ${invoice.invoice_number} was already processed for this supplier.`)]
      : [];
  },
};
