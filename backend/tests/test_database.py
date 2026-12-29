
import pytest

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db_models import (
    PatientRecord,
    EncounterRecord,
    ClinicalDocumentRecord,
)
from app.document_loader import load_synthetic_dataset
from app.seed_database import MANIFEST_PATH, seed_dataset


def test_seed_is_idempotent(seeded_engine):
    dataset = load_synthetic_dataset(MANIFEST_PATH)

    with Session(seeded_engine) as session:
        with session.begin():
            seed_dataset(session, dataset)

        assert session.scalar(
            select(func.count()).select_from(PatientRecord)
        ) == 1

        assert session.scalar(
            select(func.count()).select_from(EncounterRecord)
        ) == 2

        assert session.scalar(
            select(func.count()).select_from(
                ClinicalDocumentRecord
            )
        ) == 2


def test_seed_rejects_conflicting_patient(seeded_engine):
    dataset = load_synthetic_dataset(MANIFEST_PATH)
    dataset.patients[0].display_name = "Conflicting name"

    with Session(seeded_engine) as session:
        with pytest.raises(ValueError, match="conflicts"):
            with session.begin():
                seed_dataset(session, dataset)

        patient = session.get(PatientRecord, "PT-001")

        assert patient.display_name == "Synthetic Patient 001"


def test_reject_invalid_foreign_key(seeded_engine):
    from datetime import date

    with Session(seeded_engine) as session:
        with pytest.raises(IntegrityError):
            with session.begin():
                session.add(
                    EncounterRecord(
                        id="ENC-INVALID",
                        patient_id="PT-UNKNOWN",
                        encounter_date=date(2026, 12, 15),
                        encounter_type="outpatient",
                    )
                )
