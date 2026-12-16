import { reason } from '../reason.js';

// A merely similar description is proposed, never trusted: a person confirms it.
export default {
  id: 'line-match-uncertain',
  stage: 'hold',
  title: 'No line is matched only by a similar description',
  check({ lines }) {
    return lines
      .filter(({ match }) => match?.method === 'fuzzy')
      .map(({ line, number, match }) => reason('LINE_MATCH_UNCERTAIN',
        `Line ${number} ('${line.description}') looks like ${match.po.po_number} line ${match.poLine.line_number} `
        + `('${match.poLine.description}'), ${Math.round(match.similarity * 100)}% similar. `
        + 'Confirm it by setting the PO line on the invoice line.'));
  },
};
