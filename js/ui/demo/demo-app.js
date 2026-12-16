// The live demo: a small version of the AP application, redrawn whenever the state changes.
import { el, html } from '../dom.js';
import { findUser } from '../../auth/users.js';
import { can } from '../../auth/permissions.js';
import { t } from '../../i18n/i18n.js';
import { userSwitcher } from './user-switcher.js';
import { intakeView } from './intake-view.js';
import { reviewView } from './review-view.js';

export function createDemoApp(app) {
  const root = el(html`<div class="app-window"></div>`);
  const ui = { filter: 'review', managerTab: 'invoices' }; // view choices, not worth saving

  function render() {
    const state = app.store.getState();
    const user = findUser(state.currentUserId);
    const body = el(html`<div class="app-window__body"></div>`);
    body.append(can(user, 'upload') ? intakeView(app, user, state) : reviewView(app, user, state, ui));
    root.replaceChildren(
      el(html`<div class="app-window__bar"><span>${t('demo.windowTitle')}</span><span class="muted">${t('demo.windowNote')}</span></div>`),
      userSwitcher(app, user),
      body,
    );
  }

  app.rerender = render;
  app.subscribe(render);
  render();
  return root;
}
