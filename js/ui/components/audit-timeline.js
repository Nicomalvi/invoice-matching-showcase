// The audit trail of one invoice, oldest first. Each event type has its own short summary.
import { html } from '../dom.js';
import { dateTime, documentType, personName, statusLabel } from '../format.js';
import { t } from '../../i18n/i18n.js';

const withCodes = (text, codes) => (codes?.length ? `${text} (${codes.join(', ')})` : text);

const SUMMARY = {
  uploaded: (d) => t('audit.uploaded', { file: d.file_name }),
  extracted: (d) => t('audit.extracted', { type: documentType(d.document_type) })
    + (d.unreadable_fields?.length ? t('audit.unreadableFields', { fields: d.unreadable_fields.join(', ') }) : ''),
  extraction_failed: (d) => t('audit.extraction_failed', { error: d.error }),
  evaluated: (d) => withCodes(t('audit.evaluated', { outcome: statusLabel(d.outcome) }), d.reason_codes),
  re_evaluated: (d) => withCodes(t(d.trigger === 'correction' ? 'audit.re_evaluated_correction' : 'audit.re_evaluated_manual',
    { outcome: statusLabel(d.outcome) }), d.reason_codes),
  extraction_corrected: () => t('audit.extraction_corrected'),
  manager_approval_requested: (d) => [t('audit.manager_approval_requested'),
    ...d.escalation_reasons.map((r) => t(`escalation.${r.code}`, r.vars, r.text))].join(' '),
  manager_request_returned: () => t('audit.manager_request_returned'),
  approval_blocked: (d) => t('audit.approval_blocked', { reason: d.reason }),
  human_decision: (d) => t('audit.human_decision', { from: statusLabel(d.from_status), to: statusLabel(d.to_status) })
    + (d.replaces ? t('audit.replaces') : ''),
};

function changedFields(previous, corrected) {
  const keys = Object.keys({ ...previous, ...corrected }).filter((k) => k !== 'lines' && k !== 'unreadable_fields');
  const header = keys.filter((k) => JSON.stringify(previous?.[k]) !== JSON.stringify(corrected?.[k]))
    .map((k) => `${k}: ${JSON.stringify(previous?.[k])} → ${JSON.stringify(corrected?.[k])}`);
  const lines = JSON.stringify(previous?.lines) !== JSON.stringify(corrected?.lines) ? [t('audit.linesChanged')] : [];
  return [...header, ...lines];
}

export function auditTimeline(events) {
  return html`<ol class="timeline">${events.map((event) => {
    const d = event.details;
    const summary = (SUMMARY[event.type] ?? (() => event.type))(d);
    const changes = event.type === 'extraction_corrected' ? changedFields(d.previous, d.corrected) : [];
    return html`<li class="timeline__item timeline__item--${event.actor === 'system' ? 'system' : 'person'}">
      <p class="timeline__meta"><time datetime="${event.at}">${dateTime(event.at)}</time> ${personName(event.actor)}</p>
      <p>${summary}</p>
      ${changes.length ? html`<ul class="timeline__changes">${changes.map((c) => html`<li>${c}</li>`)}</ul>` : ''}
      ${d.comment ? html`<blockquote>${d.comment}</blockquote>` : ''}
    </li>`;
  })}</ol>`;
}
