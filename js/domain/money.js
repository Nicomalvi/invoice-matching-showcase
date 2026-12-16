// Small helpers for amounts. The extraction returns amounts as text ("3460.00"),
// so everything goes through toNumber first. Amounts are rounded to cents when compared.

/** "3,460.00" -> 3460, null/"" -> null. */
export function toNumber(value) {
  if (value === null || value === undefined || value === '') return null;
  const number = Number(String(value).replace(/,/g, ''));
  return Number.isFinite(number) ? number : null;
}

/** Round half up to two decimals (1.005 -> 1.01). */
export function roundCents(value) {
  return Math.round((value + Number.EPSILON) * 100) / 100;
}

/** True when two amounts are within `tolerance` of each other. */
export function closeTo(a, b, tolerance = 0.01) {
  return Math.abs(roundCents(a) - roundCents(b)) <= tolerance + 1e-9;
}
