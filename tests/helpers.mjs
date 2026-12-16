// Shared setup for the tests: loads the bundled data from disk and builds a fresh app in memory.
import fs from 'node:fs';
import { ReferenceData } from '../js/domain/reference-data.js';
import { createStore } from '../js/state/store.js';
import { createMemoryStorage } from '../js/state/storage.js';
import { createInitialState } from '../js/state/initial-state.js';
import { createServices } from '../js/services/index.js';
import { findUser } from '../js/auth/users.js';

const read = (name) => JSON.parse(fs.readFileSync(new URL(`../data/${name}`, import.meta.url)));

export const reference = new ReferenceData({
  suppliers: read('suppliers.json'),
  purchaseOrders: read('purchase_orders.json'),
  goodsReceivedNotes: read('goods_received_notes.json'),
});
export const samples = read('sample-invoices.json');
export const sample = (id) => samples.find((s) => s.id === id);
export const invoiceOf = (id) => structuredClone(sample(id).extraction.invoice);

export function createTestApp() {
  const store = createStore({ initialState: createInitialState, storage: createMemoryStorage() });
  const extractor = { name: 'test', extract: async (s) => ({ documentType: s.extraction.document_type, invoice: structuredClone(s.extraction.invoice) }) };
  const services = createServices({ store, reference, extractor });
  return { store, services, intake: findUser('ingrid'), analyst: findUser('ana'), manager: findUser('marco') };
}
