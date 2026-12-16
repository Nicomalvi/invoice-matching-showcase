// Finds the PO line an invoice line refers to. Strongest evidence first:
//   1. the PO line number printed on the invoice
//   2. the item code printed on the invoice
//   3. the description, equal after normalisation
//   4. the description, merely similar -> method "fuzzy" (a person must confirm it)
// Returns null when nothing matches, when a step finds several candidates, or when a printed
// number/code points to one PO line but the description clearly names another.

import { looseDescription, normalizeDescription, normalizeItemCode } from './normalize.js';
import { similarity } from './similarity.js';

export const FUZZY_MIN_SIMILARITY = 0.85; // how similar a fuzzy match must be
export const FUZZY_MIN_MARGIN = 0.05;     // ...and how much better than the second best

const onlyOne = (candidates) => (candidates.length === 1 ? candidates[0] : null);
const result = (candidate, method, score = 1) => ({ po: candidate.po, poLine: candidate.poLine, method, similarity: score });

export function matchLine(line, purchaseOrders) {
  const allLines = purchaseOrders.flatMap((po) => po.lines.map((poLine) => ({ po, poLine })));

  // What the description says: used as step 3 and to cross-check steps 1 and 2
  let byDescription = [];
  if (line.description) {
    const wanted = normalizeDescription(line.description);
    byDescription = allLines.filter((c) => normalizeDescription(c.poLine.description) === wanted);
    if (byDescription.length === 0) {
      const loose = looseDescription(line.description);
      byDescription = allLines.filter((c) => looseDescription(c.poLine.description) === loose);
    }
  }
  const described = onlyOne(byDescription);
  const confirmed = (candidate, method) => (described && described !== candidate ? null : result(candidate, method));

  // 1. Printed PO line number
  if (line.po_line_reference != null) {
    const found = onlyOne(allLines.filter((c) => c.poLine.line_number === Number(line.po_line_reference)));
    if (found) return confirmed(found, 'po_line_reference');
  }

  // 2. Printed item code
  if (line.item_code) {
    const code = normalizeItemCode(line.item_code);
    const found = onlyOne(allLines.filter((c) => normalizeItemCode(c.poLine.item_code) === code));
    if (found) return confirmed(found, 'item_code');
  }

  // 3. Same description. Several equal descriptions is ambiguous: no guessing.
  if (byDescription.length) return described ? result(described, 'description') : null;

  // 4. Similar description: proposed, never trusted on its own
  if (!line.description || allLines.length === 0) return null;
  const loose = looseDescription(line.description);
  const scored = allLines
    .map((c) => ({ ...c, score: similarity(loose, looseDescription(c.poLine.description)) }))
    .sort((a, b) => b.score - a.score);
  const [best, runnerUp] = scored;
  const margin = best.score - (runnerUp?.score ?? 0);
  if (best.score >= FUZZY_MIN_SIMILARITY && margin >= FUZZY_MIN_MARGIN) {
    return result(best, 'fuzzy', Math.round(best.score * 100) / 100);
  }
  return null;
}
