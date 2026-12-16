// How values are shown. Change a label or a format here and it changes everywhere.
import { toNumber } from '../domain/money.js';
import { findUser } from '../auth/users.js';
import { locale, t } from '../i18n/i18n.js';

// Stamp colour per status. The words come from status.* in js/i18n.
const TONES = {
  received: 'neutral', extraction_failed: 'neutral', not_invoice: 'neutral',
  auto_pay: 'pay', approved: 'pay',
  rejected: 'reject',
  held_for_review: 'hold', pending_manager_approval: 'hold',
  credit_note_requested: 'ink',
};

export const statusLabel = (status) => t(`status.${status}`, {}, status);
export const statusTone = (status) => TONES[status] ?? 'neutral';

export function money(value, currency) {
  const number = toNumber(value);
  if (number === null) return '—';
  const text = new Intl.NumberFormat(locale(), { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(number);
  return currency ? `${text} ${currency}` : text;
}

export const quantity = (value) => (toNumber(value) === null ? '—' : String(toNumber(value)));

export const percent = (ratio, digits = 1) => `${(ratio * 100).toFixed(digits).replace(/\.0+$/, '')}%`;

export function signedPercent(ratio) {
  const text = (ratio * 100).toFixed(2);
  return ratio > 0 ? `+${text}%` : `${text}%`;
}

export function dateTime(iso) {
  if (!iso) return '';
  return new Date(iso).toLocaleString(locale(), { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', second: '2-digit' });
}

/** "quotation" -> "presupuesto"; unknown types are shown as they are. */
export const documentType = (type) => (type ? t(`docType.${type}`, {}, type) : '?');

export const personName = (userId) => (userId === 'system' ? t('common.system') : findUser(userId).name);
