// The rule engine. It does not know any rule by name: it runs whatever rules it is given,
// stage by stage. Precedence:
//   any rejection reason -> "rejected"
//   else any hold reason -> "held_for_review"
//   else                 -> "auto_pay"
// Every reason of the deciding stage is reported, not just the first one.

import { buildContext } from './context.js';
import { RULES } from './rules/index.js';

export const DEFAULT_PARAMETERS = Object.freeze({ price_tolerance: 0.03, analyst_approval_limit: 4000 });

const STAGES = [
  { stage: 'reject', outcome: 'rejected' },
  { stage: 'hold', outcome: 'held_for_review' },
];

export function evaluate({ invoice, reference, previousInvoices = [], parameters = DEFAULT_PARAMETERS, rules = RULES }) {
  const context = buildContext({ invoice, reference, previousInvoices, parameters });

  for (const { stage, outcome } of STAGES) {
    const reasons = rules
      .filter((rule) => rule.stage === stage)
      .flatMap((rule) => rule.check(context));
    if (reasons.length) return { outcome, reasons };
  }
  return { outcome: 'auto_pay', reasons: [] };
}
