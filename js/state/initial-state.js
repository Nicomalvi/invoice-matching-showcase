// The shape of everything the demo remembers. This replaces the database of the original app.
import { DEFAULT_PARAMETERS } from '../domain/engine.js';

export const STATE_VERSION = 2; // raise it when the bundled data changes, so old saved demos are dropped

export function createInitialState() {
  return {
    version: STATE_VERSION,
    currentUserId: 'ingrid',
    selectedInvoiceId: null,
    nextInvoiceId: 1,
    invoices: [],           // see state/invoices.js for one record
    audit: [],              // append-only, see state/audit-log.js
    parameterVersions: [    // newest last; the last one is in force
      { ...DEFAULT_PARAMETERS, changed_by: 'system', changed_at: null },
    ],
    disabledRules: [],      // rule ids switched off in the rules section
  };
}
