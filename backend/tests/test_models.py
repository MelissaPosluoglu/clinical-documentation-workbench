
from datetime import date

import pytest
from pydantic import ValidationError

from app.models import Patient, Encounter, ClinicalDocument


def test_create_valid_patient():
    patient = Patient(
        id="PT-001",
        display_name="Synthetic Patient 001",
        birth_date=date(1980, 5, 12),
    )

    assert patient.id == "PT-001"
    assert patient.display_name == "Synthetic Patient 001"


def test_reject_empty_patient_id():
    with pytest.raises(ValidationError):
        Patient(
            id="",
            display_name="Synthetic Patient 001",
            birth_date=date(1980, 5, 12),
        )


def test_create_valid_encounter():
    encounter = Encounter(
        id="ENC-001",
        patient_id="PT-001",
        encounter_date=date(2026, 12, 15),
        encounter_type="outpatient",
    )

    assert encounter.patient_id == "PT-001"
    assert encounter.encounter_type == "outpatient"


def test_preserve_original_document_text():
    original_text = "  Clinical progress note.\n"

    document = ClinicalDocument(
        id="DOC-001",
        encounter_id="ENC-001",
        document_date=date(2026, 12, 15),
        document_type="progress_note",
        source_text=original_text,
    )

    assert document.source_text == original_text


@pytest.mark.parametrize("source_text", ["", "   ", "\n\t"])
def test_reject_empty_document(source_text):
    with pytest.raises(ValidationError):
        ClinicalDocument(
            id="DOC-002",
            encounter_id="ENC-001",
            document_date=date(2026, 12, 15),
            document_type="progress_note",
            source_text=source_text,
        )