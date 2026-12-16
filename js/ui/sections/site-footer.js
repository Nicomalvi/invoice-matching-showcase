import { el, html } from '../dom.js';
import { pick, t } from '../../i18n/i18n.js';

export default {
  id: 'footer',
  render(app) {
    return el(html`
      <footer class="site-footer">
        <p>${t('footer.builtBy', { name: app.profile.name })}</p>
        <p>${app.profile.links.map((link) => html`<a href="${link.url}" rel="noopener">${pick(link.label)}</a>`)}</p>
      </footer>`);
  },
};
