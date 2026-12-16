import { reason } from '../reason.js';
import { closeTo, roundCents, toNumber } from '../../money.js';

// The printed amounts must agree with each other. A difference usually means a misread digit.
// Each check runs only when every value it needs was read.
export default {
  id: 'amounts-add-up',
  stage: 'hold',
  title: 'The printed amounts add up',
  check({ invoice }) {
    const reasons = [];
    const lines = invoice.lines ?? [];

    lines.forEach((line, index) => {
      const [quantity, price, total] = [line.quantity, line.unit_price, line.line_total].map(toNumber);
      if (quantity === null || price === null || total === null) return;
      const expected = roundCents(quantity * price);
      if (!closeTo(expected, total)) {
        reasons.push(reason('AMOUNTS_DO_NOT_ADD_UP',
          `Line ${index + 1}: ${line.quantity} x ${line.unit_price} = ${expected.toFixed(2)}, but the line total reads ${line.line_total}.`));
      }
    });

    const lineTotals = lines.map((line) => toNumber(line.line_total));
    const subtotal = toNumber(invoice.subtotal);
    if (lines.length && subtotal !== null && lineTotals.every((t) => t !== null)) {
      const sum = roundCents(lineTotals.reduce((a, b) => a + b, 0));
      if (!closeTo(sum, subtotal, 0.01 * lineTotals.length)) { // one cent of rounding per line
        reasons.push(reason('AMOUNTS_DO_NOT_ADD_UP', `The lines add up to ${sum.toFixed(2)}, but the subtotal reads ${invoice.subtotal}.`));
      }
    }

    const tax = toNumber(invoice.tax_amount);
    const total = toNumber(invoice.total_amount);
    if (subtotal !== null && tax !== null && total !== null && !closeTo(subtotal + tax, total)) {
      reasons.push(reason('AMOUNTS_DO_NOT_ADD_UP',
        `Subtotal ${invoice.subtotal} + tax ${invoice.tax_amount} = ${roundCents(subtotal + tax).toFixed(2)}, but the total reads ${invoice.total_amount}.`));
    }
    return reasons;
  },
};
