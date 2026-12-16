// How similar two strings are, from 0 to 1. Same algorithm as Python's
// difflib.SequenceMatcher.ratio() (Ratcliff/Obershelp), which the original backend uses:
// find the longest common block, then repeat on the text left and right of it.

function longestCommonBlock(a, b) {
  let best = { length: 0, aStart: 0, bStart: 0 };
  let previousRow = new Array(b.length + 1).fill(0);
  for (let i = 1; i <= a.length; i++) {
    const row = new Array(b.length + 1).fill(0);
    for (let j = 1; j <= b.length; j++) {
      if (a[i - 1] === b[j - 1]) {
        row[j] = previousRow[j - 1] + 1;
        if (row[j] > best.length) best = { length: row[j], aStart: i - row[j], bStart: j - row[j] };
      }
    }
    previousRow = row;
  }
  return best;
}

function matchingCharacters(a, b) {
  if (!a.length || !b.length) return 0;
  const block = longestCommonBlock(a, b);
  if (block.length === 0) return 0;
  return block.length
    + matchingCharacters(a.slice(0, block.aStart), b.slice(0, block.bStart))
    + matchingCharacters(a.slice(block.aStart + block.length), b.slice(block.bStart + block.length));
}

export function similarity(a, b) {
  const total = a.length + b.length;
  return total === 0 ? 1 : (2 * matchingCharacters(a, b)) / total;
}
