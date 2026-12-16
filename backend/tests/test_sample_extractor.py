"""The simulated model and the setting that chooses between it and the real one."""
import shutil

import pytest
from sqlalchemy.orm import Session

from app.db.reference_repo import save_reference_data
from app.domain.reference import DEFAULT_DIR, load_reference_data
from app.extraction.choose import current_extractor
from app.extraction.extractor import ExtractionError, extract_invoice
from app.extraction.sample_extractor import extract_sample
from app.services.intake import process_document

INVOICES = DEFAULT_DIR / "invoices"


def test_no_key_is_needed_by_default(monkeypatch):
    monkeypatch.delenv("EXTRACTOR", raising=False)
    assert current_extractor() is extract_sample


def test_the_real_model_must_be_asked_for(monkeypatch):
    monkeypatch.setenv("EXTRACTOR", "azure")
    assert current_extractor() is extract_invoice


def test_an_unknown_extractor_is_an_error(monkeypatch):
    monkeypatch.setenv("EXTRACTOR", "gemini")
    with pytest.raises(RuntimeError, match="samples, azure"):
        current_extractor()


def test_a_sample_is_recognised_even_if_renamed(tmp_path):
    renamed = shutil.copy(INVOICES / "DOC-05.pdf", tmp_path / "from-the-supplier.pdf")
    assert extract_sample(renamed).invoice.invoice_number == "TP/0694"


def test_the_quotation_is_not_an_invoice():
    result = extract_sample(INVOICES / "DOC-10.pdf")
    assert result.is_invoice is False and result.invoice is None


def test_an_unknown_document_is_never_invented(tmp_path, db_engine):
    other = tmp_path / "DOC-01.pdf"  # the name of a sample, but another file
    other.write_bytes(b"%PDF-something else")
    with pytest.raises(ExtractionError, match="only knows the sample documents"):
        extract_sample(other)
    with Session(db_engine) as session:
        save_reference_data(session, load_reference_data())
        assert process_document(session, other, "intake", extract=extract_sample).status == "extraction_failed"
