import argparse
import hashlib
import json
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

from app.models import ClinicalDocument
from app.extraction import (
    ClinicalExtractor,
    RuleBasedExtractor,
    validate_evidence,
)
from app.extraction_models import (
    EvidenceSpan,
    ExtractedEntity,
    ExtractionResult,
)
from app.ollama_extractor import (
    OllamaExtractor,
    ExtractionProviderError,
)

DATASET_PATH = (
    Path(__file__).resolve().parents[2]
    / "data"
    / "evaluation"
    / "cases.json"
)

@dataclass
class EvaluationCase:
    document: ClinicalDocument
    description: str
    expected: list[ExtractedEntity]

def load_cases(path: Path) -> list[EvaluationCase]:
    raw = json.loads(path.read_text(encoding="utf-8-sig"))

    cases = []
    seen_ids = set()

    for item in raw:
        case_id = item["id"]

        if case_id in seen_ids:
            raise ValueError(f"Duplicate evaluation case: {case_id}")

        seen_ids.add(case_id)

        document = ClinicalDocument(
            id=case_id,
            encounter_id=f"ENC-{case_id}",
            document_date="2026-12-30",
            document_type="progress_note",
            source_text=item["source_text"],
        )

        expected = []

        for index, entry in enumerate(item["expected"]):
            fields = dict(entry)
            quote = fields.pop("quote")
            start = document.source_text.find(quote)

            if (
                start == -1
                or document.source_text.find(quote, start + 1) != -1
            ):
                raise ValueError(
                    f"Invalid or ambiguous reference quote: {case_id}"
                )

            expected.append(
                ExtractedEntity(
                    id=f"{case_id}:gold:{index}",
                    evidence=EvidenceSpan(
                        start=start,
                        end=start + len(quote),
                        quote=quote,
                    ),
                    **fields,
                )
            )

        validate_evidence(
            document,
            ExtractionResult(
                document_id=document.id,
                extractor="manual-reference",
                entities=expected,
            ),
        )

        cases.append(
            EvaluationCase(
                document=document,
                description=item["description"],
                expected=expected,
            )
        )

    if not cases:
        raise ValueError("Evaluation dataset is empty.")

    return cases

def normalize(value: str | None) -> str:
    return " ".join((value or "").casefold().split())

def entity_key(entity: ExtractedEntity) -> tuple:
    return (
        entity.category,
        normalize(entity.name),
        entity.assertion,
        normalize(entity.dosage),
        normalize(entity.frequency),
    )

def evidence_key(entity: ExtractedEntity) -> tuple:
    return (
        *entity_key(entity),
        entity.evidence.start,
        entity.evidence.end,
        entity.evidence.quote,
    )

def score_entities(
    expected: list[ExtractedEntity],
    predicted: list[ExtractedEntity],
) -> dict:

    expected_counts = Counter(map(entity_key, expected))
    predicted_counts = Counter(map(entity_key, predicted))

    tp = sum((expected_counts & predicted_counts).values())
    fp = sum((predicted_counts - expected_counts).values())
    fn = sum((expected_counts - predicted_counts).values())

    expected_evidence = Counter(map(evidence_key, expected))
    predicted_evidence = Counter(map(evidence_key, predicted))

    evidence_matches = sum(
        (expected_evidence & predicted_evidence).values()
    )

    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "strict_evidence_matches": evidence_matches,
    }

def ratio(numerator: int | float, denominator: int | float) -> float:
    return numerator / denominator if denominator else 0.0

def evaluate_cases(
    extractor: ClinicalExtractor,
    cases: list[EvaluationCase],
    provider: str,
    progress: bool = False,
) -> dict:

    results = []

    for index, case in enumerate(cases, start=1):
        if progress:
            print(
                f"[{index}/{len(cases)}] "
                f"{case.document.id}: {case.description}",
                flush=True,
            )

        start = perf_counter()
        error = None
        predicted = []

        try:
            result = extractor.extract(case.document)
            validate_evidence(case.document, result)
            predicted = result.entities

        except (ExtractionProviderError, ValueError) as exc:
            error = str(exc)

        elapsed = perf_counter() - start

        scores = score_entities(case.expected, predicted)

        results.append(
            {
                "case_id": case.document.id,
                "description": case.description,
                **scores,
                "duration_seconds": round(elapsed, 4),
                "error": error,
                "exact_document_match": (
                    scores["fp"] == 0
                    and scores["fn"] == 0
                    and error is None
                ),
                "expected": [
                    item.model_dump(mode="json")
                    for item in case.expected
                ],
                "predicted": [
                    item.model_dump(mode="json")
                    for item in predicted
                ],
            }
        )

    tp = sum(item["tp"] for item in results)
    fp = sum(item["fp"] for item in results)
    fn = sum(item["fn"] for item in results)

    evidence_matches = sum(
        item["strict_evidence_matches"]
        for item in results
    )

    failed = sum(
        item["error"] is not None
        for item in results
    )

    precision = ratio(tp, tp + fp)
    recall = ratio(tp, tp + fn)
    f1 = ratio(2 * precision * recall, precision + recall)

    return {
        "provider": provider,
        "synthetic_data_only": True,
        "summary": {
            "case_count": len(cases),
            "failed_cases": failed,
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(f1, 4),
            "strict_evidence_matches": evidence_matches,
            "strict_evidence_match_rate": round(
                ratio(evidence_matches, tp), 4
            ),
            "exact_document_matches": sum(
                item["exact_document_match"]
                for item in results
            ),
            "total_duration_seconds": round(
                sum(item["duration_seconds"] for item in results),
                4,
            ),
        },
        "cases": results,
    }

def main():
    parser = argparse.ArgumentParser(
        description="Evaluate clinical extraction on synthetic cases."
    )

    parser.add_argument(
        "--provider",
        choices=["rule-based", "ollama"],
        required=True,
    )

    parser.add_argument(
        "--model",
        default="llama3.2:3b",
    )

    parser.add_argument(
        "--dataset",
        type=Path,
        default=DATASET_PATH,
    )

    parser.add_argument(
        "--output",
        type=Path,
        required=True,
    )

    args = parser.parse_args()
    cases = load_cases(args.dataset)

    if args.provider == "ollama":
        extractor = OllamaExtractor(model=args.model)
        provider = f"ollama:{args.model}"
    else:
        extractor = RuleBasedExtractor()
        provider = "rule-based-v1"

    report = evaluate_cases(
        extractor,
        cases,
        provider,
        progress=True,
    )

    report["dataset_sha256"] = hashlib.sha256(
        args.dataset.read_bytes()
    ).hexdigest()

    report["generated_at"] = datetime.now(
        timezone.utc
    ).isoformat()

    args.output.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    args.output.write_text(
        json.dumps(report, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print(json.dumps(report["summary"], indent=2))
    print(f"Report written to {args.output}")

    return int(report["summary"]["failed_cases"] > 0)

if __name__ == "__main__":
    raise SystemExit(main())
