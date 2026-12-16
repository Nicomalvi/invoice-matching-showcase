// Approve, reject or ask for a credit note, always with a comment.
// The manager also sees "Return to analyst" on an escalated request.
import { el, html, onClick } from '../dom.js';
import { can } from '../../auth/permissions.js';
import { statusLabel } from '../format.js';
import { t } from '../../i18n/i18n.js';
import { runAction } from './run-action.js';

const ACTIONS = ['approve', 'reject', 'request_credit_note'];

export function decisionForm({ app, user, record }) {
  const pending = record.status === 'pending_manager_approval';
  if (pending && !can(user, 'resolve_escalation')) {
    return el(html`<p class="note">${t('decision.waiting')}</p>`);
  }
  const actions = pending ? [...ACTIONS, 'return_to_review'] : ACTIONS;
  const node = el(html`
    <form class="decision" novalidate>
      <label for="comment-${record.id}">${t('decision.comment')}</label>
      <textarea id="comment-${record.id}" name="comment" rows="2" placeholder="${t('decision.placeholder')}"></textarea>
      <div class="decision__buttons">
        ${actions.map((action, i) => html`<button type="button" class="button ${i === 0 ? '' : 'button--secondary'}" data-action="${action}">${t(`decision.${action}`)}</button>`)}
      </div>
      <p class="muted">${t('decision.current', { status: statusLabel(record.status) })}</p>
    </form>`);

  onClick(node, '[data-action]', (button) => {
    const action = button.dataset.action;
    const comment = node.elements.comment.value;
    runAction(() => app.services.review.decide(record.id, user, { action, comment }), t(`decision.done.${action}`));
  });
  return node;
}
