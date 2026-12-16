// Every sample has its document, so "View document" never leads to a missing file.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { samples } from './helpers.mjs';

test('every sample has its document in data/invoices', () => {
  const missing = samples.map((s) => s.file_name)
    .filter((name) => !fs.existsSync(new URL(`../data/invoices/${name}`, import.meta.url)));
  assert.deepEqual(missing, []);
});
