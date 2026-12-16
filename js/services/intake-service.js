// The automatic pipeline for one upload: register -> extract -> evaluate.
// Each step is saved before the next one starts, so a failure still leaves a record.

import { can } from '../auth/permissions.js';
import { appendEvent } from '../state/audit-log.js';
import { createInvoiceRecord, findInvoice, updateInvoice } from '../state/invoices.js';
import { ActionError, requireCapability } from './action-error.js';
import { recordEvaluation } from './evaluation.js';

export function createIntakeService({ store, reference, extractor }) {
  async function upload(sample, user) {
    requireCapability(can, user, 'upload', 'upload_forbidden', 'Only intake users upload invoices.');

    // 1. Register the upload
    let id;
    store.update((state) => {
      const record = createInvoiceRecord(state, { sample, user });
      id = record.id;
      return {
        ...state,
        nextInvoiceId: state.nextInvoiceId + 1,
        invoices: [...state.invoices, record],
        audit: appendEvent(state.audit, { invoiceId: id, type: 'uploaded', actor: user.id, details: { file_name: sample.file_name } }),
      };
    });

    // 2. Extract the data
    let extraction;
    try {
      extraction = await extractor.extract(sample);
    } catch (error) {
      store.update((state) => ({
        ...updateInvoice(state, id, (r) => ({ ...r, status: 'extraction_failed' })),
        audit: appendEvent(state.audit, { invoiceId: id, type: 'extraction_failed', actor: 'system', details: { error: error.message } }),
      }));
      throw new ActionError('extraction_failed', 'The document could not be read. Try again.');
    }

    store.update((state) => ({
      ...updateInvoice(state, id, (r) => ({
        ...r,
        documentType: extraction.documentType,
        extracted: extraction.invoice,
        status: extraction.invoice ? r.status : 'not_invoice',
      })),
      audit: appendEvent(state.audit, {
        invoiceId: id,
        type: 'extracted',
        actor: 'system',
        details: { extractor: extractor.name, document_type: extraction.documentType, unreadable_fields: extraction.invoice?.unreadable_fields ?? [] },
      }),
    }));

    // 3. Evaluate (only invoices)
    if (extraction.invoice) {
      store.update((state) => recordEvaluation(state, { reference, record: findInvoice(state, id), trigger: 'upload', actor: user.id }));
    }
    return findInvoice(store.getState(), id);
  }

  return { upload };
}
