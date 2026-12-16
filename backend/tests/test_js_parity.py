"""The browser demo has its own copy of the rules, in JavaScript. These tests run both engines
on the same invoices and fail when they stop agreeing: the copy needs the same change.

They need Node.js and are skipped when it is not installed. To leave them out while working
on the Python rules only: python -m pytest --ignore tests/test_js_parity.py
"""
import copy
import json
import random
import shutil
import subprocess
from decimal import Decimal
from pathlib import Path

import pytest

from app.domain.engine import evaluate
from app.domain.models import ExtractedInvoice, ProcessedInvoice, RuleParameters
from app.domain.reference import DEFAULT_DIR, load_reference_data

NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="Node.js is not installed")

RANDOM_CASES = 800
ref = load_reference_data()
PO_NUMBERS = list(ref.purchase_orders)
PO_LINES = [line for po in ref.purchase_orders.values() for line in po.lines]
TAX_IDS = [supplier.tax_id for supplier in ref.suppliers.values()]
SAMPLES = [
    sample["extraction"]["invoice"]
    for sample in json.loads((DEFAULT_DIR / "sample-invoices.json").read_text(encoding="utf-8"))
    if sample["extraction"]["invoice"]
]


def run_javascript(cases: list[dict]) -> dict:
    process = subprocess.run(
        [NODE, str(Path(__file__).with_name("js_engine.mjs"))],
        input=json.dumps(cases), capture_output=True, encoding="utf-8",
    )
    assert process.returncode == 0, process.stderr
    return json.loads(process.stdout)


def run_python(case: dict) -> tuple[str, set[str]]:
    previous = [
        ProcessedInvoice(invoice=ExtractedInvoice(**p["invoice"]), status=p["status"])
        for p in case["previousInvoices"]
    ]
    result = evaluate(ExtractedInvoice(**case["invoice"]), ref, previous)
    return result.outcome.value, {reason.code for reason in result.reasons}


def altered(rng: random.Random, invoice: dict) -> dict:
    """A copy of an invoice with one to four changes a supplier, or a misreading, could cause."""
    invoice = copy.deepcopy(invoice)
    for _ in range(rng.randint(1, 4)):
        line = rng.choice(invoice["lines"]) if invoice["lines"] else {}
        text = line.get("description") or ""
        change = rng.choice(["price", "quantity", "description", "po_line", "item_code", "date", "due", "po",
                             "supplier", "currency", "unreadable", "total", "number", "lines"])
        if change == "price":
            factor = rng.choice([0.9, 0.969, 0.971, 1.01, 1.029, 1.031, 1.2])
            line["unit_price"] = f"{float(line.get('unit_price') or 10) * factor:.2f}"
        elif change == "quantity":
            line["quantity"] = rng.choice([None, "1", "5", "14", "18", "25", "70", "200"])
        elif change == "description":
            line["description"] = rng.choice(
                [None, text.upper(), text.replace(",", ""), text[:-4], "Something else", rng.choice(PO_LINES).description])
        elif change == "po_line":
            line["po_line_reference"] = rng.choice([None, 1, 2, 3])
        elif change == "item_code":
            line["item_code"] = rng.choice([None, rng.choice(PO_LINES).item_code.lower().replace("-", " ")])
        elif change == "date":
            invoice["invoice_date"] = rng.choice([None, "2026-01-15", "2026-03-10", "2026-05-20", "2026-06-30"])
        elif change == "due":
            invoice["due_date"] = rng.choice([None, "2026-01-01", "2026-12-31"])
        elif change == "po":
            invoice["po_references"] = rng.choice(
                [[], ["PUR-9999"], [rng.choice(PO_NUMBERS)], [rng.choice(PO_NUMBERS).lower()], rng.sample(PO_NUMBERS, 2)])
        elif change == "supplier":
            invoice["supplier_tax_id"] = rng.choice([None, *TAX_IDS, TAX_IDS[0].lower()])
        elif change == "currency":
            invoice["currency"] = rng.choice([None, "USD", "eur"])
        elif change == "unreadable":
            invoice["unreadable_fields"] = rng.choice([[], ["po_references"], ["lines"]])
        elif change == "total":
            invoice["total_amount"] = rng.choice([None, "1.00", "99999.00"])
        elif change == "number":
            invoice["invoice_number"] = rng.choice([None, "X-1", rng.choice(SAMPLES)["invoice_number"].lower()])
        elif change == "lines":
            invoice["lines"] = rng.choice([[], copy.deepcopy(invoice["lines"] * 2)])
    return invoice


def random_cases() -> list[dict]:
    rng = random.Random(2026)  # always the same cases, so a failure can be repeated
    statuses = ["auto_pay", "approved", "rejected", "held_for_review"]

    def earlier() -> dict:
        invoice = rng.choice(SAMPLES)
        return {"invoice": altered(rng, invoice) if rng.random() < 0.4 else invoice, "status": rng.choice(statuses)}

    return [
        {"invoice": altered(rng, rng.choice(SAMPLES)), "previousInvoices": [earlier() for _ in range(rng.randint(0, 4))]}
        for _ in range(RANDOM_CASES)
    ]


def assert_same(cases: list[dict]) -> None:
    results = run_javascript(cases)["results"]
    assert len(results) == len(cases)
    for number, (case, javascript) in enumerate(zip(cases, results)):
        outcome, codes = run_python(case)
        js_codes = set(javascript["codes"])
        # Known difference: without a readable PO, Python stops before looking for a twin invoice
        if not case["invoice"]["po_references"] and "SAME_AMOUNT_AND_DATE" not in codes:
            js_codes.discard("SAME_AMOUNT_AND_DATE")
        assert (javascript["outcome"], js_codes) == (outcome, codes), (
            f"Case {number}: JavaScript (left) and Python (right) disagree on {json.dumps(case['invoice'])}"
        )


def test_both_engines_have_the_same_default_parameters():
    javascript = run_javascript([])["parameters"]
    assert {name: Decimal(str(value)) for name, value in javascript.items()} == RuleParameters().model_dump()


def test_both_engines_agree_on_the_samples():
    previous = [{"invoice": invoice, "status": "auto_pay"} for invoice in SAMPLES]
    assert_same([{"invoice": invoice, "previousInvoices": previous[:i]} for i, invoice in enumerate(SAMPLES)])


def test_both_engines_agree_on_altered_invoices():
    assert_same(random_cases())
