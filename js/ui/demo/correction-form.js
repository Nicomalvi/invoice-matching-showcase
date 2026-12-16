// Fix what the model misread. Saving re-runs the rules; the before and after go to the audit trail.
import { el, html } from '../dom.js';
import { t } from '../../i18n/i18n.js';
import { runAction } from './run-action.js';

const HEADER_FIELDS = ['supplier_tax_id', 'invoice_number', 'invoice_date', 'po_references', 'currency', 'total_amount'];
const LINE_FIELDS = ['description', 'quantity', 'unit_price', 'po_line_reference'];

const textValue = (value) => (Array.isArray(value) ? value.join(', ') : value ?? '');
const emptyToNull = (value) => (value.trim() === '' ? null : value.trim());

/** Reads the form back into an invoice. A field that now has a value is no longer "unreadable". */
function readForm(form, original) {
  const corrected = structuredClone(original);
  for (const key of HEADER_FIELDS) {
    const value = form.elements[key].value;
    corrected[key] = key === 'po_references' ? value.split(',').map((v) => v.trim()).filter(Boolean) : emptyToNull(value);
  }
  corrected.lines = corrected.lines.map((line, i) => {
    const next = { ...line };
    for (const key of LINE_FIELDS) {
      const value = emptyToNull(form.elements[`${key}-${i}`].value);
      next[key] = key === 'po_line_reference' && value !== null ? Number(value) : value;
    }
    return next;
  });
  const stillUnreadable = (field) => {
    if (field === 'po_references') return corrected.po_references.length === 0;
    if (field === 'lines') return corrected.lines.some((l) => l.quantity === null || l.unit_price === null);
    return corrected[field] == null;
  };
  corrected.unreadable_fields = (original.unreadable_fields ?? []).filter(stillUnreadable);
  return corrected;
}

export function correctionForm({ app, user, record }) {
  const invoice = record.extracted;
  const node = el(html`
    <form class="correction">
      <div class="correction__grid">
        ${HEADER_FIELDS.map((key) => html`
          <label>${t(`correction.${key}`)}<input name="${key}" value="${textValue(invoice[key])}"></label>`)}
      </div>
      <table class="correction__lines">
        <thead><tr>${LINE_FIELDS.map((key) => html`<th>${t(`correction.${key}`)}</th>`)}</tr></thead>
        <tbody>${invoice.lines.map((line, i) => html`<tr>${LINE_FIELDS.map((key) => html`
          <td><input name="${key}-${i}" aria-label="${t('correction.line', { number: i + 1, field: t(`correction.${key}`) })}" value="${textValue(line[key])}"></td>`)}</tr>`)}
        </tbody>
      </table>
      <button type="submit" class="button">${t('correction.save')}</button>
    </form>`);

  node.addEventListener('submit', (event) => {
    event.preventDefault();
    runAction(() => app.services.review.correct(record.id, user, readForm(node, invoice)), t('correction.done'));
  });
  return node;
}
