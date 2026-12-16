// The AP manager's rule parameters, with every earlier version.
import { el, html } from '../dom.js';
import { currentParameters } from '../../state/invoices.js';
import { dateTime, money, percent, personName } from '../format.js';
import { t } from '../../i18n/i18n.js';
import { runAction } from './run-action.js';

export function parametersPanel({ app, user, state }) {
  const current = currentParameters(state);
  const node = el(html`
    <section class="panel parameters" aria-labelledby="params-title">
      <h3 id="params-title">${t('params.title')}</h3>
      <p class="muted">${t('params.help')}</p>
      <form class="parameters__form">
        <label>${t('params.tolerance')}
          <input name="tolerance" type="number" min="0" step="0.1" value="${+(current.price_tolerance * 100).toFixed(4)}"></label>
        <label>${t('params.limit')}
          <input name="limit" type="number" min="0" step="100" value="${current.analyst_approval_limit}"></label>
        <button type="submit" class="button">${t('params.save')}</button>
      </form>
      <h4>${t('params.history')}</h4>
      <table class="plain">
        <thead><tr><th>${t('params.colTolerance')}</th><th>${t('params.colLimit')}</th><th>${t('params.colBy')}</th><th>${t('params.colWhen')}</th></tr></thead>
        <tbody>${[...state.parameterVersions].reverse().map((v) => html`
          <tr><td>${percent(v.price_tolerance, 2)}</td><td>${money(v.analyst_approval_limit)}</td>
            <td>${personName(v.changed_by)}</td><td>${v.changed_at ? dateTime(v.changed_at) : t('params.defaultPolicy')}</td></tr>`)}
        </tbody>
      </table>
    </section>`);

  node.querySelector('form').addEventListener('submit', (event) => {
    event.preventDefault();
    const form = event.target;
    runAction(() => app.services.settings.changeParameters(user, {
      price_tolerance: Number(form.elements.tolerance.value) / 100,
      analyst_approval_limit: form.elements.limit.value,
    }), t('params.saved'));
  });
  return node;
}
