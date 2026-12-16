// Runs the rule engine on one invoice and records the result: a new evaluation on the record
// (older ones are kept) and an audit event. Shared by intake and review.

import { evaluate } from '../domain/engine.js';
import { RULES } from '../domain/rules/index.js';
import { appendEvent } from '../state/audit-log.js';
import { currentParameters, previousInvoices, updateInvoice } from '../state/invoices.js';

export const activeRules = (state) => RULES.filter((rule) => !state.disabledRules.includes(rule.id));

/** Evaluate without recording anything (used to re-check quantities at approval). */
export function evaluateInState(state, reference, record) {
  return evaluate({
    invoice: record.extracted,
    reference,
    previousInvoices: previousInvoices(state, record.id),
    parameters: currentParameters(state),
    rules: activeRules(state),
  });
}

/** Returns the next state, with the evaluation and its audit event added. */
export function recordEvaluation(state, { reference, record, trigger, actor }) {
  const parameters = currentParameters(state);
  const result = evaluateInState(state, reference, record);
  const evaluation = { ...result, parameters, trigger, at: new Date().toISOString() };

  let next = updateInvoice(state, record.id, (invoice) => ({
    ...invoice,
    status: result.outcome,
    evaluations: [...invoice.evaluations, evaluation],
  }));
  next = {
    ...next,
    audit: appendEvent(next.audit, {
      invoiceId: record.id,
      type: trigger === 'upload' ? 'evaluated' : 're_evaluated',
      actor: 'system',
      details: {
        trigger,
        requested_by: actor,
        outcome: result.outcome,
        reason_codes: result.reasons.map((r) => r.code),
        parameters: { price_tolerance: parameters.price_tolerance, analyst_approval_limit: parameters.analyst_approval_limit },
        rules_off: state.disabledRules,
      },
    }),
  };
  return next;
}
