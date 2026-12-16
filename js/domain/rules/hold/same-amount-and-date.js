import { reason } from '../reason.js';
import { normalizeInvoiceNumber, normalizeTaxId, sameCurrency } from '../../normalize.js';
import { toNumber } from '../../money.js';

// Same supplier, date and total as an earlier invoice but a different number:
// possibly the same invoice renumbered. A person checks it.
export default {
  id: 'same-amount-and-date',
  stage: 'hold',
  title: 'No other invoice has the same date and total',
  check({ invoice, previousInvoices }) {
    const { supplier_tax_id: taxId, invoice_number: number, invoice_date: date } = invoice;
    const total = toNumber(invoice.total_amount);
    if (taxId == null || number == null || date == null || total === null) return [];

    const match = previousInvoices.find(({ invoice: prev, status }) =>
      status !== 'rejected'
      && prev.supplier_tax_id != null && prev.invoice_number != null
      && normalizeTaxId(prev.supplier_tax_id) === normalizeTaxId(taxId)
      && normalizeInvoiceNumber(prev.invoice_number) !== normalizeInvoiceNumber(number)
      && prev.invoice_date === date
      && toNumber(prev.total_amount) === total
      && sameCurrency(prev.currency, invoice.currency));

    return match
      ? [reason('SAME_AMOUNT_AND_DATE', `Same date and total as invoice ${match.invoice.invoice_number}, but a different invoice number.`)]
      : [];
  },
};
