from app.evaluate import (
    DATASET_PATH,
    evaluate_cases,
    load_cases,
    score_entities,
)
from app.extraction import RuleBasedExtractor
from app.ollama_extractor import ExtractionProviderError

def test_reference_dataset():
    cases = load_cases(DATASET_PATH)

    assert len(cases) == 6
    assert sum(len(case.expected) for case in cases) == 14
    assert any(not case.expected for case in cases)

def test_duplicate_extraction_counts_as_false_positive():
    entity = load_cases(DATASET_PATH)[0].expected[0]

    result = score_entities(
        [entity],
        [entity, entity],
    )

    assert result["tp"] == 1
    assert result["fp"] == 1
    assert result["fn"] == 0

def test_missing_extraction_counts_as_false_negative():
    entity = load_cases(DATASET_PATH)[0].expected[0]

    result = score_entities([entity], [])

    assert result["tp"] == 0
    assert result["fp"] == 0
    assert result["fn"] == 1

def test_baseline_evaluation():
    cases = load_cases(DATASET_PATH)

    report = evaluate_cases(
        RuleBasedExtractor(),
        cases,
        "rule-based-v1",
    )

    summary = report["summary"]

    assert summary["case_count"] == 6
    assert summary["failed_cases"] == 0
    assert summary["tp"] + summary["fn"] == 14
    assert 0 <= summary["f1"] <= 1

def test_failed_provider_is_reported():
    class FailingExtractor:
        def extract(self, document):
            raise ExtractionProviderError("Model unavailable.")

    case = load_cases(DATASET_PATH)[0]

    report = evaluate_cases(
        FailingExtractor(),
        [case],
        "test-provider",
    )

    assert report["summary"]["failed_cases"] == 1
    assert report["summary"]["fn"] == len(case.expected)
    assert report["cases"][0]["error"] == "Model unavailable."
