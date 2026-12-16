// Text normalisation used when comparing values printed on an invoice with the reference data.
// Each function does one thing, so it is easy to test and to reuse in any rule.

/** "TP-26/0631 " -> "tp260631". Leading zeros are kept: "0631" and "631" may differ. */
export function normalizeInvoiceNumber(value) {
  return String(value).replace(/[\s\-/._]/g, '').toLowerCase();
}

/** "pt 517.382-043" -> "PT517382043", so formatting differences don't matter. */
export function normalizeTaxId(value) {
  return String(value).replace(/[\s\-.]/g, '').toUpperCase();
}

/** Lowercase and collapse whitespace: "Milk  Jug" equals "milk jug". */
export function normalizeDescription(value) {
  return String(value).toLowerCase().split(/\s+/).filter(Boolean).join(' ');
}

/** Stronger version for the fallback comparison: "Oat drink, 1L" equals "oat drink 1 l". */
export function looseDescription(value) {
  let text = String(value).toLowerCase().replace(/[^a-z0-9]+/g, ' ');
  text = text.replace(/(\d) (?=[a-z])/g, '$1');
  return text.split(' ').filter(Boolean).join(' ');
}

/** "grd-64 ct" equals "GRD-64-CT". */
export function normalizeItemCode(value) {
  return String(value).replace(/[\s-]/g, '').toUpperCase();
}

/** False only when both currencies are known and different. */
export function sameCurrency(a, b) {
  if (a == null || b == null) return true;
  return a.trim().toUpperCase() === b.trim().toUpperCase();
}
