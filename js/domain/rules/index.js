// The rule registry: the only place that decides which rules run and in what order.
// To add a rule, write a file like the ones below and add it to the list.
// To switch one off, remove it from the list. The engine and the UI pick up the change.
//
// A rule is a plain object:
//   { id, stage: 'reject' | 'hold', title, check(context) -> [{ code, message }] }

import noPoReference from './reject/no-po-reference.js';
import poNotFound from './reject/po-not-found.js';
import supplierMismatch from './reject/supplier-mismatch.js';
import invoiceBeforePo from './reject/invoice-before-po.js';
import duplicateInvoice from './reject/duplicate-invoice.js';

import missingKeyFields from './hold/missing-key-fields.js';
import unreadablePo from './hold/unreadable-po.js';
import supplierInactive from './hold/supplier-inactive.js';
import currencyMismatch from './hold/currency-mismatch.js';
import poClosed from './hold/po-closed.js';
import amountsAddUp from './hold/amounts-add-up.js';
import noLines from './hold/no-lines.js';
import lineUnmatched from './hold/line-unmatched.js';
import lineMatchUncertain from './hold/line-match-uncertain.js';
import lineValuesRead from './hold/line-values-read.js';
import priceTolerance from './hold/price-tolerance.js';
import quantityAvailable from './hold/quantity-available.js';
import sameAmountAndDate from './hold/same-amount-and-date.js';

export const RULES = [
  // Rejections: checked first. Any of them rejects the invoice, whatever the amounts.
  noPoReference,
  poNotFound,
  supplierMismatch,
  invoiceBeforePo,
  duplicateInvoice,

  // Holds: checked only when nothing rejected the invoice.
  missingKeyFields,
  unreadablePo,
  supplierInactive,
  currencyMismatch,
  poClosed,
  amountsAddUp,
  noLines,
  lineUnmatched,
  lineMatchUncertain,
  lineValuesRead,
  priceTolerance,
  quantityAvailable,
  sameAmountAndDate,
];
