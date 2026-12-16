// The list of invoices for AP staff, with a filter.
import { el, html, onClick } from '../dom.js';
import { stamp } from '../components/stamp.js';
import { documentType, money } from '../format.js';
import { t } from '../../i18n/i18n.js';

const FILTERS = {
  review: (r, user) => r.status === 'held_for_review' || (user.role === 'manager' && r.status === 'pending_manager_approval'),
  manager: (r) => r.status === 'pending_manager_approval',
  all: () => true,
};

export function invoiceQueue({ app, user, state, ui }) {
  const current = FILTERS[ui.filter] ? ui.filter : 'review';
  const records = state.invoices.filter((r) => FILTERS[current](r, user)).reverse();
  const node = el(html`
    <section class="panel queue" aria-labelledby="queue-title">
      <h3 id="queue-title">${t('queue.title')}</h3>
      <div class="chips" role="group" aria-label="${t('queue.show')}">
        ${Object.entries(FILTERS).map(([key, test]) => html`
          <button type="button" class="chip" data-filter="${key}" aria-pressed="${key === current}">
            ${t(`queue.${key}`)} <span>${state.invoices.filter((r) => test(r, user)).length}</span></button>`)}
      </div>
      ${records.length ? html`<ul class="queue__list">${records.map((r) => html`
        <li><button type="button" class="queue__item" data-select="${r.id}" aria-current="${r.id === state.selectedInvoiceId}">
          <span class="queue__main"><strong>${r.extracted?.invoice_number ?? r.fileName}</strong>
            <small>${r.extracted?.supplier_name ?? (r.documentType ? documentType(r.documentType) : t('queue.reading'))}</small></span>
          <span class="queue__side">${stamp(r.status)}<small>${money(r.extracted?.total_amount, r.extracted?.currency)}</small></span>
        </button></li>`)}</ul>`
        : html`<p class="empty">${state.invoices.length ? t('queue.emptyFilter') : t('queue.emptyNone')}</p>`}
    </section>`);

  onClick(node, '[data-filter]', (button) => { ui.filter = button.dataset.filter; app.rerender(); });
  onClick(node, '[data-select]', (button) => {
    app.store.update((s) => ({ ...s, selectedInvoiceId: Number(button.dataset.select) }));
  });
  return node;
}
