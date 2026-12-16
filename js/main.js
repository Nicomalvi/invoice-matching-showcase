// Entry point: load the data, build the pieces, draw the page.
// This is the one place where pieces are wired together, so swapping one happens here.

import { loadData } from './data/load-data.js';
import { RULES } from './domain/rules/index.js';
import { createStore } from './state/store.js';
import { createLocalStorage } from './state/storage.js';
import { createInitialState } from './state/initial-state.js';
import { createServices } from './services/index.js';
import { createSimulatedExtractor } from './extraction/simulated-extractor.js';
import { language, onLanguageChange, t } from './i18n/i18n.js';
import { PROFILE } from './content/profile.js';
import { SECTIONS } from './ui/sections/index.js';
import { siteHeader } from './ui/sections/site-header.js';

async function start() {
  const { reference, samples } = await loadData('./data');

  const store = createStore({ initialState: createInitialState, storage: createLocalStorage('invoice-matching-demo') });
  const extractor = createSimulatedExtractor({ delayMs: 700 });
  const services = createServices({ store, reference, extractor });

  // Store subscriptions made while drawing the page. They are removed before the page is
  // drawn again (after a language change), so old sections stop listening.
  let subscriptions = [];

  // Everything a section or view may need
  const app = {
    store, services, reference, samples, rules: RULES, profile: PROFILE,
    subscribe: (listener) => subscriptions.push(store.subscribe(listener)),
  };

  function renderPage() {
    subscriptions.forEach((unsubscribe) => unsubscribe());
    subscriptions = [];
    document.documentElement.lang = language();
    document.title = t('meta.title');
    const page = document.getElementById('page');
    page.replaceChildren(siteHeader({ profile: PROFILE, sections: SECTIONS }), ...SECTIONS.map((section) => section.render(app)));
  }

  onLanguageChange(() => {
    const scroll = window.scrollY;
    renderPage();
    window.scrollTo(0, scroll); // stay at the same place on the page
  });
  renderPage();
}

start().catch((error) => {
  console.error(error);
  const message = document.createElement('p');
  message.className = 'load-error';
  message.textContent = t('loadError');
  document.getElementById('page').replaceChildren(message);
});
