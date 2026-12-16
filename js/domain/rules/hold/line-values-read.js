import { reason } from '../reason.js';
import { toNumber } from '../../money.js';

// Price and quantity of every matched line must be readable before they can be checked.
export default {
  id: 'line-values-read',
  stage: 'hold',
  title: 'Price and quantity of each line were read',
  check({ lines }) {
    const reasons = [];
    for (const { line, number, match } of lines) {
      if (!match) continue;
      if (toNumber(line.unit_price) === null) reasons.push(reason('MISSING_FIELD', `Line ${number}: could not read the unit price.`));
      if (toNumber(line.quantity) === null) reasons.push(reason('MISSING_FIELD', `Line ${number}: could not read the quantity.`));
    }
    return reasons;
  },
};
