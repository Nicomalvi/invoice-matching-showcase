import { reason } from '../reason.js';

export default {
  id: 'line-unmatched',
  stage: 'hold',
  title: 'Every line matches a PO line',
  check({ purchaseOrders, lines }) {
    if (!purchaseOrders.length) return [];
    return lines
      .filter(({ match }) => match === null)
      .map(({ line, number }) => reason('LINE_UNMATCHED',
        `Line ${number}${line.description ? ` ('${line.description}')` : ''}: could not be matched to a single PO line.`));
  },
};
