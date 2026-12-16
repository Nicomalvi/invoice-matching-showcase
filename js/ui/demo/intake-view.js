// What an intake user sees: documents to upload, and their own invoices in plain words.
import { el, html, onClick } from '../dom.js';
import { stamp } from '../components/stamp.js';
import { documentLink } from '../components/document-link.js';
import { reasonList } from '../components/reason-list.js';
import { latestEvaluation } from '../../state/invoices.js';
import { lastHumanDecision } from '../../services/review-service.js';
import { pick, t } from '../../i18n/i18n.js';
import { documentType } from '../format.js';
import { runAction } from './run-action.js';

function subtitle(record) {
  if (record.status === 'received') return t('intake.reading', { file: record.fileName });
  if (!record.extracted) return t('intake.readAs', { file: record.fileName, type: documentType(record.documentType) });
  return t('intake.fromFile', { supplier: record.extracted.supplier_name ?? t('intake.supplierUnreadable'), file: record.fileName });
}

function myInvoice(state, record) {
  const evaluation = latestEvaluation(record);
  const decision = lastHumanDecision(state, record);
  const showReasons = ['rejected', 'held_for_review', 'pending_manager_approval'].includes(record.status);
  return html`
    <li class="my-invoice ${record.status === 'received' ? 'is-busy' : ''}">
      <div class="my-invoice__head">
        <div>
          <p class="my-invoice__title">${record.extracted?.invoice_number ?? record.fileName}</p>
          <p class="muted">${subtitle(record)}</p>
          ${documentLink(record.fileName)}
        </div>
        ${stamp(record.status)}
      </div>
      <p>${t(`statusText.${record.status}`)}</p>
      ${showReasons && evaluation ? reasonList(evaluation.reasons, { plain: true }) : ''}
      ${decision ? html`<p class="my-invoice__note">${t('intake.apSays', { comment: decision.details.comment })}</p>` : ''}
    </li>`;
}

export function intakeView(app, user, state) {
  const mine = state.invoices.filter((r) => r.uploadedBy === user.id).reverse();
  const node = el(html`
    <div class="intake">
      <section class="panel" aria-labelledby="upload-title">
        <h3 id="upload-title">${t('intake.uploadTitle')}</h3>
        <p class="muted">${t('intake.uploadHelp')}</p>
        <div class="samples">
          ${app.samples.map((sample) => html`
            <button type="button" class="sample" data-sample="${sample.id}">
              <span class="sample__file">${sample.file_name}</span>
              <span class="sample__hint">${pick(sample.label)}</span>
            </button>`)}
        </div>
        <button type="button" class="button button--quiet" data-upload-all>${t('intake.uploadAll')}</button>
      </section>
      <section class="panel" aria-labelledby="mine-title">
        <h3 id="mine-title">${t('intake.mineTitle')}</h3>
        ${mine.length
          ? html`<ol class="my-invoices">${mine.map((record) => myInvoice(state, record))}</ol>`
          : html`<p class="empty">${t('intake.mineEmpty')}</p>`}
      </section>
    </div>`);

  const upload = (sample) => runAction(() => app.services.intake.upload(sample, user));
  onClick(node, '[data-sample]', (button) => upload(app.samples.find((s) => s.id === button.dataset.sample)));
  onClick(node, '[data-upload-all]', async (button) => {
    button.disabled = true;
    for (const sample of app.samples) await upload(sample); // in order, so DOC-08 meets DOC-02
  });
  return node;
}
