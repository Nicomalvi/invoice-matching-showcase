// One invoice, as AP staff see it: outcome and reasons, the three-way match, the document,
// what they can do with it, and its full history.
import { el, html, onClick } from '../dom.js';
import { stamp } from '../components/stamp.js';
import { documentLink } from '../components/document-link.js';
import { reasonList } from '../components/reason-list.js';
import { matchTable } from '../components/match-table.js';
import { invoiceSheet } from '../components/documents.js';
import { auditTimeline } from '../components/audit-timeline.js';
import { eventsFor, lastEventOfType } from '../../state/audit-log.js';
import { currentParameters, latestEvaluation } from '../../state/invoices.js';
import { lastHumanDecision } from '../../services/review-service.js';
import { dateTime, documentType, money, percent, statusLabel } from '../format.js';
import { t } from '../../i18n/i18n.js';
import { decisionForm } from './decision-form.js';
import { correctionForm } from './correction-form.js';
import { runAction } from './run-action.js';

function evaluationsList(record) {
  return html`<ol class="evaluations">${record.evaluations.map((e) => html`<li>${t('detail.evaluation', {
    outcome: statusLabel(e.outcome),
    trigger: t(`detail.trigger.${e.trigger}`),
    at: dateTime(e.at),
    tolerance: percent(e.parameters.price_tolerance),
  })}</li>`)}</ol>`;
}

function subtitle(record) {
  const invoice = record.extracted;
  if (!invoice) return t('detail.documentType', { type: record.documentType ? documentType(record.documentType) : t('detail.unknown') });
  return t('detail.subtitle', { supplier: invoice.supplier_name ?? '—', total: money(invoice.total_amount, invoice.currency) });
}

export function invoiceDetail({ app, user, state, record }) {
  if (!record) {
    return el(html`<section class="panel detail detail--empty"><p class="empty">${t('detail.choose')}</p></section>`);
  }
  const invoice = record.extracted;
  const evaluation = latestEvaluation(record);
  const canChangeData = invoice && record.status !== 'pending_manager_approval' && !lastHumanDecision(state, record);
  const escalation = record.status === 'pending_manager_approval'
    ? lastEventOfType(state.audit, record.id, 'manager_approval_requested') : null;

  const node = el(html`
    <section class="panel detail" aria-labelledby="detail-title">
      <header class="detail__head">
        <div>
          <h3 id="detail-title">${invoice?.invoice_number ?? record.fileName}</h3>
          <p class="muted">${subtitle(record)}</p>
          ${documentLink(record.fileName)}
        </div>
        ${stamp(record.status, 'large')}
      </header>

      ${escalation ? html`<div class="note note--hold"><strong>${t('detail.escalated')}</strong>
        ${escalation.details.escalation_reasons.map((r) => t(`escalation.${r.code}`, r.vars, r.text)).join(' ')}
        <blockquote>${escalation.details.comment}</blockquote></div>` : ''}

      ${evaluation?.reasons.length ? html`<h4>${t('detail.why')}</h4>${reasonList(evaluation.reasons)}` : ''}

      ${invoice ? html`<h4>${t('detail.match')}</h4>${matchTable({ invoice, reference: app.reference, parameters: currentParameters(state) })}` : ''}

      ${invoice ? html`<details class="fold"><summary>${t('detail.document')}</summary>${invoiceSheet(invoice)}</details>` : ''}

      <div data-slot="actions"></div>

      ${record.evaluations.length ? html`<h4>${t('detail.evaluations')}</h4>${evaluationsList(record)}` : ''}
      <h4>${t('detail.audit')}</h4>
      ${auditTimeline(eventsFor(state.audit, record.id))}
    </section>`);

  // Actions are interactive pieces with their own listeners, so they are added as elements
  const actions = node.querySelector('[data-slot="actions"]');
  if (invoice) {
    actions.append(el(html`<h4>${t('detail.decision')}</h4>`), decisionForm({ app, user, record }));
  }
  if (canChangeData) {
    const fold = el(html`<details class="fold"><summary>${t('detail.correct')}</summary></details>`);
    fold.append(correctionForm({ app, user, record }));
    actions.append(fold, el(html`<button type="button" class="button button--quiet" data-reevaluate>${t('detail.rerun')}</button>`));
    onClick(actions, '[data-reevaluate]', () => runAction(() => app.services.review.reEvaluate(record.id, user), t('detail.rerunDone')));
  }
  return node;
}
