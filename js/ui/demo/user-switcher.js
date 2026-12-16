// "Signed in as": switch between the three demo users. Each one sees the app their role allows.
import { el, html, onClick } from '../dom.js';
import { USERS } from '../../auth/users.js';
import { t } from '../../i18n/i18n.js';

export function userSwitcher(app, currentUser) {
  const node = el(html`
    <div class="switcher">
      <div class="switcher__users" role="tablist" aria-label="${t('demo.signedInAs')}">
        ${USERS.map((user) => html`
          <button type="button" role="tab" class="switcher__user" data-user="${user.id}"
            aria-selected="${user.id === currentUser.id}">
            <span class="switcher__avatar" aria-hidden="true">${user.name[0]}</span>
            <span><strong>${user.name}</strong><small>${t(`roles.${user.role}`)}</small></span>
          </button>`)}
      </div>
      <button type="button" class="button button--quiet" data-reset>${t('demo.startOver')}</button>
    </div>`);

  onClick(node, '[data-user]', (button) => {
    app.store.update((state) => ({ ...state, currentUserId: button.dataset.user }));
  });
  onClick(node, '[data-reset]', () => app.store.reset());
  return node;
}
