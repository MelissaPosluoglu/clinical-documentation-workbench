import json
from itertools import product
from pathlib import Path

from app.document_loader import load_synthetic_dataset
from app.seed_database import MANIFEST_PATH
from app.extraction import RuleBasedExtractor
from app.validation import ValidationConfig, validate_extraction


def main():
    dataset = load_synthetic_dataset(MANIFEST_PATH)
    flags = list(ValidationConfig.model_fields)
    extractor = RuleBasedExtractor()
    records = {}

    for document in dataset.documents:
        extraction = extractor.extract(document)
        reports = {}

        for values in product((False, True), repeat=len(flags)):
            config = ValidationConfig(**dict(zip(flags, values)))
            key = "".join("1" if value else "0" for value in values)

            report = validate_extraction(document, extraction, config)
            reports[key] = report.model_dump(mode="json")

        records[document.id] = {
            "extraction": extraction.model_dump(mode="json"),
            "reports": reports,
        }

    output = Path(__file__).resolve().parents[2] / "frontend" / "src" / "demo-data.json"

    output.write_text(
        json.dumps(
            {
                "dataset": dataset.model_dump(mode="json"),
                "flags": flags,
                "default_config": ValidationConfig().model_dump(mode="json"),
                "records": records,
            },
            indent=2,
            ensure_ascii=False,
        ) + "\n",
        encoding="utf-8",
    )

    print("Public demo data generated successfully.")
    print(f"Documents: {len(records)}")
    print(f"Validation configurations per document: {2 ** len(flags)}")
    print(f"Output: {output}")


if __name__ == "__main__":
    main()
