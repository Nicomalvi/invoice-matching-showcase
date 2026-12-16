import { reason } from '../reason.js';

export default {
  id: 'unreadable-po',
  stage: 'hold',
  title: 'The PO number was legible',
  check({ unreadable }) {
    return unreadable.has('po_references')
      ? [reason('UNREADABLE_FIELD', 'The purchase order number could not be read from the document.')]
      : [];
  },
};
