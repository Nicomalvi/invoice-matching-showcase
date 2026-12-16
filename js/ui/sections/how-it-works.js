import { el, html } from '../dom.js';
import { STEPS } from '../../content/steps.js';
import { pick, t } from '../../i18n/i18n.js';

export default {
  id: 'how',
  navKey: 'nav.how',
  render() {
    return el(html`
      <section class="section" id="how" aria-labelledby="how-title">
        <h2 id="how-title">${t('how.title')}</h2>
        <ol class="steps">${pick(STEPS).map((step) => html`
          <li class="steps__item"><h3>${step.title}</h3><p>${step.text}</p></li>`)}
        </ol>
      </section>`);
  },
};
