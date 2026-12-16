// Paper versions of the three documents of a three-way match: the invoice (white),
// the purchase order (canary copy) and the goods received note (pink copy).
import { html } from '../dom.js';
import { money, quantity } from '../format.js';
import { t } from '../../i18n/i18n.js';

const smudge = () => html`<span class="smudge" title="${t('common.unreadable')}">${t('common.unreadable')}</span>`;
const field = (value, unreadable) => (unreadable || value == null || value === '' ? smudge() : value);

export function invoiceSheet(invoice, { compact = false } = {}) {
  const unreadable = new Set(invoice.unreadable_fields ?? []);
  return html`
    <article class="sheet sheet--invoice ${compact ? 'sheet--compact' : ''}" aria-label="${t('doc.invoice')} ${invoice.invoice_number ?? ''}">
      <header class="sheet__head">
        <div>
          <p class="sheet__party">${field(invoice.supplier_name)}</p>
          <p>${invoice.supplier_tax_id ? t('doc.taxId', { id: invoice.supplier_tax_id }) : smudge()}</p>
        </div>
        <div class="sheet__doc">
          <p class="sheet__kind">${t('doc.invoice')}</p>
          <p>${field(invoice.invoice_number)}</p>
        </div>
      </header>
      <dl class="sheet__meta">
        <div><dt>${t('doc.date')}</dt><dd>${field(invoice.invoice_date)}</dd></div>
        <div><dt>${t('doc.due')}</dt><dd>${field(invoice.due_date)}</dd></div>
        <div><dt>${t('doc.yourPo')}</dt><dd>${field((invoice.po_references ?? []).join(', '), unreadable.has('po_references'))}</dd></div>
      </dl>
      <table class="sheet__lines">
        <thead><tr><th>${t('doc.description')}</th><th>${t('doc.qty')}</th><th>${t('doc.price')}</th><th>${t('doc.amount')}</th></tr></thead>
        <tbody>${(invoice.lines ?? []).map((line) => html`
          <tr><td>${field(line.description)}</td><td>${line.quantity == null ? smudge() : quantity(line.quantity)}</td>
          <td>${money(line.unit_price)}</td><td>${money(line.line_total)}</td></tr>`)}
        </tbody>
      </table>
      <dl class="sheet__totals">
        <div><dt>${t('doc.subtotal')}</dt><dd>${money(invoice.subtotal)}</dd></div>
        <div><dt>${t('doc.tax')}</dt><dd>${money(invoice.tax_amount)}</dd></div>
        <div class="sheet__grand"><dt>${t('doc.total', { currency: invoice.currency ?? '' })}</dt><dd>${money(invoice.total_amount)}</dd></div>
      </dl>
    </article>`;
}

export function purchaseOrderSheet(po, supplier) {
  return html`
    <article class="sheet sheet--po sheet--compact" aria-label="${t('doc.purchaseOrder')} ${po.po_number}">
      <header class="sheet__head">
        <div><p class="sheet__party">${t('doc.procurement')}</p><p>${t('doc.to', { supplier: supplier.legal_name })}</p></div>
        <div class="sheet__doc"><p class="sheet__kind">${t('doc.purchaseOrder')}</p><p>${po.po_number}</p></div>
      </header>
      <table class="sheet__lines">
        <thead><tr><th>#</th><th>${t('doc.item')}</th><th>${t('doc.qty')}</th><th>${t('doc.price')}</th></tr></thead>
        <tbody>${po.lines.map((line) => html`
          <tr><td>${line.line_number}</td><td>${line.description}</td><td>${line.quantity_ordered}</td><td>${money(line.unit_price)}</td></tr>`)}
        </tbody>
      </table>
    </article>`;
}

export function grnSheet(grns, po) {
  const received = po.lines.map((line) => ({
    line,
    total: grns.flatMap((g) => g.lines).filter((l) => l.po_line_number === line.line_number).reduce((sum, l) => sum + l.quantity_received, 0),
  }));
  return html`
    <article class="sheet sheet--grn sheet--compact" aria-label="${t('doc.goodsReceived')} ${po.po_number}">
      <header class="sheet__head">
        <div><p class="sheet__party">${t('doc.warehouse')}</p><p>${grns.map((g) => g.grn_number).join(', ') || t('doc.nothingReceived')}</p></div>
        <div class="sheet__doc"><p class="sheet__kind">${t('doc.goodsReceived')}</p><p>${po.po_number}</p></div>
      </header>
      <table class="sheet__lines">
        <thead><tr><th>${t('doc.poLine')}</th><th>${t('doc.item')}</th><th>${t('doc.received')}</th></tr></thead>
        <tbody>${received.map(({ line, total }) => html`
          <tr><td>${line.line_number}</td><td>${line.description}</td><td>${total}</td></tr>`)}
        </tbody>
      </table>
    </article>`;
}
