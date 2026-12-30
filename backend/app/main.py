
from collections.abc import Iterator
from contextlib import asynccontextmanager
from typing import Annotated
from typing import Literal

from app.ollama_extractor import (
    OllamaExtractor,
    ExtractionProviderError,
)

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from app.fhir_export import build_fhir_bundle
from app.review_service import build_review_state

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


from app.db_models import AnalysisRunRecord
from app.analysis_service import (
    StoredAnalysis,
    save_analysis,
    serialize_analysis,
)


from app.review_service import (
    ReviewRequest,
    ReviewEvent,
    ReviewState,
    UnknownEntityError,
    record_review,
    list_review_events,
    get_review_state,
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
    response_model=StoredAnalysis,
)
def analyze_document(
    document_id: str,
    session: DbSession,
    provider: Literal["rule-based", "ollama"] = "rule-based",
    config: ValidationConfig | None = None,
):
    document = get_document(document_id, session)
    config = config or ValidationConfig()

    extraction = extract_document(
        document_id, session, provider
    )

    validation = validate_extraction(
        document, extraction, config
    )

    result = AnalysisResult(
        extraction=extraction,
        validation=validation,
    )

    return save_analysis(
        session, document, result, config
    )


@router.get(
    "/api/documents/{document_id}/analyses",
    response_model=list[StoredAnalysis],
)
def list_document_analyses(
    document_id: str,
    session: DbSession,
):
    get_document(document_id, session)

    records = session.scalars(
        select(AnalysisRunRecord)
        .where(
            AnalysisRunRecord.document_id == document_id
        )
        .order_by(
            AnalysisRunRecord.created_at.desc(),
            AnalysisRunRecord.id.desc(),
        )
    ).all()

    return [
        serialize_analysis(record)
        for record in records
    ]


@router.get(
    "/api/analyses/{run_id}",
    response_model=StoredAnalysis,
)
def get_analysis(
    run_id: str,
    session: DbSession,
):
    record = session.get(AnalysisRunRecord, run_id)

    if record is None:
        raise HTTPException(
            status_code=404,
            detail="Analysis not found",
        )

    return serialize_analysis(record)



@router.post(
    "/api/analyses/{run_id}/reviews",
    response_model=ReviewEvent,
    status_code=201,
)
def create_review(
    run_id: str,
    review: ReviewRequest,
    session: DbSession,
):
    analysis = get_analysis(run_id, session)

    try:
        return record_review(
            session,
            analysis,
            review,
        )

    except UnknownEntityError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error),
        ) from error

    except ValueError as error:
        raise HTTPException(
            status_code=422,
            detail=str(error),
        ) from error


@router.get(
    "/api/analyses/{run_id}/reviews",
    response_model=list[ReviewEvent],
)
def list_analysis_reviews(
    run_id: str,
    session: DbSession,
):
    get_analysis(run_id, session)

    return list_review_events(
        session,
        run_id,
    )


@router.get(
    "/api/analyses/{run_id}/review-state",
    response_model=ReviewState,
)
def read_review_state(
    run_id: str,
    session: DbSession,
):
    analysis = get_analysis(run_id, session)

    return get_review_state(
        session,
        analysis,
    )




class FHIRResponse(JSONResponse):
    media_type = "application/fhir+json"


@router.get(
    "/api/analyses/{run_id}/fhir",
    response_class=FHIRResponse,
    tags=["FHIR"],
)
def export_fhir(run_id: str, session: DbSession):
    analysis = get_analysis(run_id, session)

    encounter_record = session.get(
        EncounterRecord,
        analysis.document.encounter_id,
    )

    if encounter_record is None:
        raise HTTPException(
            status_code=409,
            detail="Analysis encounter is unavailable.",
        )

    encounter = Encounter.model_validate(
        encounter_record,
        from_attributes=True,
    )

    patient = get_patient(encounter.patient_id, session)

    events = list_review_events(session, run_id)
    review_state = build_review_state(analysis, events)

    bundle = build_fhir_bundle(
        patient,
        encounter,
        analysis,
        review_state,
        events,
    )

    return FHIRResponse(
        content=bundle,
        headers={"Cache-Control": "no-store"},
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
        version="1.0.0",
        lifespan=lifespan,
    )

    application.include_router(router)

    return application


app = create_app()
