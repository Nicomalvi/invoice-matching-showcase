// Built from the rule registry: add a rule file and it shows up here with its switch.
import { el, html } from '../dom.js';
import { percent, money } from '../format.js';
import { currentParameters } from '../../state/invoices.js';
import { t } from '../../i18n/i18n.js';

const GROUPS = [
  { stage: 'reject', tone: 'reject' },
  { stage: 'hold', tone: 'hold' },
];

export default {
  id: 'rules',
  navKey: 'nav.rules',
  render(app) {
    const node = el(html`<section class="section" id="rules" aria-labelledby="rules-title"></section>`);

    const draw = () => {
      const state = app.store.getState();
      const params = currentParameters(state);
      const off = new Set(state.disabledRules);
      node.innerHTML = html`
        <h2 id="rules-title">${t('rules.title')}</h2>
        <p class="section__lead">${t('rules.lead', { tolerance: percent(params.price_tolerance), limit: money(params.analyst_approval_limit) })}</p>
        <p class="muted">${t('rules.hint')}</p>
        <div class="rule-groups">${GROUPS.map((group) => html`
          <div class="rule-group rule-group--${group.tone}">
            <h3>${t(`rules.${group.stage}`)}</h3>
            <ul>${app.rules.filter((r) => r.stage === group.stage).map((rule) => html`
              <li class="rule ${off.has(rule.id) ? 'is-off' : ''}">
                <label class="toggle">
                  <input type="checkbox" data-rule="${rule.id}" ${off.has(rule.id) ? '' : 'checked'}>
                  <span class="toggle__track" aria-hidden="true"></span>
                  <span class="rule__title">${t(`ruleTitle.${rule.id}`, {}, rule.title)}</span>
                </label>
                <code>rules/${group.stage}/${rule.id}.js</code>
              </li>`)}
            </ul>
          </div>`)}
        </div>`.toString();
    };

    node.addEventListener('change', (event) => {
      if (event.target.matches('[data-rule]')) app.services.settings.toggleRule(event.target.dataset.rule);
    });
    app.subscribe(draw);
    draw();
    return node;
  },
};
