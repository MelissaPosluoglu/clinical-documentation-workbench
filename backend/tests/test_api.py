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

def test_analysis_persistence(client):
    response = client.post(
        "/api/documents/DOC-001/analyze"
    )

    assert response.status_code == 200

    analysis = response.json()

    assert analysis["run_id"]
    assert analysis["created_at"]

    stored = client.get(
        f"/api/analyses/{analysis['run_id']}"
    )

    assert stored.status_code == 200
    assert stored.json() == analysis


def test_multiple_analysis_runs(client):
    endpoint = "/api/documents/DOC-001/analyze"

    first = client.post(endpoint)
    second = client.post(endpoint)

    assert first.status_code == 200
    assert second.status_code == 200

    assert (
        first.json()["run_id"]
        != second.json()["run_id"]
    )

    response = client.get(
        "/api/documents/DOC-001/analyses"
    )

    assert response.status_code == 200
    assert len(response.json()) == 2


def test_analysis_preserves_document_snapshot(client):
    response = client.post(
        "/api/documents/DOC-001/analyze"
    )

    assert response.status_code == 200

    original = client.get(
        "/api/documents/DOC-001"
    ).json()

    assert response.json()["document"] == original


def test_unknown_analysis(client):
    response = client.get(
        "/api/analyses/unknown"
    )

    assert response.status_code == 404


def test_list_analyses_unknown_document(client):
    response = client.get(
        "/api/documents/DOC-UNKNOWN/analyses"
    )

    assert response.status_code == 404


def create_test_analysis(client):
    response = client.post(
        "/api/documents/DOC-001/analyze"
    )
    assert response.status_code == 200
    return response.json()


def test_review_pending(client):
    analysis = create_test_analysis(client)

    response = client.get(
        f"/api/analyses/{analysis['run_id']}/review-state"
    )

    assert response.status_code == 200
    assert response.json()["status"] == "pending"
    assert response.json()["reviewed_count"] == 0


def test_confirm_entity(client):
    analysis = create_test_analysis(client)
    entity = analysis["extraction"]["entities"][0]

    response = client.post(
        f"/api/analyses/{analysis['run_id']}/reviews",
        json={
            "entity_id": entity["id"],
            "reviewer": "Demo Reviewer",
            "decision": "confirmed",
        },
    )

    assert response.status_code == 201
    assert response.json()["decision"] == "confirmed"
    assert response.json()["effective_entity"] == entity


def test_review_completed(client):
    analysis = create_test_analysis(client)
    run_id = analysis["run_id"]

    for entity in analysis["extraction"]["entities"]:
        response = client.post(
            f"/api/analyses/{run_id}/reviews",
            json={
                "entity_id": entity["id"],
                "reviewer": "Demo Reviewer",
                "decision": "confirmed",
            },
        )

        assert response.status_code == 201

    state = client.get(
        f"/api/analyses/{run_id}/review-state"
    ).json()

    assert state["status"] == "completed"
    assert state["reviewed_count"] == state["total_entities"]


def test_reject_entity(client):
    analysis = create_test_analysis(client)
    entity = analysis["extraction"]["entities"][0]

    response = client.post(
        f"/api/analyses/{analysis['run_id']}/reviews",
        json={
            "entity_id": entity["id"],
            "reviewer": "Demo Reviewer",
            "decision": "rejected",
            "comment": "Rejected for demonstration.",
        },
    )

    assert response.status_code == 201
    assert response.json()["decision"] == "rejected"
    assert response.json()["effective_entity"] is None


def test_correct_entity(client):
    analysis = create_test_analysis(client)
    entity = analysis["extraction"]["entities"][0]

    corrected = dict(entity)
    corrected["name"] = entity["name"].upper()

    response = client.post(
        f"/api/analyses/{analysis['run_id']}/reviews",
        json={
            "entity_id": entity["id"],
            "reviewer": "Demo Reviewer",
            "decision": "corrected",
            "corrected_entity": corrected,
            "comment": "Normalize capitalization.",
        },
    )

    assert response.status_code == 201
    assert response.json()["effective_entity"] == corrected

    original = client.get(
        f"/api/analyses/{analysis['run_id']}"
    ).json()

    assert original["extraction"]["entities"][0] == entity


def test_review_history(client):
    analysis = create_test_analysis(client)
    entity = analysis["extraction"]["entities"][0]
    run_id = analysis["run_id"]

    for decision in ["confirmed", "rejected"]:
        response = client.post(
            f"/api/analyses/{run_id}/reviews",
            json={
                "entity_id": entity["id"],
                "reviewer": "Demo Reviewer",
                "decision": decision,
                "comment": "Review history test.",
            },
        )
        assert response.status_code == 201

    history = client.get(
        f"/api/analyses/{run_id}/reviews"
    ).json()

    assert len(history) == 2
    assert history[0]["decision"] == "confirmed"
    assert history[1]["decision"] == "rejected"

    state = client.get(
        f"/api/analyses/{run_id}/review-state"
    ).json()

    assert state["items"][0]["status"] == "rejected"
    assert state["reviewed_count"] == 1


def test_reject_unsupported_correction(client):
    analysis = create_test_analysis(client)
    entity = analysis["extraction"]["entities"][0]

    corrected = dict(entity)
    corrected["name"] = "Unsupported clinical statement"

    response = client.post(
        f"/api/analyses/{analysis['run_id']}/reviews",
        json={
            "entity_id": entity["id"],
            "reviewer": "Demo Reviewer",
            "decision": "corrected",
            "corrected_entity": corrected,
            "comment": "Invalid evidence test.",
        },
    )

    assert response.status_code == 422


def test_correction_requires_entity(client):
    analysis = create_test_analysis(client)
    entity = analysis["extraction"]["entities"][0]

    response = client.post(
        f"/api/analyses/{analysis['run_id']}/reviews",
        json={
            "entity_id": entity["id"],
            "reviewer": "Demo Reviewer",
            "decision": "corrected",
            "comment": "Missing correction.",
        },
    )

    assert response.status_code == 422


def test_review_unknown_entity(client):
    analysis = create_test_analysis(client)

    response = client.post(
        f"/api/analyses/{analysis['run_id']}/reviews",
        json={
            "entity_id": "UNKNOWN",
            "reviewer": "Demo Reviewer",
            "decision": "confirmed",
        },
    )

    assert response.status_code == 404


def test_review_unknown_analysis(client):
    response = client.get(
        "/api/analyses/UNKNOWN/reviews"
    )

    assert response.status_code == 404


def test_fhir_export_bundle(client):
    from base64 import b64decode

    analysis = create_test_analysis(client)
    run_id = analysis["run_id"]

    response = client.get(
        f"/api/analyses/{run_id}/fhir"
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith(
        "application/fhir+json"
    )

    bundle = response.json()

    assert bundle["resourceType"] == "Bundle"
    assert bundle["type"] == "collection"
    assert len(bundle["entry"]) == 4

    entries = {
        entry["fullUrl"]: entry["resource"]
        for entry in bundle["entry"]
    }

    assert len(entries) == 4

    patient = next(
        resource for resource in entries.values()
        if resource["resourceType"] == "Patient"
    )

    encounter = next(
        resource for resource in entries.values()
        if resource["resourceType"] == "Encounter"
    )

    documents = [
        resource for resource in entries.values()
        if resource["resourceType"] == "DocumentReference"
    ]

    assert patient["identifier"][0]["value"] == "PT-001"
    assert encounter["class"]["code"] == "AMB"

    assert encounter["subject"]["reference"] in entries

    assert (
        entries[encounter["subject"]["reference"]]
        == patient
    )

    assert len(documents) == 2

    for document in documents:
        assert document["subject"]["reference"] in entries

        encounter_reference = (
            document["context"]["encounter"][0]["reference"]
        )

        assert entries[encounter_reference] == encounter

    source = next(
        document for document in documents
        if document["content"][0]["attachment"][
            "contentType"
        ].startswith("text/plain")
    )

    decoded = b64decode(
        source["content"][0]["attachment"]["data"]
    ).decode("utf-8")

    assert decoded == analysis["document"]["source_text"]


def test_fhir_export_review_history(client):
    import json
    from base64 import b64decode

    analysis = create_test_analysis(client)
    run_id = analysis["run_id"]
    entity = analysis["extraction"]["entities"][0]

    for decision in ["confirmed", "rejected"]:
        response = client.post(
            f"/api/analyses/{run_id}/reviews",
            json={
                "entity_id": entity["id"],
                "reviewer": "Demo Reviewer",
                "decision": decision,
                "comment": "FHIR export test.",
            },
        )

        assert response.status_code == 201

    response = client.get(
        f"/api/analyses/{run_id}/fhir"
    )

    assert response.status_code == 200

    bundle = response.json()

    report = next(
        entry["resource"]
        for entry in bundle["entry"]
        if entry["resource"]["resourceType"]
        == "DocumentReference"
        and entry["resource"]["content"][0]["attachment"][
            "contentType"
        ] == "application/json"
    )

    decoded = json.loads(
        b64decode(
            report["content"][0]["attachment"]["data"]
        )
    )

    assert decoded["synthetic_data_only"] is True
    assert decoded["analysis"]["run_id"] == run_id
    assert len(decoded["audit_history"]) == 2

    assert (
        decoded["review_state"]["items"][0]["status"]
        == "rejected"
    )

    assert decoded["review_state"]["reviewed_count"] == 1

    assert (
        decoded["analysis"]["extraction"]["entities"][0]
        == entity
    )


def test_fhir_export_unknown_analysis(client):
    response = client.get(
        "/api/analyses/UNKNOWN/fhir"
    )

    assert response.status_code == 404
