
from collections.abc import Iterator
from contextlib import asynccontextmanager
from typing import Annotated
from typing import Literal

from app.ollama_extractor import (
    OllamaExtractor,
    ExtractionProviderError,
)

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from sqlalchemy import select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.database import create_database_engine
from app.db_models import (
    PatientRecord,
    EncounterRecord,
    ClinicalDocumentRecord,
)
from app.models import ClinicalDocument, Encounter, Patient
from app.extraction import RuleBasedExtractor
from app.extraction_models import ExtractionResult
from app.validation import (
    AnalysisResult,
    ValidationConfig,
    validate_extraction,
)

router = APIRouter()


def get_session(request: Request) -> Iterator[Session]:
    with request.app.state.session_factory() as session:
        yield session


DbSession = Annotated[Session, Depends(get_session)]


@router.get("/health")
def health_check(session: DbSession):
    session.execute(text("SELECT 1"))
    return {"status": "ok"}


@router.get("/api/patients", response_model=list[Patient])
def list_patients(session: DbSession):
    records = session.scalars(
        select(PatientRecord).order_by(PatientRecord.id)
    ).all()

    return [
        Patient.model_validate(record, from_attributes=True)
        for record in records
    ]


@router.get("/api/patients/{patient_id}", response_model=Patient)
def get_patient(patient_id: str, session: DbSession):
    record = session.get(PatientRecord, patient_id)

    if record is None:
        raise HTTPException(
            status_code=404, detail="Patient not found"
        )

    return Patient.model_validate(record, from_attributes=True)


@router.get(
    "/api/patients/{patient_id}/encounters",
    response_model=list[Encounter],
)
def list_patient_encounters(
    patient_id: str,
    session: DbSession,
):
    if session.get(PatientRecord, patient_id) is None:
        raise HTTPException(
            status_code=404, detail="Patient not found"
        )

    records = session.scalars(
        select(EncounterRecord)
        .where(EncounterRecord.patient_id == patient_id)
        .order_by(EncounterRecord.encounter_date, EncounterRecord.id)
    ).all()

    return [
        Encounter.model_validate(record, from_attributes=True)
        for record in records
    ]


@router.get(
    "/api/encounters/{encounter_id}/documents",
    response_model=list[ClinicalDocument],
)
def list_encounter_documents(
    encounter_id: str,
    session: DbSession,
):
    if session.get(EncounterRecord, encounter_id) is None:
        raise HTTPException(
            status_code=404, detail="Encounter not found"
        )

    records = session.scalars(
        select(ClinicalDocumentRecord)
        .where(
            ClinicalDocumentRecord.encounter_id == encounter_id
        )
        .order_by(
            ClinicalDocumentRecord.document_date,
            ClinicalDocumentRecord.id,
        )
    ).all()

    return [
        ClinicalDocument.model_validate(
            record, from_attributes=True
        )
        for record in records
    ]


@router.get(
    "/api/documents/{document_id}",
    response_model=ClinicalDocument,
)
def get_document(document_id: str, session: DbSession):
    record = session.get(
        ClinicalDocumentRecord, document_id
    )

    if record is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found",
        )

    return ClinicalDocument.model_validate(
        record, from_attributes=True
    )

@router.post(
    "/api/documents/{document_id}/extract",
    response_model=ExtractionResult,
)
def extract_document(
    document_id: str,
    session: DbSession,
    provider: Literal["rule-based", "ollama"] = "rule-based",
):
    document = get_document(document_id, session)

    extractor = (
        OllamaExtractor()
        if provider == "ollama"
        else RuleBasedExtractor()
    )

    try:
        return extractor.extract(document)

    except ExtractionProviderError as error:
        raise HTTPException(
            status_code=502,
            detail=str(error),
        ) from error


@router.post(
    "/api/documents/{document_id}/analyze",
    response_model=AnalysisResult,
)
def analyze_document(
    document_id: str,
    session: DbSession,
    provider: Literal["rule-based", "ollama"] = "rule-based",
    config: ValidationConfig | None = None,
):
    document = get_document(document_id, session)

    extraction = extract_document(
        document_id,
        session,
        provider,
    )

    validation = validate_extraction(
        document,
        extraction,
        config,
    )

    return AnalysisResult(
        extraction=extraction,
        validation=validation,
    )



def create_app(engine: Engine | None = None) -> FastAPI:

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        db_engine = (
            engine
            if engine is not None
            else create_database_engine()
        )

        application.state.session_factory = sessionmaker(
            bind=db_engine,
            expire_on_commit=False,
        )

        try:
            with db_engine.connect() as connection:
                connection.execute(text("SELECT 1"))

            yield

        finally:
            if engine is None:
                db_engine.dispose()

    application = FastAPI(
        title="Clinical Documentation Workbench",
        description="REST API for synthetic clinical documentation.",
        version="0.2.0",
        lifespan=lifespan,
    )

    application.include_router(router)

    return application


app = create_app()
