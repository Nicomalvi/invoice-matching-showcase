// The procurement data the invoices are matched against: suppliers, purchase orders (POs)
// and goods received notes (GRNs). It is read-only: nothing in the app can change it.

export class ReferenceData {
  constructor({ suppliers, purchaseOrders, goodsReceivedNotes }) {
    this.suppliers = new Map(suppliers.map((s) => [s.supplier_id, s]));
    this.purchaseOrders = new Map(purchaseOrders.map((po) => [po.po_number, po]));
    this.grns = goodsReceivedNotes;
  }

  findPurchaseOrder(poNumber) {
    return this.purchaseOrders.get(String(poNumber).trim().toUpperCase()) ?? null;
  }

  supplier(supplierId) {
    return this.suppliers.get(supplierId) ?? null;
  }

  /** GRNs that belong to a PO. */
  grnsFor(poNumber) {
    return this.grns.filter((grn) => grn.po_number === poNumber);
  }

  /** Units received for one PO line, summed across all its GRNs. */
  receivedQuantity(poNumber, lineNumber) {
    let total = 0;
    for (const grn of this.grnsFor(poNumber)) {
      for (const line of grn.lines) {
        if (line.po_line_number === lineNumber) total += Number(line.quantity_received);
      }
    }
    return total;
  }
}
