
from datetime import date
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    StringConstraints,
    field_validator,
)


NonEmptyString = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1),
]


class ClinicalBaseModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Patient(ClinicalBaseModel):
    id: NonEmptyString
    display_name: NonEmptyString
    birth_date: date


class Encounter(ClinicalBaseModel):
    id: NonEmptyString
    patient_id: NonEmptyString
    encounter_date: date
    encounter_type: Literal[
        "outpatient",
        "inpatient",
        "emergency",
    ]


class ClinicalDocument(ClinicalBaseModel):
    id: NonEmptyString
    encounter_id: NonEmptyString
    document_date: date
    document_type: Literal[
        "progress_note",
        "lab_report",
        "discharge_summary",
    ]
    source_text: str

    @field_validator("source_text")
    @classmethod
    def validate_source_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Clinical document must not be empty.")

        return value
