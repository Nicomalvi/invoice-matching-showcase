import sys
from pathlib import Path

from app.extraction.choose import current_extractor
from app.extraction.extractor import ExtractionError


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python -m scripts.extract <file>")
        return 1
    try:
        result = current_extractor()(Path(sys.argv[1]))
    except ExtractionError as error:
        print(f"Extraction failed: {error}")
        return 1
    print(result.model_dump_json(indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
