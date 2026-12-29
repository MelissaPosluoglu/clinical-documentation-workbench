
from collections import defaultdict
from typing import Literal

from app.models import ClinicalBaseModel, ClinicalDocument
from app.extraction import validate_evidence
from app.extraction_models import (
    EvidenceSpan,
    ExtractionResult,
)


class ValidationConfig(ClinicalBaseModel):
    check_missing_dosage: bool = True
    check_missing_frequency: bool = True
    check_uncertain_assertions: bool = True
    check_conflicting_assertions: bool = True
    check_empty_extraction: bool = True


class ValidationIssue(ClinicalBaseModel):
    id: str
    code: str
    severity: Literal["info", "warning"]
    message: str
    related_entity_ids: list[str]
    evidence: list[EvidenceSpan]


class ValidationReport(ClinicalBaseModel):
    document_id: str
    extractor: str
    issues: list[ValidationIssue]
    status: Literal["no_issues", "review_required"]


class AnalysisResult(ClinicalBaseModel):
    extraction: ExtractionResult
    validation: ValidationReport


def validate_extraction(
    document: ClinicalDocument,
    result: ExtractionResult,
    config: ValidationConfig | None = None,
) -> ValidationReport:

    config = config or ValidationConfig()

    validate_evidence(document, result)

    issues = []

    for entity in result.entities:

        if (
            entity.category == "medication"
            and entity.assertion == "affirmed"
        ):
            if config.check_missing_dosage and entity.dosage is None:
                issues.append(
                    ValidationIssue(
                        id=f"{entity.id}:missing-dosage",
                        code="MISSING_DOSAGE",
                        severity="warning",
                        message=f"Dosage not documented for {entity.name}.",
                        related_entity_ids=[entity.id],
                        evidence=[entity.evidence],
                    )
                )

            if config.check_missing_frequency and entity.frequency is None:
                issues.append(
                    ValidationIssue(
                        id=f"{entity.id}:missing-frequency",
                        code="MISSING_FREQUENCY",
                        severity="warning",
                        message=(
                            f"Administration frequency not documented "
                            f"for {entity.name}."
                        ),
                        related_entity_ids=[entity.id],
                        evidence=[entity.evidence],
                    )
                )

        if (
            config.check_uncertain_assertions
            and entity.assertion == "uncertain"
        ):
            issues.append(
                ValidationIssue(
                    id=f"{entity.id}:uncertain",
                    code="UNCERTAIN_ASSERTION",
                    severity="info",
                    message=f"Uncertain statement concerning {entity.name}.",
                    related_entity_ids=[entity.id],
                    evidence=[entity.evidence],
                )
            )

    if config.check_conflicting_assertions:
        groups = defaultdict(list)

        for entity in result.entities:
            key = (
                entity.category,
                entity.name.casefold(),
            )
            groups[key].append(entity)

        for group in groups.values():
            assertions = {
                entity.assertion for entity in group
            }

            if {"affirmed", "negated"}.issubset(assertions):
                related = [
                    entity for entity in group
                    if entity.assertion in ("affirmed", "negated")
                ]

                issues.append(
                    ValidationIssue(
                        id=f"{related[0].id}:conflicting-assertions",
                        code="CONFLICTING_ASSERTIONS",
                        severity="warning",
                        message=(
                            f"Potentially conflicting statements "
                            f"concerning {related[0].name}."
                        ),
                        related_entity_ids=[
                            entity.id for entity in related
                        ],
                        evidence=[
                            entity.evidence for entity in related
                        ],
                    )
                )

    if config.check_empty_extraction and not result.entities:
        issues.append(
            ValidationIssue(
                id=f"{document.id}:empty-extraction",
                code="NO_ENTITIES_EXTRACTED",
                severity="info",
                message=(
                    "No supported clinical information was extracted. "
                    "Manual review may be required."
                ),
                related_entity_ids=[],
                evidence=[],
            )
        )

    return ValidationReport(
        document_id=document.id,
        extractor=result.extractor,
        issues=issues,
        status="review_required" if issues else "no_issues",
    )
