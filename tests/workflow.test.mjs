// The human review workflow: roles, escalation, corrections and the audit trail.
import test from 'node:test';
import assert from 'node:assert/strict';
import { createTestApp, sample } from './helpers.mjs';
import { findInvoice } from '../js/state/invoices.js';

const upload = (app, id) => app.services.intake.upload(sample(id), app.intake);
const status = (app, record) => findInvoice(app.store.getState(), record.id).status;

test('only intake uploads', async () => {
  const app = createTestApp();
  await assert.rejects(app.services.intake.upload(sample('DOC-01'), app.analyst), /Only intake/);
});

test('upload runs the whole pipeline and records each step', async () => {
  const app = createTestApp();
  const record = await upload(app, 'DOC-01');
  assert.equal(record.status, 'auto_pay');
  const types = app.store.getState().audit.map((e) => e.type);
  assert.deepEqual(types, ['uploaded', 'extracted', 'evaluated']);
});

test('a quotation gets no outcome', async () => {
  const app = createTestApp();
  assert.equal((await upload(app, 'DOC-10')).status, 'not_invoice');
});

test('the second copy of an invoice is rejected', async () => {
  const app = createTestApp();
  await upload(app, 'DOC-02');
  assert.equal((await upload(app, 'DOC-08')).status, 'rejected');
});

test('a decision needs a comment', async () => {
  const app = createTestApp();
  const record = await upload(app, 'DOC-05');
  assert.throws(() => app.services.review.decide(record.id, app.analyst, { action: 'approve', comment: ' ' }), /comment/);
});

test('an analyst approves below the limit', async () => {
  const app = createTestApp();
  const record = await upload(app, 'DOC-05'); // 2,447.95
  app.services.review.decide(record.id, app.analyst, { action: 'approve', comment: 'Price rise agreed by phone' });
  assert.equal(status(app, record), 'approved');
});

test('above the limit an analyst approval goes to the manager', async () => {
  const app = createTestApp();
  const record = await upload(app, 'DOC-06'); // 8,219.14
  app.services.review.decide(record.id, app.analyst, { action: 'approve', comment: 'OK' });
  assert.equal(status(app, record), 'pending_manager_approval');
  assert.throws(() => app.services.review.decide(record.id, app.analyst, { action: 'approve', comment: 'again' }), /manager/);
  app.services.review.decide(record.id, app.manager, { action: 'approve', comment: 'Confirmed' });
  assert.equal(status(app, record), 'approved');
});

test('lowering the total with a correction does not avoid the manager', async () => {
  const app = createTestApp();
  const record = await upload(app, 'DOC-06');
  const corrected = { ...findInvoice(app.store.getState(), record.id).extracted, total_amount: '100.00' };
  app.services.review.correct(record.id, app.analyst, corrected);
  app.services.review.decide(record.id, app.analyst, { action: 'approve', comment: 'OK' });
  assert.equal(status(app, record), 'pending_manager_approval');
});

test('a correction re-runs the rules and keeps the old evaluation', async () => {
  const app = createTestApp();
  const record = await upload(app, 'DOC-09'); // stained quantity
  const data = structuredClone(findInvoice(app.store.getState(), record.id).extracted);
  data.lines[0].quantity = '85';
  app.services.review.correct(record.id, app.analyst, data);
  const after = findInvoice(app.store.getState(), record.id);
  assert.equal(after.status, 'auto_pay');
  assert.equal(after.evaluations.length, 2);
});

test('no corrections after a person decided', async () => {
  const app = createTestApp();
  const record = await upload(app, 'DOC-05');
  app.services.review.decide(record.id, app.analyst, { action: 'reject', comment: 'Wrong price' });
  assert.throws(() => app.services.review.reEvaluate(record.id, app.analyst), /already decided/);
});

test('only a manager changes a final decision', async () => {
  const app = createTestApp();
  const record = await upload(app, 'DOC-05');
  app.services.review.decide(record.id, app.analyst, { action: 'reject', comment: 'Wrong price' });
  assert.throws(() => app.services.review.decide(record.id, app.analyst, { action: 'approve', comment: 'oops' }), /only a manager/);
  app.services.review.decide(record.id, app.manager, { action: 'approve', comment: 'Price was agreed' });
  assert.equal(status(app, record), 'approved');
});

test('approval re-checks quantities so goods are not paid twice', async () => {
  const app = createTestApp();
  // Two invoices for the same 30 packs of gift boxes, both held for price: approving both would pay 60 packs.
  const first = await upload(app, 'DOC-05');
  const copy = structuredClone(sample('DOC-05'));
  copy.extraction.invoice.invoice_number = 'TP/0695';
  copy.extraction.invoice.invoice_date = '2026-04-03';
  const second = await app.services.intake.upload(copy, app.intake);
  app.services.review.decide(first.id, app.analyst, { action: 'approve', comment: 'OK' });
  assert.throws(() => app.services.review.decide(second.id, app.analyst, { action: 'approve', comment: 'OK' }), /available/);
  assert.ok(app.store.getState().audit.some((e) => e.type === 'approval_blocked'));
});

test('only the manager changes parameters, and each change is recorded', () => {
  const app = createTestApp();
  assert.throws(() => app.services.settings.changeParameters(app.analyst, { price_tolerance: 0.05, analyst_approval_limit: 4000 }), /manager/);
  app.services.settings.changeParameters(app.manager, { price_tolerance: 0.05, analyst_approval_limit: 8000 });
  const state = app.store.getState();
  assert.equal(state.parameterVersions.length, 2);
  assert.equal(state.audit.at(-1).type, 'rule_parameters_changed');
});

test('audit events cannot be modified', async () => {
  const app = createTestApp();
  await upload(app, 'DOC-01');
  const event = app.store.getState().audit[0];
  assert.throws(() => { 'use strict'; event.type = 'changed'; });
});
