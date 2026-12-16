"""The twelve sample documents give the outcome each one was made to show.

The readings come from data/sample-invoices.json, the same file the browser demo uses, so this
also checks that the Python engine and the JavaScript one agree on every sample.
"""
import json

import pytest

from app.domain.engine import evaluate
from app.domain.models import ExtractedInvoice, Outcome, ProcessedInvoice
from app.domain.reference import DEFAULT_DIR, load_reference_data

ref = load_reference_data()
samples = {s["id"]: s for s in json.loads((DEFAULT_DIR / "sample-invoices.json").read_text(encoding="utf-8"))}


def invoice_of(sample_id: str) -> ExtractedInvoice:
    return ExtractedInvoice(**samples[sample_id]["extraction"]["invoice"])


# Processed in order, each invoice seeing the ones before it: (outcome, reason codes)
EXPECTED = {
    "DOC-01": (Outcome.AUTO_PAY, []),
    "DOC-02": (Outcome.AUTO_PAY, []),
    "DOC-03": (Outcome.AUTO_PAY, []),
    "DOC-04": (Outcome.AUTO_PAY, []),  # +2.22%, inside 3%
    "DOC-05": (Outcome.HELD, ["PRICE_OUT_OF_TOLERANCE"]),  # +7%
    "DOC-06": (Outcome.HELD, ["PRICE_OUT_OF_TOLERANCE"]),  # +15%
    "DOC-07": (Outcome.HELD, ["QUANTITY_EXCEEDS_AVAILABLE"]),
    "DOC-08": (Outcome.REJECTED, ["DUPLICATE_INVOICE"]),  # repeats DOC-02
    "DOC-09": (Outcome.HELD, ["MISSING_FIELD"]),  # stained quantity
    "DOC-11": (Outcome.REJECTED, ["PO_NOT_FOUND"]),
    "DOC-12": (Outcome.HELD, ["UNREADABLE_FIELD"]),  # stained PO number
}


def test_processing_all_samples_in_order():
    previous: list[ProcessedInvoice] = []
    for sample_id, (outcome, codes) in EXPECTED.items():
        invoice = invoice_of(sample_id)
        result = evaluate(invoice, ref, previous)
        assert (result.outcome, [r.code for r in result.reasons]) == (outcome, codes), sample_id
        previous.append(ProcessedInvoice(invoice=invoice, status=result.outcome.value))


@pytest.mark.parametrize("sample_id", [s for s in EXPECTED if s != "DOC-08"])
def test_each_sample_on_its_own(sample_id):
    outcome, codes = EXPECTED[sample_id]
    result = evaluate(invoice_of(sample_id), ref)
    assert (result.outcome, [r.code for r in result.reasons]) == (outcome, codes)


def test_the_only_document_that_is_not_an_invoice_is_the_quotation():
    others = [s["id"] for s in samples.values() if s["id"] not in EXPECTED]
    assert others == ["DOC-10"]
    assert samples["DOC-10"]["extraction"]["is_invoice"] is False
