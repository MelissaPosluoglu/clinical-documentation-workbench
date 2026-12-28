
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request

from app.document_loader import (
    ClinicalDataset,
    load_synthetic_dataset,
)
from app.models import ClinicalDocument, Encounter, Patient


MANIFEST_PATH = (
    Path(__file__).resolve().parents[2]
    / "data"
    / "synthetic"
    / "manifest.json"
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.dataset = load_synthetic_dataset(MANIFEST_PATH)
    yield


app = FastAPI(
    title="Clinical Documentation Workbench",
    description="REST API for synthetic clinical documentation.",
    version="0.1.0",
    lifespan=lifespan,
)


def get_dataset(request: Request) -> ClinicalDataset:
    return request.app.state.dataset


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/patients", response_model=list[Patient])
def list_patients(
    dataset: ClinicalDataset = Depends(get_dataset),
):
    return dataset.patients


@app.get("/api/patients/{patient_id}", response_model=Patient)
def get_patient(
    patient_id: str,
    dataset: ClinicalDataset = Depends(get_dataset),
):
    for patient in dataset.patients:
        if patient.id == patient_id:
            return patient

    raise HTTPException(
        status_code=404,
        detail="Patient not found",
    )


@app.get(
    "/api/patients/{patient_id}/encounters",
    response_model=list[Encounter],
)
def list_patient_encounters(
    patient_id: str,
    dataset: ClinicalDataset = Depends(get_dataset),
):
    if not any(
        patient.id == patient_id
        for patient in dataset.patients
    ):
        raise HTTPException(
            status_code=404,
            detail="Patient not found",
        )

    return [
        encounter
        for encounter in dataset.encounters
        if encounter.patient_id == patient_id
    ]


@app.get(
    "/api/encounters/{encounter_id}/documents",
    response_model=list[ClinicalDocument],
)
def list_encounter_documents(
    encounter_id: str,
    dataset: ClinicalDataset = Depends(get_dataset),
):
    if not any(
        encounter.id == encounter_id
        for encounter in dataset.encounters
    ):
        raise HTTPException(
            status_code=404,
            detail="Encounter not found",
        )

    return [
        document
        for document in dataset.documents
        if document.encounter_id == encounter_id
    ]


@app.get(
    "/api/documents/{document_id}",
    response_model=ClinicalDocument,
)
def get_document(
    document_id: str,
    dataset: ClinicalDataset = Depends(get_dataset),
):
    for document in dataset.documents:
        if document.id == document_id:
            return document

    raise HTTPException(
        status_code=404,
        detail="Document not found",
    )
