import { reason } from '../reason.js';

// Header fields that must be readable for the invoice to be evaluated. The model never guesses:
// a field it could not read arrives empty and a person looks at it.
export const KEY_FIELDS = ['supplier_tax_id', 'invoice_number', 'invoice_date', 'currency'];

export default {
  id: 'missing-key-fields',
  stage: 'hold',
  title: 'Key header fields were read',
  check({ invoice }) {
    return KEY_FIELDS
      .filter((field) => invoice[field] == null || invoice[field] === '')
      .map((field) => reason('MISSING_FIELD', `Could not read '${field}' from the document.`));
  },
};
