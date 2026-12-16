// Pure helpers to read and change invoice records inside the state.
//
// One record:
// { id, sampleId, fileName, uploadedBy, uploadedAt,
//   status,          // received | not_invoice | auto_pay | rejected | held_for_review
//                    // | pending_manager_approval | approved | credit_note_requested
//   documentType,    // "invoice", "quotation", ... (null while reading)
//   extracted,       // the invoice data as the model read it (or as corrected)
//   evaluations: [{ outcome, reasons, parameters, trigger, at }] }   // newest last

export function createInvoiceRecord(state, { sample, user }) {
  return {
    id: state.nextInvoiceId,
    sampleId: sample.id,
    fileName: sample.file_name,
    uploadedBy: user.id,
    uploadedAt: new Date().toISOString(),
    status: 'received',
    documentType: null,
    extracted: null,
    evaluations: [],
  };
}

export const findInvoice = (state, id) => state.invoices.find((invoice) => invoice.id === id) ?? null;

/** Returns a new state with one invoice changed. */
export function updateInvoice(state, id, change) {
  return { ...state, invoices: state.invoices.map((invoice) => (invoice.id === id ? change(invoice) : invoice)) };
}

/** Every other invoice with data, as the rule engine expects them: [{ invoice, status }]. */
export function previousInvoices(state, excludeId) {
  return state.invoices
    .filter((record) => record.id !== excludeId && record.extracted)
    .map((record) => ({ invoice: record.extracted, status: record.status }));
}

export const latestEvaluation = (record) => record.evaluations.at(-1) ?? null;

export const currentParameters = (state) => state.parameterVersions.at(-1);
