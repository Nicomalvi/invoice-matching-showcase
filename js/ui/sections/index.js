// The page, top to bottom. Reorder, remove or add sections here.
// A section is { id, navKey?, render(app) -> HTMLElement }. navKey is the i18n key of its menu link.
import hero from './hero.js';
import howItWorks from './how-it-works.js';
import liveDemo from './live-demo.js';
import rulesCatalog from './rules-catalog.js';
import architecture from './architecture.js';
import decisions from './decisions.js';
import stack from './stack.js';
import siteFooter from './site-footer.js';

export const SECTIONS = [hero, howItWorks, liveDemo, rulesCatalog, architecture, decisions, stack, siteFooter];
