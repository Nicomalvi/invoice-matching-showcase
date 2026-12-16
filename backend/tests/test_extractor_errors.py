"""Failures around the model call and unreadable documents.
No test calls the real model: httpx.post is replaced by a fake."""
import json

import httpx
import pymupdf
import pytest

from app.extraction import extractor
from app.extraction.extractor import ExtractionError, call_model, extract_invoice, file_to_images

GOOD_REPLY = {
    "status": "completed",
    "output": [{"type": "message", "content": [{"type": "output_text", "text": json.dumps({
        "is_invoice": True, "document_type": "invoice", "invoice_number": "X-1", "lines": [],
    })}]}],
    "usage": {"total_tokens": 900},
}


class FakePost:
    """Plays a list of answers in order: an int is an HTTP status, an exception is raised."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.calls = 0

    def __call__(self, url, **kwargs):
        self.calls += 1
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        request = httpx.Request("POST", url)
        if answer == 200:
            return httpx.Response(200, json=GOOD_REPLY, request=request)
        return httpx.Response(answer, text="error", headers={"retry-after": "2"}, request=request)


@pytest.fixture(autouse=True)
def configured(monkeypatch):
    monkeypatch.setenv("AZURE_OPENAI_ENDPOINT", "https://model.example/responses")
    monkeypatch.setenv("AZURE_OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("AZURE_OPENAI_MODEL", "test-model")
    waits = []
    monkeypatch.setattr(extractor, "sleep", waits.append)
    return waits


def install(monkeypatch, fake):
    monkeypatch.setattr(extractor.httpx, "post", fake)
    return fake


def pdf(tmp_path, pages=1, name="a.pdf"):
    doc = pymupdf.open()
    for _ in range(pages):
        doc.new_page().insert_text((72, 72), "Invoice X-1")
    path = tmp_path / name
    doc.save(path)
    return path


# --- Retries ---

def test_rate_limit_is_retried_and_honours_retry_after(monkeypatch, configured):
    fake = install(monkeypatch, FakePost(429, 200))
    assert call_model([])["usage"] == {"total_tokens": 900}
    assert fake.calls == 2
    assert configured == [2.0]


@pytest.mark.parametrize("status", [500, 502, 503, 504])
def test_server_errors_are_retried(monkeypatch, status):
    fake = install(monkeypatch, FakePost(status, 200))
    call_model([])
    assert fake.calls == 2


def test_timeouts_are_retried_then_reported(monkeypatch):
    timeout = httpx.ReadTimeout("slow")
    fake = install(monkeypatch, FakePost(timeout, timeout, timeout, timeout))
    with pytest.raises(ExtractionError, match="did not answer in time"):
        call_model([])
    assert fake.calls == extractor.MAX_ATTEMPTS


def test_network_error_is_retried(monkeypatch):
    fake = install(monkeypatch, FakePost(httpx.ConnectError("down"), 200))
    call_model([])
    assert fake.calls == 2


def test_persistent_rate_limit_gives_a_clear_error(monkeypatch):
    install(monkeypatch, FakePost(429, 429, 429, 429))
    with pytest.raises(ExtractionError, match="after 4 attempts: rate limit"):
        call_model([])


def test_client_error_is_not_retried(monkeypatch):
    fake = install(monkeypatch, FakePost(400))
    with pytest.raises(ExtractionError, match="400"):
        call_model([])
    assert fake.calls == 1


def test_waits_are_capped(monkeypatch, configured):
    extractor.wait_before_retry(1, "600")
    assert configured == [extractor.MAX_WAIT_SECONDS]


@pytest.mark.parametrize("variable", ["AZURE_OPENAI_ENDPOINT", "AZURE_OPENAI_API_KEY", "AZURE_OPENAI_MODEL"])
def test_missing_configuration_is_an_extraction_error(monkeypatch, variable):
    monkeypatch.delenv(variable)
    with pytest.raises(ExtractionError, match="not configured"):
        call_model([])


def test_raw_output_and_usage_are_returned(monkeypatch, tmp_path):
    install(monkeypatch, FakePost(200))
    result = extract_invoice(pdf(tmp_path))
    assert result.is_invoice
    assert '"invoice_number": "X-1"' in result.raw_output
    assert result.usage == {"total_tokens": 900}


# --- Documents ---

def test_valid_pdf_is_rendered_page_by_page(tmp_path):
    images = file_to_images(pdf(tmp_path, pages=2))
    assert [mime for mime, _ in images] == ["image/png", "image/png"]


def test_too_many_pages_is_refused(tmp_path):
    with pytest.raises(ExtractionError, match="at most 5"):
        file_to_images(pdf(tmp_path, pages=6))


def test_damaged_pdf_is_an_extraction_error(tmp_path):
    path = tmp_path / "broken.pdf"
    path.write_bytes(b"%PDF-1.7 this is not really a pdf")
    with pytest.raises(ExtractionError, match="could not be opened"):
        file_to_images(path)


def test_damaged_image_is_an_extraction_error(tmp_path):
    path = tmp_path / "broken.png"
    path.write_bytes(b"\x89PNG\r\n\x1a\n not an image")
    with pytest.raises(ExtractionError, match="could not be opened"):
        file_to_images(path)


def test_valid_image_is_sent_as_it_is(tmp_path):
    path = tmp_path / "page.png"
    pymupdf.open(pdf(tmp_path))[0].get_pixmap().save(path)
    assert file_to_images(path) == [("image/png", path.read_bytes())]
