// What AP analysts and managers do with an invoice: correct the data, re-run the rules and decide.
// Port of the review rules of the original backend (api/review.py).

import { can } from '../auth/permissions.js';
import { toNumber } from '../domain/money.js';
import { appendEvent, eventsFor, lastEventOfType } from '../state/audit-log.js';
import { currentParameters, findInvoice, updateInvoice } from '../state/invoices.js';
import { ActionError, requireCapability } from './action-error.js';
import { evaluateInState, recordEvaluation } from './evaluation.js';

export const BASE_CURRENCY = 'EUR';

// The status each human action leads to
const ACTION_STATUS = { approve: 'approved', reject: 'rejected', request_credit_note: 'credit_note_requested' };
// Decisions that close the case: only a manager may change them
const FINAL_STATUSES = new Set(['approved', 'rejected']);

/** Every version the invoice data ever had: current, plus before/after of each correction. */
function dataVersions(state, record) {
  const versions = record.extracted ? [record.extracted] : [];
  for (const event of eventsFor(state.audit, record.id)) {
    if (event.type === 'extraction_corrected') versions.push(event.details.previous, event.details.corrected);
  }
  return versions;
}

/** Why an analyst's approval must go to the manager. Empty when the analyst may approve alone.
 *  The highest total ever seen counts, so lowering it with a correction cannot avoid the manager. */
export function escalationReasons(state, record) {
  const limit = Number(currentParameters(state).analyst_approval_limit);
  const versions = dataVersions(state, record);
  const reasons = []; // [{ code, vars, text }]: code and vars for the interface, text for the record
  const totals = versions.map((v) => toNumber(v.total_amount)).filter((t) => t !== null);
  if (totals.length && Math.max(...totals) > limit) {
    const vars = { total: Math.max(...totals).toFixed(2), limit };
    reasons.push({ code: 'over_limit', vars, text: `Highest total seen ${vars.total} exceeds the analyst limit ${limit} ${BASE_CURRENCY}.` });
  }
  const otherCurrencies = [...new Set(versions.map((v) => (v.currency ?? '').trim().toUpperCase()))].filter((c) => c !== BASE_CURRENCY);
  if (otherCurrencies.length) {
    const vars = { currencies: otherCurrencies.map((c) => c || '?').join(', ') };
    reasons.push({ code: 'currency', vars, text: `Currency ${vars.currencies} is not ${BASE_CURRENCY}: the limit cannot be checked without an exchange rate.` });
  }
  return reasons;
}

export const lastHumanDecision = (state, record) => lastEventOfType(state.audit, record.id, 'human_decision');

/** Corrections and re-evaluations only before a person has decided: both re-run the rules
 *  and would silently replace an approval, a rejection or a pending request. */
function ensureCanReEvaluate(state, record) {
  if (!record.extracted) throw new ActionError('no_data', 'This record has no invoice data.');
  if (record.status === 'pending_manager_approval') {
    throw new ActionError('waiting_manager', 'This invoice is waiting for the manager, so its data cannot be changed or re-evaluated.');
  }
  if (lastHumanDecision(state, record)) {
    throw new ActionError('already_decided', 'A person has already decided on this invoice, so its data cannot be changed or re-evaluated.');
  }
}

export function createReviewService({ store, reference }) {
  const get = (id) => {
    const record = findInvoice(store.getState(), id);
    if (!record) throw new ActionError('not_found', 'Invoice not found.');
    return record;
  };

  function reEvaluate(id, user) {
    requireCapability(can, user, 're_evaluate', 'staff_only', 'Only AP staff can re-evaluate an invoice.');
    const record = get(id);
    ensureCanReEvaluate(store.getState(), record);
    store.update((state) => recordEvaluation(state, { reference, record, trigger: 'manual', actor: user.id }));
  }

  function correct(id, user, corrected) {
    requireCapability(can, user, 'correct', 'staff_only', 'Only AP staff can correct invoice data.');
    const record = get(id);
    ensureCanReEvaluate(store.getState(), record);

    store.update((state) => {
      let next = updateInvoice(state, id, (r) => ({ ...r, extracted: corrected }));
      next = {
        ...next,
        audit: appendEvent(next.audit, {
          invoiceId: id, type: 'extraction_corrected', actor: user.id,
          details: { previous: record.extracted, corrected },
        }),
      };
      return recordEvaluation(next, { reference, record: findInvoice(next, id), trigger: 'correction', actor: user.id });
    });
  }

  function decide(id, user, { action, comment }) {
    requireCapability(can, user, 'decide', 'staff_only', 'Only AP staff can decide on an invoice.');
    comment = (comment ?? '').trim();
    if (!comment) throw new ActionError('comment_required', 'A comment is required for every decision.');

    const state = store.getState();
    const record = get(id);
    const isManager = can(user, 'resolve_escalation');
    if (!record.extracted) throw new ActionError('no_data', 'This record has no invoice data.');
    if (record.status === 'pending_manager_approval' && !isManager) throw new ActionError('manager_only_resolve', 'Only a manager can resolve this approval request.');

    const add = (s, type, details) => ({ ...s, audit: appendEvent(s.audit, { invoiceId: id, type, actor: user.id, details }) });
    const setStatus = (s, status) => updateInvoice(s, id, (r) => ({ ...r, status }));

    // A manager sends an escalated request back to the analyst queue
    if (action === 'return_to_review') {
      if (!isManager) throw new ActionError('manager_only_return', 'Only a manager can return a request to review.');
      if (record.status !== 'pending_manager_approval') throw new ActionError('only_escalated_return', 'Only an escalated request can be returned to review.');
      store.update((s) => add(setStatus(s, 'held_for_review'), 'manager_request_returned', { comment }));
      return;
    }

    // Repeating a decision changes nothing; reversing a final one is a manager's call
    const previous = lastHumanDecision(state, record);
    if (previous && previous.details.to_status === ACTION_STATUS[action] && record.status === ACTION_STATUS[action]) {
      throw new ActionError('already_status', `This invoice is already ${record.status.replaceAll('_', ' ')}.`, { status: record.status });
    }
    const changesFinal = previous && FINAL_STATUSES.has(record.status);
    if (changesFinal && !can(user, 'change_final_decision')) {
      throw new ActionError('final_manager_only', 'This invoice already has a final decision; only a manager can change it.');
    }

    // Only approvals release money, so only approvals escalate
    const escalateBecause = action === 'approve' && !isManager ? escalationReasons(state, record) : [];
    if (escalateBecause.length) {
      store.update((s) => add(setStatus(s, 'pending_manager_approval'), 'manager_approval_requested', {
        comment, from_status: record.status, escalation_reasons: escalateBecause,
      }));
      return;
    }

    // At approval the quantity is checked again, so two invoices cannot use the same goods
    if (action === 'approve') {
      if (toNumber(record.extracted.total_amount) === null) throw new ActionError('no_total', 'Cannot approve an invoice without a readable total.');
      const check = evaluateInState(state, reference, record);
      const quantityIssue = check.reasons.find((r) => r.code === 'QUANTITY_EXCEEDS_AVAILABLE');
      if (quantityIssue) {
        store.update((s) => add(s, 'approval_blocked', { reason: quantityIssue.message, comment }));
        throw new ActionError('quantity_blocked', quantityIssue.message, { detail: quantityIssue.message });
      }
    }

    const toStatus = ACTION_STATUS[action];
    store.update((s) => add(setStatus(s, toStatus), 'human_decision', {
      action, from_status: record.status, to_status: toStatus, comment,
      ...(changesFinal ? { replaces: { action: previous.details.action, actor: previous.actor, at: previous.at } } : {}),
    }));
  }

  return { reEvaluate, correct, decide };
}
