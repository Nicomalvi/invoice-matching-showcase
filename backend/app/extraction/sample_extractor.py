"""A stand-in for the model: no key, no network and no cost.

It knows the bundled sample documents and returns the reading prepared for each one, the same
readings the browser demo uses. It does not read anything else: an unknown document is an
extraction error, never an invented result.
"""
import json
from pathlib import Path

from app.domain.reference import DEFAULT_DIR
from app.extraction.extractor import ExtractionError, ExtractionResult


def sample_reading(path: Path) -> ExtractionResult | None:
    """The prepared reading of a sample, recognised by its content and not by its name."""
    content = path.read_bytes()
    for sample in json.loads((DEFAULT_DIR / "sample-invoices.json").read_text(encoding="utf-8")):
        if (DEFAULT_DIR / "invoices" / sample["file_name"]).read_bytes() == content:
            return ExtractionResult.model_validate(sample["extraction"])
    return None


def extract_sample(path: Path) -> ExtractionResult:
    reading = sample_reading(path)
    if reading is None:
        raise ExtractionError(
            "The simulated model only knows the sample documents in data/invoices. "
            "To read other documents, set EXTRACTOR=azure and the Azure OpenAI settings."
        )
    return reading
