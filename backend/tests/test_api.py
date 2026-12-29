import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.seed_database import MANIFEST_PATH


@pytest.fixture
def client(seeded_engine):
    app = create_app(engine=seeded_engine)

    with TestClient(app) as test_client:
        yield test_client

def test_health_check(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_list_patients(client):
    response = client.get("/api/patients")

    assert response.status_code == 200

    patients = response.json()

    assert len(patients) == 1
    assert patients[0]["id"] == "PT-001"


def test_get_patient(client):
    response = client.get("/api/patients/PT-001")

    assert response.status_code == 200
    assert response.json()["id"] == "PT-001"
    assert response.json()["birth_date"] == "1980-05-12"


def test_list_patient_encounters(client):
    response = client.get(
        "/api/patients/PT-001/encounters"
    )

    assert response.status_code == 200

    encounters = response.json()

    assert len(encounters) == 2
    assert all(
        encounter["patient_id"] == "PT-001"
        for encounter in encounters
    )


def test_list_encounter_documents(client):
    response = client.get(
        "/api/encounters/ENC-001/documents"
    )

    assert response.status_code == 200

    documents = response.json()

    assert len(documents) == 1
    assert documents[0]["id"] == "DOC-001"
    assert documents[0]["encounter_id"] == "ENC-001"


def test_get_document(client):
    response = client.get("/api/documents/DOC-001")

    assert response.status_code == 200

    document = response.json()

    original_text = (
        MANIFEST_PATH.parent
        / "documents"
        / "DOC-001.txt"
    ).read_bytes().decode("utf-8")

    assert document["id"] == "DOC-001"
    assert document["source_text"] == original_text


@pytest.mark.parametrize(
    "endpoint, expected_detail",
    [
        (
            "/api/patients/PT-UNKNOWN",
            "Patient not found",
        ),
        (
            "/api/patients/PT-UNKNOWN/encounters",
            "Patient not found",
        ),
        (
            "/api/encounters/ENC-UNKNOWN/documents",
            "Encounter not found",
        ),
        (
            "/api/documents/DOC-UNKNOWN",
            "Document not found",
        ),
    ],
)
def test_unknown_resource(client, endpoint, expected_detail):
    response = client.get(endpoint)

    assert response.status_code == 404
    assert response.json()["detail"] == expected_detail


def test_extract_document(client):
    response = client.post(
        "/api/documents/DOC-001/extract"
    )

    assert response.status_code == 200

    result = response.json()

    assert result["document_id"] == "DOC-001"
    assert len(result["entities"]) == 3


def test_extract_unknown_document(client):
    response = client.post(
        "/api/documents/DOC-UNKNOWN/extract"
    )

    assert response.status_code == 404



def test_invalid_extraction_provider(client):
    response = client.post(
        "/api/documents/DOC-001/extract"
        "?provider=unknown"
    )

    assert response.status_code == 422


def test_ollama_provider_failure(client, monkeypatch):
    from app.ollama_extractor import (
        OllamaExtractor,
        ExtractionProviderError,
    )

    def mock_extract(self, document):
        raise ExtractionProviderError("Ollama unavailable")

    monkeypatch.setattr(
        OllamaExtractor,
        "extract",
        mock_extract,
    )

    response = client.post(
        "/api/documents/DOC-001/extract"
        "?provider=ollama"
    )

    assert response.status_code == 502


def test_analyze_incomplete_document(client):
    response = client.post(
        "/api/documents/DOC-002/analyze"
    )

    assert response.status_code == 200

    result = response.json()

    assert result["validation"]["status"] == "review_required"
    assert len(result["validation"]["issues"]) == 2


def test_analyze_with_disabled_rules(client):
    response = client.post(
        "/api/documents/DOC-002/analyze",
        json={
            "check_missing_dosage": False,
            "check_missing_frequency": False,
        },
    )

    assert response.status_code == 200
    assert response.json()["validation"]["issues"] == []


def test_analyze_unknown_document(client):
    response = client.post(
        "/api/documents/DOC-UNKNOWN/analyze"
    )

    assert response.status_code == 404