// The top bar: the project name, links to the sections that ask for one, and the language switch.
import { el, html, onClick } from '../dom.js';
import { LANGUAGES, language, pick, setLanguage, t } from '../../i18n/i18n.js';

export function siteHeader({ profile, sections }) {
  const node = el(html`
    <header class="site-header">
      <a class="site-header__name" href="#top">${pick(profile.title)}</a>
      <nav aria-label="Sections">
        ${sections.filter((s) => s.navKey).map((s) => html`<a href="#${s.id}">${t(s.navKey)}</a>`)}
        <a href="${profile.repositoryUrl}" rel="noopener">${t('nav.code')}</a>
      </nav>
      <div class="language" role="group" aria-label="${t('nav.language')}">
        ${LANGUAGES.map((l) => html`
          <button type="button" lang="${l.code}" data-language="${l.code}" aria-pressed="${l.code === language()}">${l.code.toUpperCase()}</button>`)}
      </div>
    </header>`);
  onClick(node, '[data-language]', (button) => setLanguage(button.dataset.language));
  return node;
}
