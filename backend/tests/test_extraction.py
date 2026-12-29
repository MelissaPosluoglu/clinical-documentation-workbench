
import pytest

from app.document_loader import load_synthetic_dataset
from app.extraction import RuleBasedExtractor, validate_evidence
from app.models import ClinicalDocument
from app.seed_database import MANIFEST_PATH


@pytest.fixture
def documents():
    return load_synthetic_dataset(MANIFEST_PATH).documents


def test_extract_complete_document(documents):
    result = RuleBasedExtractor().extract(documents[0])

    assert len(result.entities) == 3

    medication = next(
        entity for entity in result.entities
        if entity.category == "medication"
    )

    assert medication.name == "Metformin"
    assert medication.dosage == "500 mg"
    assert medication.frequency == "twice daily"


def test_missing_medication_details(documents):
    result = RuleBasedExtractor().extract(documents[1])

    medication = next(
        entity for entity in result.entities
        if entity.category == "medication"
    )

    assert medication.dosage is None
    assert medication.frequency is None


def test_evidence_matches_source(documents):
    for document in documents:
        result = RuleBasedExtractor().extract(document)

        for entity in result.entities:
            evidence = entity.evidence

            assert (
                document.source_text[evidence.start:evidence.end]
                == evidence.quote
            )


@pytest.mark.parametrize(
    "sentence, expected_assertion",
    [
        ("No evidence of pneumonia.", "negated"),
        ("Possible pneumonia.", "uncertain"),
        ("History of pneumonia.", "historical"),
    ],
)
def test_diagnosis_assertion(sentence, expected_assertion):
    document = ClinicalDocument(
        id="DOC-TEST",
        encounter_id="ENC-TEST",
        document_date="2026-12-29",
        document_type="progress_note",
        source_text=f"Medical History:\n{sentence}\n",
    )

    result = RuleBasedExtractor().extract(document)

    assert len(result.entities) == 1
    assert result.entities[0].assertion == expected_assertion


def test_reject_tampered_evidence(documents):
    document = documents[0]
    result = RuleBasedExtractor().extract(document)

    evidence = result.entities[0].evidence
    evidence.quote = "X" + evidence.quote[1:]

    with pytest.raises(
        ValueError, match="Evidence does not match"
    ):
        validate_evidence(document, result)


def test_reject_unsupported_value(documents):
    document = documents[0]
    result = RuleBasedExtractor().extract(document)

    result.entities[0].name = "hypertension"

    with pytest.raises(
        ValueError, match="Extracted value does not appear"
    ):
        validate_evidence(document, result)


def test_ignore_unsupported_text():
    document = ClinicalDocument(
        id="DOC-TEST",
        encounter_id="ENC-TEST",
        document_date="2026-12-29",
        document_type="progress_note",
        source_text="Administrative note only.",
    )

    result = RuleBasedExtractor().extract(document)

    assert result.entities == []
