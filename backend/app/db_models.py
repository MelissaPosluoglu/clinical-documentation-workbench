
from datetime import date

from sqlalchemy import (
    CheckConstraint,
    Date,
    ForeignKey,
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
