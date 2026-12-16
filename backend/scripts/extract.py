import sys
from pathlib import Path

from app.extraction.extractor import ExtractionError, extract_invoice


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python -m scripts.extract <file>")
        return 1
    try:
        result = extract_invoice(Path(sys.argv[1]))
    except ExtractionError as error:
        print(f"Extraction failed: {error}")
        return 1
    print(result.model_dump_json(indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
