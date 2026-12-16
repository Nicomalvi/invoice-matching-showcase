"""Which extractor reads the documents: EXTRACTOR=samples (the default) or EXTRACTOR=azure.

An extractor is a function that takes the path of a document and returns an ExtractionResult.
To add another model, write one and list it here; nothing else changes.
"""
import os
from typing import Callable

from app.extraction.extractor import extract_invoice
from app.extraction.sample_extractor import extract_sample

EXTRACTORS: dict[str, Callable] = {"samples": extract_sample, "azure": extract_invoice}


def current_extractor() -> Callable:
    name = os.getenv("EXTRACTOR", "").strip().lower() or "samples"
    if name not in EXTRACTORS:
        raise RuntimeError(f"EXTRACTOR must be one of {', '.join(EXTRACTORS)}, not '{name}'")
    return EXTRACTORS[name]
