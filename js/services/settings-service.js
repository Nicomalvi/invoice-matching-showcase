// Rule parameters (price tolerance, analyst approval limit) and the rule switches of the demo.
// Every parameter change is a new version with who and when; older evaluations keep the
// values they used. "Re-evaluate" applies the new values to a held invoice.

import { can } from '../auth/permissions.js';
import { appendEvent } from '../state/audit-log.js';
import { currentParameters } from '../state/invoices.js';
import { ActionError, requireCapability } from './action-error.js';

export function createSettingsService({ store }) {
  function changeParameters(user, { price_tolerance, analyst_approval_limit }) {
    requireCapability(can, user, 'change_parameters', 'params_forbidden', 'Only the AP manager can change rule parameters.');
    const values = { price_tolerance: Number(price_tolerance), analyst_approval_limit: Number(analyst_approval_limit) };
    if (!Object.values(values).every((v) => Number.isFinite(v) && v >= 0)) {
      throw new ActionError('params_invalid', 'Parameters must be numbers of zero or more.');
    }
    store.update((state) => {
      const before = currentParameters(state);
      const version = { ...values, changed_by: user.id, changed_at: new Date().toISOString() };
      return {
        ...state,
        parameterVersions: [...state.parameterVersions, version],
        audit: appendEvent(state.audit, {
          type: 'rule_parameters_changed', actor: user.id,
          details: { from: { price_tolerance: before.price_tolerance, analyst_approval_limit: before.analyst_approval_limit }, to: values },
        }),
      };
    });
  }

  /** Demo only: switch a rule on or off to see how the outcome changes. */
  function toggleRule(ruleId) {
    store.update((state) => {
      const off = new Set(state.disabledRules);
      if (off.has(ruleId)) off.delete(ruleId); else off.add(ruleId);
      return { ...state, disabledRules: [...off] };
    });
  }

  return { changeParameters, toggleRule };
}
