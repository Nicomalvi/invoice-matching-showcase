// Opening: the idea in one sentence, and a real three-way match stamped by the real engine.
import { el, html } from '../dom.js';
import { evaluate } from '../../domain/engine.js';
import { invoiceSheet, purchaseOrderSheet, grnSheet } from '../components/documents.js';
import { stamp } from '../components/stamp.js';
import { t } from '../../i18n/i18n.js';

export default {
  id: 'top',
  render(app) {
    const sample = app.samples.find((s) => s.id === app.profile.heroSampleId) ?? app.samples[0];
    const invoice = sample.extraction.invoice;
    const po = app.reference.findPurchaseOrder(invoice.po_references[0]);
    const result = evaluate({ invoice, reference: app.reference });
    const firstReason = result.reasons[0];

    return el(html`
      <section class="hero" id="top">
        <div class="hero__text">
          <h1>${t('hero.title')}</h1>
          <p class="hero__lead">${t('hero.lead')}</p>
          <p>${t('hero.note')}</p>
          <div class="hero__actions">
            <a class="button" href="#demo">${t('hero.tryDemo')}</a>
            <a class="button button--secondary" href="${app.profile.repositoryUrl}" rel="noopener">${t('hero.readCode')}</a>
          </div>
        </div>
        <figure class="hero__papers" aria-label="${invoice.invoice_number}, ${po.po_number}">
          <div class="hero__paper hero__paper--grn">${grnSheet(app.reference.grnsFor(po.po_number), po)}</div>
          <div class="hero__paper hero__paper--po">${purchaseOrderSheet(po, app.reference.supplier(po.supplier_id))}</div>
          <div class="hero__paper hero__paper--invoice">${invoiceSheet(invoice, { compact: true })}</div>
          <div class="hero__stamp">${stamp(result.outcome, 'large')}</div>
          <figcaption>${firstReason ? `${t(`reason.${firstReason.code}`)} ${firstReason.message}` : t('hero.allMatch')}</figcaption>
        </figure>
      </section>`);
  },
};
