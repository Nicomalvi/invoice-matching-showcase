import { el, html } from '../dom.js';
import { ORIGINAL_FLOW, PAGE_LAYERS } from '../../content/architecture.js';
import { pick, t } from '../../i18n/i18n.js';

export default {
  id: 'architecture',
  navKey: 'nav.architecture',
  render(app) {
    return el(html`
      <section class="section" id="architecture" aria-labelledby="arch-title">
        <h2 id="arch-title">${t('architecture.title')}</h2>
        <div class="arch">
          <div>
            <h3>${t('architecture.originalTitle')}</h3>
            <p>${t('architecture.originalText')}</p>
            <ol class="flow">${pick(ORIGINAL_FLOW).map((node) => html`
              <li class="flow__node"><strong>${node.name}</strong><span>${node.detail}</span></li>`)}
            </ol>
            <div class="note arch__note">
              <p>${t('architecture.backendNote')}</p>
              <a class="button button--secondary" href="${app.profile.backendUrl}" rel="noopener">${t('architecture.backendLink')}</a>
            </div>
          </div>
          <div>
            <h3>${t('architecture.pageTitle')}</h3>
            <p>${t('architecture.pageText')}</p>
            <dl class="layers">${pick(PAGE_LAYERS).map((layer) => html`
              <div><dt><code>${layer.folder}</code></dt><dd>${layer.role}</dd></div>`)}
            </dl>
          </div>
        </div>
      </section>`);
  },
};
