import json
from datetime import date
from decimal import Decimal
from pathlib import Path

from pydantic import BaseModel

# reference.py in repo/backend/app/domain/, parents[3] is the root of the repository.
# The browser demo reads the same files.
DEFAULT_DIR = Path(__file__).resolve().parents[3] / "data"


class Supplier(BaseModel):
    supplier_id: str
    legal_name: str
    tax_id: str
    default_currency: str
    status: str
    address: str


class POLine(BaseModel):
    line_number: int
    item_code: str
    description: str
    quantity_ordered: Decimal
    unit_price: Decimal


class PurchaseOrder(BaseModel):
    po_number: str
    supplier_id: str
    po_date: date
    currency: str
    status: str
    lines: list[POLine]


class GRNLine(BaseModel):
    po_line_number: int
    quantity_received: Decimal


class GoodsReceivedNote(BaseModel):
    grn_number: str
    po_number: str
    received_date: date
    lines: list[GRNLine]


class ReferenceData:
    def __init__(self, suppliers, purchase_orders, grns):
        self.suppliers = {s.supplier_id: s for s in suppliers}
        self.purchase_orders = {po.po_number: po for po in purchase_orders}
        self.grns = grns

    def supplier_by_tax_id(self, tax_id: str) -> Supplier | None:
        for supplier in self.suppliers.values():
            if supplier.tax_id == tax_id:
                return supplier
        return None

    def received_quantity(self, po_number: str, line_number: int) -> Decimal:
        """Sum the quantity received for a PO line across all its GRNs."""
        total = Decimal("0")
        for grn in self.grns:
            if grn.po_number != po_number:
                continue
            for line in grn.lines:
                if line.po_line_number == line_number:
                    total += line.quantity_received
        return total


def load_reference_data(directory: Path = DEFAULT_DIR) -> ReferenceData:
    def read(filename: str):
        with open(directory / filename, encoding="utf-8") as f:
            # parse_float=Decimal: numbers with decimals are exactly Decimal
            return json.load(f, parse_float=Decimal)

    return ReferenceData(
        suppliers=[Supplier(**s) for s in read("suppliers.json")],
        purchase_orders=[PurchaseOrder(**p) for p in read("purchase_orders.json")],
        grns=[GoodsReceivedNote(**g) for g in read("goods_received_notes.json")],
    )
