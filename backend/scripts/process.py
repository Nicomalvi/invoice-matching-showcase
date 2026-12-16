import argparse
import json
import time
from pathlib import Path

from app.domain.engine import evaluate
from app.domain.models import ProcessedInvoice
from app.domain.reference import load_reference_data
from app.extraction.extractor import ExtractionError, ExtractionResult, extract_invoice

REPO_ROOT = Path(__file__).resolve().parents[2]
CACHE_DIR = Path(__file__).resolve().parents[1] / ".extraction_cache"
# Prepared readings of the sample documents, shared with the browser demo
SAMPLES_FILE = REPO_ROOT / "data" / "sample-invoices.json"

# The outcome each sample document was made to show, processed in order.
# DOC-02 and DOC-08 are identical copies: whichever is processed first is paid.
EXPECTED = {
    "DOC-01.pdf": "auto_pay",
    "DOC-02.pdf": "auto_pay",
    "DOC-03.png": "auto_pay",
    "DOC-04.pdf": "auto_pay",
    "DOC-05.pdf": "held_for_review",
    "DOC-06.png": "held_for_review",
    "DOC-07.pdf": "held_for_review",
    "DOC-08.pdf": "rejected",
    "DOC-09.png": "held_for_review",
    "DOC-10.pdf": "not_invoice",
    "DOC-11.pdf": "rejected",
    "DOC-12.png": "held_for_review",
}


def prepared_reading(file_name: str) -> ExtractionResult | None:
    """The reading bundled for a sample document, so the samples run without a model."""
    for sample in json.loads(SAMPLES_FILE.read_text(encoding="utf-8")):
        if sample["file_name"] == file_name:
            return ExtractionResult.model_validate(sample["extraction"])
    return None


def extract_cached(path: Path, use_cache: bool) -> tuple[ExtractionResult, bool]:
    """Extract a document. The samples use their prepared reading and other documents a saved
    result when there is one; --no-cache calls the model for every file."""
    if use_cache and (prepared := prepared_reading(path.name)) is not None:
        return prepared, True
    cache_file = CACHE_DIR / f"{path.name}.json"
    if use_cache and cache_file.exists():
        return ExtractionResult.model_validate_json(cache_file.read_text(encoding="utf-8")), True
    result = extract_invoice(path)
    CACHE_DIR.mkdir(exist_ok=True)
    cache_file.write_text(result.model_dump_json(indent=2), encoding="utf-8")
    return result, False


def main() -> int:
    parser = argparse.ArgumentParser(description="Run documents through extraction and the rule engine.")
    parser.add_argument("directory", nargs="?", type=Path, default=REPO_ROOT / "data" / "invoices")
    parser.add_argument("--no-cache", action="store_true", help="call the model again for every file")
    parser.add_argument("--pause", type=float, default=12.0, help="seconds to wait between model calls")
    args = parser.parse_args()

    files = sorted(
        p for p in args.directory.iterdir() if p.suffix.lower() in {".pdf", ".png", ".jpg", ".jpeg"}
    )
    ref = load_reference_data()
    previous: list[ProcessedInvoice] = []
    matches = 0

    for index, path in enumerate(files):
        reasons: list[str] = []
        label = "-"
        cached = True
        try:
            extraction, cached = extract_cached(path, not args.no_cache)
            if not extraction.is_invoice:
                verdict = "not_invoice"
                reasons.append(f"Document type: {extraction.document_type}. Stopped at intake.")
            else:
                label = extraction.invoice.invoice_number or "?"
                result = evaluate(extraction.invoice, ref, previous)
                verdict = result.outcome.value
                reasons = [f"{r.code}: {r.message}" for r in result.reasons]
                previous.append(ProcessedInvoice(invoice=extraction.invoice, status=verdict))
        except ExtractionError as error:
            verdict = "extraction_failed"
            reasons.append(str(error))

        expected = EXPECTED.get(path.name)
        check = "" if expected is None else ("OK" if verdict == expected else f"MISMATCH (expected {expected})")
        matches += check == "OK"
        print(f"{path.name:<12} {label:<18} {verdict:<17} {check}")
        for reason in reasons:
            print(f"    - {reason}")

        if not cached and index < len(files) - 1:
            time.sleep(args.pause)  # stay under the model's tokens-per-minute limit

    print(f"\n{matches} of {len(files)} match the expected verdict.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
