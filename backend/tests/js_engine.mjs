// Used by test_js_parity.py: runs the demo's JavaScript engine on the cases it receives as JSON.
import fs from 'node:fs';
import { DEFAULT_PARAMETERS, evaluate } from '../../js/domain/engine.js';
import { ReferenceData } from '../../js/domain/reference-data.js';

const read = (name) => JSON.parse(fs.readFileSync(new URL(`../../data/${name}`, import.meta.url), 'utf8'));
const reference = new ReferenceData({
  suppliers: read('suppliers.json'),
  purchaseOrders: read('purchase_orders.json'),
  goodsReceivedNotes: read('goods_received_notes.json'),
});

const cases = JSON.parse(fs.readFileSync(0, 'utf8'));
const results = cases.map(({ invoice, previousInvoices }) => {
  const { outcome, reasons } = evaluate({ invoice, reference, previousInvoices });
  return { outcome, codes: reasons.map((reason) => reason.code) };
});
process.stdout.write(JSON.stringify({ parameters: DEFAULT_PARAMETERS, results }));
