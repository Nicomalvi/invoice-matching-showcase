// The 12 sample invoices give the outcome each one was written to show.
// Run with: node --test tests/
import test from 'node:test';
import assert from 'node:assert/strict';
import { evaluate } from '../js/domain/engine.js';
import { RULES } from '../js/domain/rules/index.js';
import { invoiceOf, reference } from './helpers.mjs';

const codes = (result) => result.reasons.map((r) => r.code);
const run = (id, previousInvoices = []) => evaluate({ invoice: invoiceOf(id), reference, previousInvoices });

const CASES = [
  ['DOC-01', 'auto_pay', []],
  ['DOC-02', 'auto_pay', []],
  ['DOC-03', 'auto_pay', []],
  ['DOC-04', 'auto_pay', []],                               // +2.22%, inside 3%
  ['DOC-05', 'held_for_review', ['PRICE_OUT_OF_TOLERANCE']], // +7%
  ['DOC-06', 'held_for_review', ['PRICE_OUT_OF_TOLERANCE']], // +15%
  ['DOC-07', 'held_for_review', ['QUANTITY_EXCEEDS_AVAILABLE']],
  ['DOC-09', 'held_for_review', ['MISSING_FIELD']],          // stained quantity
  ['DOC-11', 'rejected', ['PO_NOT_FOUND']],
  ['DOC-12', 'held_for_review', ['UNREADABLE_FIELD']],       // stained PO number
];

for (const [id, outcome, expected] of CASES) {
  test(`${id} -> ${outcome}`, () => {
    const result = run(id);
    assert.equal(result.outcome, outcome);
    assert.deepEqual(codes(result), expected);
  });
}

test('DOC-08 repeats DOC-02 and is rejected as a duplicate', () => {
  const result = run('DOC-08', [{ invoice: invoiceOf('DOC-02'), status: 'auto_pay' }]);
  assert.equal(result.outcome, 'rejected');
  assert.deepEqual(codes(result), ['DUPLICATE_INVOICE']);
});

test('a rejected earlier copy is not a duplicate', () => {
  assert.equal(run('DOC-08', [{ invoice: invoiceOf('DOC-02'), status: 'rejected' }]).outcome, 'auto_pay');
});

test('the price tolerance is a parameter', () => {
  const result = evaluate({ invoice: invoiceOf('DOC-05'), reference, parameters: { price_tolerance: 0.08, analyst_approval_limit: 4000 } });
  assert.equal(result.outcome, 'auto_pay');
});

test('rejections win over holds', () => {
  const invoice = { ...invoiceOf('DOC-05'), invoice_date: '2026-01-01' }; // before the PO, and price +7%
  assert.deepEqual(codes(evaluate({ invoice, reference })), ['INVOICE_BEFORE_PO']);
});

test('a similar description is proposed but held', () => {
  const invoice = invoiceOf('DOC-03');
  invoice.lines[0].description = 'Barista oat drinks 1 L crates of 12';
  assert.deepEqual(codes(evaluate({ invoice, reference })), ['LINE_MATCH_UNCERTAIN']);
});

test('the engine runs only the rules it is given', () => {
  const withoutPrice = RULES.filter((rule) => rule.id !== 'price-tolerance');
  assert.equal(evaluate({ invoice: invoiceOf('DOC-05'), reference, rules: withoutPrice }).outcome, 'auto_pay');
});

test('every rule has an id, a stage, a title and a check function', () => {
  for (const rule of RULES) {
    assert.ok(rule.id && rule.title && typeof rule.check === 'function', rule.id);
    assert.ok(['reject', 'hold'].includes(rule.stage), rule.id);
  }
});
