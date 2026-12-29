
from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class PatientRecord(Base):
    __tablename__ = "patients"

    id: Mapped[str] = mapped_column(
        String, primary_key=True
    )
    display_name: Mapped[str] = mapped_column(
        String, nullable=False
    )
    birth_date: Mapped[date] = mapped_column(
        Date, nullable=False
    )


class EncounterRecord(Base):
    __tablename__ = "encounters"

    __table_args__ = (
        CheckConstraint(
            "encounter_type IN "
            "('outpatient', 'inpatient', 'emergency')",
            name="ck_encounter_type",
        ),
    )

    id: Mapped[str] = mapped_column(
        String, primary_key=True
    )
    patient_id: Mapped[str] = mapped_column(
        ForeignKey("patients.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    encounter_date: Mapped[date] = mapped_column(
        Date, nullable=False
    )
    encounter_type: Mapped[str] = mapped_column(
        String, nullable=False
    )


class ClinicalDocumentRecord(Base):
    __tablename__ = "clinical_documents"

    __table_args__ = (
        CheckConstraint(
            "document_type IN "
            "('progress_note', 'lab_report', 'discharge_summary')",
            name="ck_document_type",
        ),
    )

    id: Mapped[str] = mapped_column(
        String, primary_key=True
    )
    encounter_id: Mapped[str] = mapped_column(
        ForeignKey("encounters.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    document_date: Mapped[date] = mapped_column(
        Date, nullable=False
    )
    document_type: Mapped[str] = mapped_column(
        String, nullable=False
    )
    source_text: Mapped[str] = mapped_column(
        Text, nullable=False
    )


class AnalysisRunRecord(Base):
    __tablename__ = "analysis_runs"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True
    )

    document_id: Mapped[str] = mapped_column(
        ForeignKey(
            "clinical_documents.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
        index=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    document_snapshot: Mapped[dict] = mapped_column(
        JSON, nullable=False
    )

    extraction: Mapped[dict] = mapped_column(
        JSON, nullable=False
    )

    validation: Mapped[dict] = mapped_column(
        JSON, nullable=False
    )

    config: Mapped[dict] = mapped_column(
        JSON, nullable=False
    )


class ReviewEventRecord(Base):
    __tablename__ = "review_events"

    __table_args__ = (
        CheckConstraint(
            "decision IN "
            "('confirmed', 'corrected', 'rejected')",
            name="ck_review_decision",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    run_id: Mapped[str] = mapped_column(
        ForeignKey(
            "analysis_runs.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
        index=True,
    )

    entity_id: Mapped[str] = mapped_column(
        String,
        nullable=False,
    )

    reviewer: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    decision: Mapped[str] = mapped_column(
        String,
        nullable=False,
    )

    comment: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    effective_entity: Mapped[dict | None] = mapped_column(
        JSON(none_as_null=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )