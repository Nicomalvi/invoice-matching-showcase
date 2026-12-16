// Language support. One shared module: views call t('some.key') and get the text in the
// current language. The texts live in en.js and es.js; to add a language, add a file and list it here.
//
//   t('intake.reading', { file: 'DOC-01.pdf' })  ->  "Reading DOC-01.pdf"
//   pick({ en: [...], es: [...] })                 ->  the value for the current language

import en from './en.js';
import es from './es.js';

export const LANGUAGES = [
  { code: 'en', name: 'English', locale: 'en-US', texts: en },
  { code: 'es', name: 'Español', locale: 'es-AR', texts: es },
];

const STORAGE_KEY = 'invoice-matching-language';
const listeners = new Set();

function savedLanguage() {
  try { return window.localStorage.getItem(STORAGE_KEY); } catch { return null; }
}

function browserLanguage() {
  return typeof navigator !== 'undefined' && navigator.language?.startsWith('es') ? 'es' : 'en';
}

let current = LANGUAGES.find((l) => l.code === savedLanguage()) ?? LANGUAGES.find((l) => l.code === browserLanguage());

export const language = () => current.code;
export const locale = () => current.locale;

export function setLanguage(code) {
  const next = LANGUAGES.find((l) => l.code === code);
  if (!next || next === current) return;
  current = next;
  try { window.localStorage.setItem(STORAGE_KEY, code); } catch { /* not saved, still switches */ }
  listeners.forEach((listener) => listener(code));
}

export function onLanguageChange(listener) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

/** Looks up "a.b.c" in the current language, then in English, then uses the fallback. */
export function t(key, vars = {}, fallback = key) {
  const find = (texts) => key.split('.').reduce((node, part) => node?.[part], texts);
  const text = find(current.texts) ?? find(en) ?? fallback;
  return String(text).replace(/\{(\w+)\}/g, (match, name) => (name in vars ? vars[name] : match));
}

/** For content written in both languages: { en: ..., es: ... }. */
export const pick = (value) => value?.[current.code] ?? value?.en ?? value;
