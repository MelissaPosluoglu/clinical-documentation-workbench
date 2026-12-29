
from typing import Literal

from pydantic import Field, model_validator

from app.models import ClinicalBaseModel, NonEmptyString


class EvidenceSpan(ClinicalBaseModel):
    start: int = Field(ge=0)
    end: int = Field(gt=0)
    quote: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_span(self):
        if self.end <= self.start:
            raise ValueError("Invalid evidence range.")

        if len(self.quote) != self.end - self.start:
            raise ValueError("Evidence length does not match range.")

        return self


class ExtractedEntity(ClinicalBaseModel):
    id: NonEmptyString

    category: Literal[
        "diagnosis",
        "medication",
        "investigation",
    ]

    name: NonEmptyString

    assertion: Literal[
        "affirmed",
        "negated",
        "uncertain",
        "historical",
    ] = "affirmed"

    dosage: NonEmptyString | None = None
    frequency: NonEmptyString | None = None

    evidence: EvidenceSpan


class ExtractionResult(ClinicalBaseModel):
    document_id: NonEmptyString
    extractor: NonEmptyString
    entities: list[ExtractedEntity]
