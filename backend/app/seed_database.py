
from pathlib import Path

from sqlalchemy.orm import Session

from app.database import create_database_engine
from app.db_models import (
    PatientRecord,
    EncounterRecord,
    ClinicalDocumentRecord,
)
from app.document_loader import (
    ClinicalDataset,
    load_synthetic_dataset,
)


MANIFEST_PATH = (
    Path(__file__).resolve().parents[2]
    / "data"
    / "synthetic"
    / "manifest.json"
)


def seed_dataset(
    session: Session,
    dataset: ClinicalDataset,
) -> None:
    collections = [
        (dataset.patients, PatientRecord),
        (dataset.encounters, EncounterRecord),
        (dataset.documents, ClinicalDocumentRecord),
    ]

    for records, record_model in collections:
        for record in records:
            values = record.model_dump()

            existing = session.get(
                record_model,
                values["id"],
            )

            if existing is None:
                session.add(record_model(**values))

            elif any(
                getattr(existing, key) != value
                for key, value in values.items()
            ):
                raise ValueError(
                    f"Existing record conflicts with "
                    f"synthetic dataset: {values['id']}"
                )

        session.flush()


def main():
    dataset = load_synthetic_dataset(MANIFEST_PATH)
    engine = create_database_engine()

    try:
        with Session(engine) as session:
            with session.begin():
                seed_dataset(session, dataset)

        print("Synthetic dataset imported successfully.")
        print(f"Patients: {len(dataset.patients)}")
        print(f"Encounters: {len(dataset.encounters)}")
        print(f"Documents: {len(dataset.documents)}")

    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
