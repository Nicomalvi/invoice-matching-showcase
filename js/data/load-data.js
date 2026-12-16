// Loads the bundled JSON files. Swap the files in /data to demo other suppliers, POs or invoices.
import { ReferenceData } from '../domain/reference-data.js';

const getJson = async (path) => {
  const response = await fetch(path);
  if (!response.ok) throw new Error(`Could not load ${path} (${response.status})`);
  return response.json();
};

export async function loadData(baseUrl = './data') {
  const [suppliers, purchaseOrders, goodsReceivedNotes, samples] = await Promise.all([
    getJson(`${baseUrl}/suppliers.json`),
    getJson(`${baseUrl}/purchase_orders.json`),
    getJson(`${baseUrl}/goods_received_notes.json`),
    getJson(`${baseUrl}/sample-invoices.json`),
  ]);
  return {
    reference: new ReferenceData({ suppliers, purchaseOrders, goodsReceivedNotes }),
    samples,
  };
}
