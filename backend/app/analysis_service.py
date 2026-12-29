from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy.orm import Session

from app.db_models import AnalysisRunRecord
from app.models import ClinicalDocument
from app.extraction_models import ExtractionResult
from app.validation import (
    AnalysisResult,
    ValidationConfig,
    ValidationReport,
)


class StoredAnalysis(AnalysisResult):
    run_id: str
    created_at: datetime
    document: ClinicalDocument
    config: ValidationConfig


def serialize_analysis(
    record: AnalysisRunRecord,
) -> StoredAnalysis:
    created_at = record.created_at

    if created_at.tzinfo is None:
        created_at = created_at.replace(
            tzinfo=timezone.utc
        )

    return StoredAnalysis(
        run_id=record.id,
        created_at=created_at,
        document=ClinicalDocument.model_validate(
            record.document_snapshot
        ),
        extraction=ExtractionResult.model_validate(
            record.extraction
        ),
        validation=ValidationReport.model_validate(
            record.validation
        ),
        config=ValidationConfig.model_validate(
            record.config
        ),
    )


def save_analysis(
    session: Session,
    document: ClinicalDocument,
    result: AnalysisResult,
    config: ValidationConfig,
) -> StoredAnalysis:
    record = AnalysisRunRecord(
        id=str(uuid4()),
        document_id=document.id,
        created_at=datetime.now(timezone.utc),
        document_snapshot=document.model_dump(mode="json"),
        extraction=result.extraction.model_dump(mode="json"),
        validation=result.validation.model_dump(mode="json"),
        config=config.model_dump(mode="json"),
    )

    session.add(record)

    try:
        session.commit()
    except Exception:
        session.rollback()
        raise

    return serialize_analysis(record)
