// What AP staff see: the queue and the selected invoice. The manager also has the parameters tab.
import { el, html, onClick } from '../dom.js';
import { can } from '../../auth/permissions.js';
import { findInvoice } from '../../state/invoices.js';
import { t } from '../../i18n/i18n.js';
import { invoiceQueue } from './invoice-queue.js';
import { invoiceDetail } from './invoice-detail.js';
import { parametersPanel } from './parameters-panel.js';

export function reviewView(app, user, state, ui) {
  const node = el(html`<div class="review"></div>`);

  if (can(user, 'change_parameters')) {
    const tabs = el(html`
      <div class="tabs" role="tablist">
        <button type="button" role="tab" data-tab="invoices" aria-selected="${ui.managerTab !== 'parameters'}">${t('params.invoicesTab')}</button>
        <button type="button" role="tab" data-tab="parameters" aria-selected="${ui.managerTab === 'parameters'}">${t('params.tab')}</button>
      </div>`);
    onClick(tabs, '[data-tab]', (button) => { ui.managerTab = button.dataset.tab; app.rerender(); });
    node.append(tabs);
    if (ui.managerTab === 'parameters') {
      node.append(parametersPanel({ app, user, state }));
      return node;
    }
  }

  const record = findInvoice(state, state.selectedInvoiceId);
  const columns = el(html`<div class="review__columns"></div>`);
  columns.append(invoiceQueue({ app, user, state, ui }), invoiceDetail({ app, user, state, record }));
  node.append(columns);
  return node;
}
