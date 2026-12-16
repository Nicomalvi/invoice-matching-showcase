// Every text exists in both languages, so switching never shows a raw key.
import test from 'node:test';
import assert from 'node:assert/strict';
import en from '../js/i18n/en.js';
import es from '../js/i18n/es.js';
import { RULES } from '../js/domain/rules/index.js';

const keys = (node, prefix = '') => Object.entries(node).flatMap(([key, value]) =>
  (typeof value === 'object' ? keys(value, `${prefix}${key}.`) : [`${prefix}${key}`]));

test('Spanish has every English text', () => {
  const missing = keys(en).filter((key) => !keys(es).includes(key));
  assert.deepEqual(missing, []);
});

test('every rule has a Spanish name', () => {
  assert.deepEqual(RULES.map((r) => r.id).filter((id) => !es.ruleTitle[id]), []);
});

test('every reason code has a plain sentence in both languages', () => {
  const codes = Object.keys(en.reason);
  assert.deepEqual(Object.keys(es.reason).sort(), codes.sort());
});
