
from datetime import date
from pathlib import Path
from typing import Literal

from app.models import (
    ClinicalBaseModel,
    ClinicalDocument,
    Encounter,
    NonEmptyString,
    Patient,
)


class DocumentReference(ClinicalBaseModel):
    id: NonEmptyString
    encounter_id: NonEmptyString
    document_date: date
    document_type: Literal[
        "progress_note",
        "lab_report",
        "discharge_summary",
    ]
    file: NonEmptyString


class DatasetManifest(ClinicalBaseModel):
    patients: list[Patient]
    encounters: list[Encounter]
    documents: list[DocumentReference]


class ClinicalDataset(ClinicalBaseModel):
    patients: list[Patient]
    encounters: list[Encounter]
    documents: list[ClinicalDocument]


def validate_unique_ids(ids: list[str], entity: str) -> set[str]:
    unique_ids = set(ids)

    if len(unique_ids) != len(ids):
        raise ValueError(f"Duplicate {entity} IDs detected.")

    return unique_ids


def load_synthetic_dataset(manifest_path: Path) -> ClinicalDataset:
    manifest_path = manifest_path.resolve()

    manifest = DatasetManifest.model_validate_json(
        manifest_path.read_text(encoding="utf-8-sig")
    )

    patient_ids = validate_unique_ids(
        [patient.id for patient in manifest.patients],
        "patient",
    )

    encounter_ids = validate_unique_ids(
        [encounter.id for encounter in manifest.encounters],
        "encounter",
    )

    validate_unique_ids(
        [document.id for document in manifest.documents],
        "document",
    )

    for encounter in manifest.encounters:
        if encounter.patient_id not in patient_ids:
            raise ValueError(
                f"Unknown patient ID: {encounter.patient_id}"
            )

    documents = []
    dataset_root = manifest_path.parent
    documents_root = (dataset_root / "documents").resolve()

    for reference in manifest.documents:
        if reference.encounter_id not in encounter_ids:
            raise ValueError(
                f"Unknown encounter ID: {reference.encounter_id}"
            )

        relative_path = Path(reference.file)
        document_path = (dataset_root / relative_path).resolve()

        if (
            relative_path.is_absolute()
            or not document_path.is_relative_to(documents_root)
            or document_path.suffix.lower() != ".txt"
        ):
            raise ValueError(
                f"Invalid document path: {reference.file}"
            )

        source_text = document_path.read_bytes().decode("utf-8")

        document = ClinicalDocument(
            **reference.model_dump(exclude={"file"}),
            source_text=source_text,
        )

        documents.append(document)

    return ClinicalDataset(
        patients=manifest.patients,
        encounters=manifest.encounters,
        documents=documents,
    )
