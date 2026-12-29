
import pytest

from app.document_loader import load_synthetic_dataset
from app.extraction import RuleBasedExtractor
from app.models import ClinicalDocument
from app.seed_database import MANIFEST_PATH
from app.validation import ValidationConfig, validate_extraction


@pytest.fixture
def documents():
    return load_synthetic_dataset(MANIFEST_PATH).documents


def analyze(document, config=None):
    extraction = RuleBasedExtractor().extract(document)

    return validate_extraction(
        document,
        extraction,
        config,
    )


def create_test_document(source_text):
    return ClinicalDocument(
        id="DOC-TEST",
        encounter_id="ENC-TEST",
        document_date="2026-12-29",
        document_type="progress_note",
        source_text=source_text,
    )


def test_complete_medication_document(documents):
    report = analyze(documents[0])

    assert report.status == "no_issues"
    assert report.issues == []


def test_missing_medication_details(documents):
    report = analyze(documents[1])

    assert report.status == "review_required"

    assert {issue.code for issue in report.issues} == {
        "MISSING_DOSAGE",
        "MISSING_FREQUENCY",
    }


def test_disable_validation_rules(documents):
    config = ValidationConfig(
        check_missing_dosage=False,
        check_missing_frequency=False,
    )

    report = analyze(documents[1], config)

    assert report.issues == []


def test_uncertain_diagnosis():
    document = create_test_document(
        "Medical History:\nPossible pneumonia."
    )

    report = analyze(document)

    assert report.issues[0].code == "UNCERTAIN_ASSERTION"


def test_conflicting_diagnosis_assertions():
    document = create_test_document(
        "Medical History:\n"
        "The patient has documented pneumonia.\n"
        "No evidence of pneumonia."
    )

    report = analyze(document)

    issue = next(
        issue for issue in report.issues
        if issue.code == "CONFLICTING_ASSERTIONS"
    )

    assert len(issue.evidence) == 2
    assert len(issue.related_entity_ids) == 2


def test_negated_diagnosis_without_conflict():
    document = create_test_document(
        "Medical History:\nNo evidence of pneumonia."
    )

    report = analyze(document)

    assert report.issues == []


def test_empty_extraction_requires_review():
    document = create_test_document(
        "Administrative note only."
    )

    report = analyze(document)

    assert report.status == "review_required"
    assert report.issues[0].code == "NO_ENTITIES_EXTRACTED"
