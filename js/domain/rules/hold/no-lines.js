import { reason } from '../reason.js';

export default {
  id: 'no-lines',
  stage: 'hold',
  title: 'The invoice has readable lines',
  check({ purchaseOrders, lines }) {
    if (!purchaseOrders.length || lines.length) return [];
    return [reason('NO_LINES', 'The invoice has no readable lines.')];
  },
};
