import { el, html } from '../dom.js';
import { createDemoApp } from '../demo/demo-app.js';
import { t } from '../../i18n/i18n.js';

export default {
  id: 'demo',
  navKey: 'nav.demo',
  render(app) {
    const node = el(html`
      <section class="section section--wide" id="demo" aria-labelledby="demo-title">
        <div class="section__intro">
          <h2 id="demo-title">${t('demo.title')}</h2>
          <p>${t('demo.intro')}</p>
        </div>
      </section>`);
    node.append(createDemoApp(app));
    return node;
  },
};
