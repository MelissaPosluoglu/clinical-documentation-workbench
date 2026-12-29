
import re
from typing import Protocol

from app.models import ClinicalDocument
from app.extraction_models import (
    EvidenceSpan,
    ExtractedEntity,
    ExtractionResult,
)


class ClinicalExtractor(Protocol):
    def extract(
        self,
        document: ClinicalDocument,
    ) -> ExtractionResult:
        ...


DIAGNOSIS_PATTERN = re.compile(
    r"(?:(?:The patient has documented|"
    r"No evidence of|Possible|History of) )?"
    r"(?P<name>type 2 diabetes mellitus|"
    r"hypertension|pneumonia)"
    r"(?: remains documented)?\.?",
    re.IGNORECASE,
)

MEDICATION_PATTERN = re.compile(
    r"(?P<name>metformin|amlodipine)"
    r"(?: (?P<dosage>\d+(?:\.\d+)?\s*(?:mg|mcg|g)))?"
    r"(?: (?P<frequency>once daily|twice daily))?\.?",
    re.IGNORECASE,
)

INVESTIGATION_PATTERN = re.compile(
    r"(?:An? )?"
    r"(?P<name>HbA1c laboratory test|ECG|chest X-ray)"
    r"(?: was performed)?\.?",
    re.IGNORECASE,
)


def validate_evidence(
    document: ClinicalDocument,
    result: ExtractionResult,
) -> None:
    if result.document_id != document.id:
        raise ValueError("Document ID mismatch.")

    for entity in result.entities:
        evidence = entity.evidence

        if (
            document.source_text[evidence.start:evidence.end]
            != evidence.quote
        ):
            raise ValueError("Evidence does not match source text.")

        for value in [
            entity.name,
            entity.dosage,
            entity.frequency,
        ]:
            if value and value.casefold() not in evidence.quote.casefold():
                raise ValueError(
                    "Extracted value does not appear in evidence."
                )


class RuleBasedExtractor:

    def extract(
        self,
        document: ClinicalDocument,
    ) -> ExtractionResult:

        entities = []
        section = None

        for line_match in re.finditer(
            r"[^\r\n]+", document.source_text
        ):
            original_line = line_match.group()
            line = original_line.strip()
            normalized = line.casefold()

            if normalized == "medical history:":
                section = "diagnosis"
                continue

            if normalized == "current medication:":
                section = "medication"
                continue

            if normalized == "investigations:":
                section = "investigation"
                continue

            if line.endswith(":"):
                section = None
                continue

            patterns = {
                "diagnosis": DIAGNOSIS_PATTERN,
                "medication": MEDICATION_PATTERN,
                "investigation": INVESTIGATION_PATTERN,
            }

            pattern = patterns.get(section)

            if pattern is None:
                continue

            match = pattern.fullmatch(line)

            if match is None:
                continue

            assertion = "affirmed"

            if normalized.startswith("no evidence of"):
                assertion = "negated"
            elif normalized.startswith("possible"):
                assertion = "uncertain"
            elif normalized.startswith("history of"):
                assertion = "historical"

            values = match.groupdict()

            entity = ExtractedEntity(
                id=f"{document.id}:{section}:{line_match.start()}",
                category=section,
                name=values["name"],
                assertion=assertion,
                dosage=values.get("dosage"),
                frequency=values.get("frequency"),
                evidence=EvidenceSpan(
                    start=line_match.start(),
                    end=line_match.end(),
                    quote=original_line,
                ),
            )

            entities.append(entity)

        result = ExtractionResult(
            document_id=document.id,
            extractor="rule-based-v1",
            entities=entities,
        )

        validate_evidence(document, result)

        return result
