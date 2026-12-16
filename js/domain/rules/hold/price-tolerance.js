import { reason } from '../reason.js';
import { toNumber } from '../../money.js';

// The tolerance is a rule parameter the AP manager can change (default 3%).
export default {
  id: 'price-tolerance',
  stage: 'hold',
  title: 'Unit prices are within the tolerance',
  usesParameter: 'price_tolerance',
  check({ lines, parameters }) {
    const tolerance = Number(parameters.price_tolerance);
    const reasons = [];
    for (const { line, number, match } of lines) {
      const price = toNumber(line.unit_price);
      if (!match || price === null) continue;
      const poPrice = Number(match.poLine.unit_price);
      const change = (price - poPrice) / poPrice;
      if (Math.abs(change) > tolerance + 1e-12) {
        const sign = change >= 0 ? '+' : '';
        reasons.push(reason('PRICE_OUT_OF_TOLERANCE',
          `Line ${number}: unit price ${line.unit_price} vs PO ${poPrice.toFixed(2)} `
          + `(${sign}${(change * 100).toFixed(2)}%), tolerance is ±${+(tolerance * 100).toFixed(4)}%.`));
      }
    }
    return reasons;
  },
};
