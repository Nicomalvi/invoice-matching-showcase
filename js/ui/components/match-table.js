// The three-way match, line by line: what was invoiced, what the PO says, what was received.
// It reuses the domain's line matcher, so the table always agrees with the engine.
import { html } from '../dom.js';
import { buildContext } from '../../domain/context.js';
import { toNumber } from '../../domain/money.js';
import { money, quantity, signedPercent } from '../format.js';
import { t } from '../../i18n/i18n.js';

export function matchTable({ invoice, reference, parameters }) {
  const context = buildContext({ invoice, reference, parameters });
  if (!context.purchaseOrders.length) {
    return html`<p class="muted">${t('match.noPo')}</p>`;
  }
  const tolerance = Number(parameters.price_tolerance);

  const rows = context.lines.map(({ line, number, match }) => {
    if (!match) {
      return html`<tr class="is-bad"><td>${number}</td><td>${line.description ?? '—'}</td>
        <td class="num">${quantity(line.quantity)}</td><td class="num">${money(line.unit_price)}</td>
        <td colspan="3">${t('match.noLine')}</td></tr>`;
    }
    const price = toNumber(line.unit_price);
    const poPrice = Number(match.poLine.unit_price);
    const change = price === null ? null : (price - poPrice) / poPrice;
    const priceBad = change !== null && Math.abs(change) > tolerance + 1e-12;
    const received = reference.receivedQuantity(match.po.po_number, match.poLine.line_number);
    const qty = toNumber(line.quantity);
    const qtyBad = qty === null || qty > received;
    const info = t('match.lineInfo', { po: match.po.po_number, line: match.poLine.line_number, method: t(`match.method.${match.method}`) });

    return html`<tr class="${match.method === 'fuzzy' ? 'is-warn' : ''}">
      <td>${number}</td>
      <td>${line.description ?? '—'}<small>${info}</small></td>
      <td class="num ${qtyBad ? 'flag' : ''}">${quantity(line.quantity)}</td>
      <td class="num ${priceBad ? 'flag' : ''}">${money(line.unit_price)}</td>
      <td class="num">${money(poPrice)}<small class="${priceBad ? 'flag-text' : ''}">${change === null ? '' : signedPercent(change)}</small></td>
      <td class="num">${match.poLine.quantity_ordered}</td>
      <td class="num ${qtyBad ? 'flag' : ''}">${received}</td>
    </tr>`;
  });

  return html`
    <div class="scroll">
      <table class="match">
        <thead>
          <tr><th rowspan="2">${t('match.number')}</th><th rowspan="2">${t('match.invoiceLine')}</th>
              <th colspan="2" class="group group--invoice">${t('match.invoiced')}</th>
              <th colspan="2" class="group group--po">${t('match.purchaseOrder')}</th>
              <th class="group group--grn">${t('match.goodsReceived')}</th></tr>
          <tr><th class="num">${t('match.qty')}</th><th class="num">${t('match.price')}</th><th class="num">${t('match.price')}</th>
              <th class="num">${t('match.ordered')}</th><th class="num">${t('match.received')}</th></tr>
        </thead>
        <tbody>${rows}</tbody>
      </table>
    </div>`;
}
