import pytest

from app.extraction.extractor import ExtractionError, output_text, parse_json


def test_output_text_reads_the_message_block():
    response = {
        "status": "completed",
        "output": [
            {"type": "reasoning", "summary": []},
            {"type": "message", "content": [{"type": "output_text", "text": '{"a": 1}'}]},
        ],
    }
    assert output_text(response) == '{"a": 1}'


def test_incomplete_response_is_an_error():
    with pytest.raises(ExtractionError):
        output_text({"status": "incomplete", "output": []})


def test_parse_json_strips_markdown_fences():
    assert parse_json('```json\n{"a": 1}\n```') == {"a": 1}


def test_parse_json_rejects_garbage():
    with pytest.raises(ExtractionError):
        parse_json("Sure! Here is the invoice you asked for")
