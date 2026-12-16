import { el, html } from '../dom.js';
import { DECISIONS } from '../../content/decisions.js';
import { pick, t } from '../../i18n/i18n.js';

export default {
  id: 'decisions',
  navKey: 'nav.decisions',
  render() {
    return el(html`
      <section class="section" id="decisions" aria-labelledby="decisions-title">
        <h2 id="decisions-title">${t('decisions.title')}</h2>
        <p class="section__lead">${t('decisions.lead')}</p>
        <div class="decisions">${pick(DECISIONS).map((d) => html`
          <article class="decision-card">
            <h3>${d.question}</h3>
            <p>${d.decision}</p>
            <p class="muted">${d.why}</p>
          </article>`)}
        </div>
      </section>`);
  },
};
