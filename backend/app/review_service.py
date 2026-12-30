from datetime import datetime, timezone
from typing import Literal

from pydantic import Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.analysis_service import StoredAnalysis
from app.db_models import ReviewEventRecord
from app.extraction import validate_evidence
from app.extraction_models import (
    ExtractedEntity,
    ExtractionResult,
)
from app.models import ClinicalBaseModel, NonEmptyString


ReviewDecision = Literal[
    "confirmed",
    "corrected",
    "rejected",
]


class ReviewRequest(ClinicalBaseModel):
    entity_id: NonEmptyString
    reviewer: NonEmptyString = Field(max_length=100)
    decision: ReviewDecision

    comment: NonEmptyString | None = Field(
        default=None,
        max_length=2000,
    )

    corrected_entity: ExtractedEntity | None = None

    @model_validator(mode="after")
    def validate_decision(self):
        if self.decision == "corrected":
            if self.corrected_entity is None:
                raise ValueError(
                    "A corrected entity is required."
                )

        elif self.corrected_entity is not None:
            raise ValueError(
                "Correction is only allowed with a corrected decision."
            )

        if self.decision in ("corrected", "rejected"):
            if self.comment is None:
                raise ValueError(
                    "A review comment is required."
                )

        return self


class ReviewEvent(ClinicalBaseModel):
    id: int
    run_id: str
    entity_id: str
    reviewer: str
    decision: ReviewDecision
    comment: str | None
    effective_entity: ExtractedEntity | None
    created_at: datetime


class ReviewedEntity(ClinicalBaseModel):
    original_entity: ExtractedEntity
    effective_entity: ExtractedEntity | None

    status: Literal[
        "pending",
        "confirmed",
        "corrected",
        "rejected",
    ]

    latest_review_id: int | None = None


class ReviewState(ClinicalBaseModel):
    run_id: str
    total_entities: int
    reviewed_count: int

    status: Literal[
        "no_entities",
        "pending",
        "in_progress",
        "completed",
    ]

    items: list[ReviewedEntity]


class UnknownEntityError(LookupError):
    pass


def serialize_review(
    record: ReviewEventRecord,
) -> ReviewEvent:

    created_at = record.created_at

    if created_at.tzinfo is None:
        created_at = created_at.replace(
            tzinfo=timezone.utc
        )

    return ReviewEvent(
        id=record.id,
        run_id=record.run_id,
        entity_id=record.entity_id,
        reviewer=record.reviewer,
        decision=record.decision,
        comment=record.comment,
        effective_entity=record.effective_entity,
        created_at=created_at,
    )


def list_review_events(
    session: Session,
    run_id: str,
) -> list[ReviewEvent]:

    records = session.scalars(
        select(ReviewEventRecord)
        .where(ReviewEventRecord.run_id == run_id)
        .order_by(ReviewEventRecord.id)
    ).all()

    return [
        serialize_review(record)
        for record in records
    ]


def record_review(
    session: Session,
    analysis: StoredAnalysis,
    request: ReviewRequest,
) -> ReviewEvent:

    original = next(
        (
            entity
            for entity in analysis.extraction.entities
            if entity.id == request.entity_id
        ),
        None,
    )

    if original is None:
        raise UnknownEntityError(
            "Entity not found in analysis."
        )

    effective = None

    if request.decision == "confirmed":
        effective = original

    elif request.decision == "corrected":
        corrected = request.corrected_entity

        if corrected is None:
            raise ValueError(
                "A corrected entity is required."
            )

        if corrected.id != original.id:
            raise ValueError(
                "Corrected entity ID must match original entity."
            )

        if corrected.category != "medication":
            if corrected.dosage or corrected.frequency:
                raise ValueError(
                    "Medication details require a medication entity."
                )

        validate_evidence(
            analysis.document,
            ExtractionResult(
                document_id=analysis.document.id,
                extractor="human-review",
                entities=[corrected],
            ),
        )

        effective = corrected

    record = ReviewEventRecord(
        run_id=analysis.run_id,
        entity_id=original.id,
        reviewer=request.reviewer,
        decision=request.decision,
        comment=request.comment,
        effective_entity=(
            effective.model_dump(mode="json")
            if effective is not None
            else None
        ),
        created_at=datetime.now(timezone.utc),
    )

    session.add(record)

    try:
        session.commit()
    except Exception:
        session.rollback()
        raise

    return serialize_review(record)


def get_review_state(
    session: Session,
    analysis: StoredAnalysis,
) -> ReviewState:

    return build_review_state(
        analysis,
        list_review_events(session, analysis.run_id),
    )


def build_review_state(
    analysis: StoredAnalysis,
    events: list[ReviewEvent],
) -> ReviewState:

    latest = {
        event.entity_id: event
        for event in events
    }

    items = []

    for entity in analysis.extraction.entities:
        event = latest.get(entity.id)

        items.append(
            ReviewedEntity(
                original_entity=entity,
                effective_entity=(
                    event.effective_entity
                    if event else None
                ),
                status=(
                    event.decision
                    if event else "pending"
                ),
                latest_review_id=(
                    event.id if event else None
                ),
            )
        )

    total = len(items)

    reviewed = sum(
        item.status != "pending"
        for item in items
    )

    if total == 0:
        status = "no_entities"
    elif reviewed == 0:
        status = "pending"
    elif reviewed == total:
        status = "completed"
    else:
        status = "in_progress"

    return ReviewState(
        run_id=analysis.run_id,
        total_entities=total,
        reviewed_count=reviewed,
        status=status,
        items=items,
    )
