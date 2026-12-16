import { el, html } from '../dom.js';
import { STACK } from '../../content/stack.js';
import { pick, t } from '../../i18n/i18n.js';

export default {
  id: 'stack',
  navKey: 'nav.stack',
  render() {
    return el(html`
      <section class="section" id="stack" aria-labelledby="stack-title">
        <h2 id="stack-title">${t('stack.title')}</h2>
        <div class="scroll">
          <table class="stack">
            <thead><tr><th>${t('stack.layer')}</th><th>${t('stack.original')}</th><th>${t('stack.page')}</th></tr></thead>
            <tbody>${pick(STACK).map((row) => html`<tr><th scope="row">${row.layer}</th><td>${row.original}</td><td>${row.page}</td></tr>`)}</tbody>
          </table>
        </div>
      </section>`);
  },
};
