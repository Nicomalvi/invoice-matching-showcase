// The reasons behind an outcome.
//   plain: one sentence per kind of problem, for the intake user
//   staff: the same sentence plus the engine's detailed message (stored in English, as recorded)
import { html } from '../dom.js';
import { t } from '../../i18n/i18n.js';

const plainText = (reason) => t(`reason.${reason.code}`, {}, reason.message);

export function reasonList(reasons, { plain = false } = {}) {
  if (!reasons?.length) return '';
  if (plain) {
    const sentences = [...new Set(reasons.map(plainText))];
    return html`<ul class="reasons">${sentences.map((text) => html`<li><span>${text}</span></li>`)}</ul>`;
  }
  return html`<ul class="reasons">${reasons.map((reason) => html`
    <li><code class="reasons__code">${reason.code}</code>
      <span>${plainText(reason)}<small class="reasons__detail">${reason.message}</small></span></li>`)}</ul>`;
}
