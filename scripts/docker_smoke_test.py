import argparse
import json
from base64 import b64decode
from urllib.request import Request, urlopen


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--base-url",
        default="http://127.0.0.1:8082",
    )

    args = parser.parse_args()
    base_url = args.base_url.rstrip("/")

    def request(path, method="GET", body=None):
        data = (
            json.dumps(body).encode("utf-8")
            if body is not None
            else None
        )

        req = Request(
            base_url + path,
            data=data,
            method=method,
            headers={"Content-Type": "application/json"},
        )

        with urlopen(req, timeout=30) as response:
            content = response.read()
            return response.status, response.headers, content

    def get_json(path):
        status, _, content = request(path)
        assert status == 200
        return json.loads(content)

    status, _, content = request("/")
    assert status == 200
    assert b"Clinical Documentation Workbench" in content

    print("[PASS] Production frontend")

    assert get_json("/health")["status"] == "ok"

    print("[PASS] Backend health")

    patients = get_json("/api/patients")
    assert any(patient["id"] == "PT-001" for patient in patients)

    print("[PASS] PostgreSQL connectivity and synthetic records")

    original = get_json("/api/documents/DOC-002")

    status, _, content = request(
        "/api/documents/DOC-002/analyze?provider=rule-based",
        method="POST",
        body={},
    )

    assert status == 200

    analysis = json.loads(content)
    run_id = analysis["run_id"]

    assert len(analysis["extraction"]["entities"]) == 3
    assert len(analysis["validation"]["issues"]) == 2

    print("[PASS] Extraction and documentation validation")

    entity = analysis["extraction"]["entities"][0]

    status, _, _ = request(
        f"/api/analyses/{run_id}/reviews",
        method="POST",
        body={
            "entity_id": entity["id"],
            "reviewer": "Docker Smoke Test",
            "decision": "confirmed",
        },
    )

    assert status == 201

    state = get_json(
        f"/api/analyses/{run_id}/review-state"
    )

    assert state["reviewed_count"] == 1

    print("[PASS] Review workflow and persistence")

    status, headers, content = request(
        f"/api/analyses/{run_id}/fhir"
    )

    assert status == 200
    assert headers["Content-Type"].startswith(
        "application/fhir+json"
    )

    bundle = json.loads(content)

    assert bundle["resourceType"] == "Bundle"
    assert bundle["type"] == "collection"
    assert len(bundle["entry"]) == 4

    resources = [
        entry["resource"]
        for entry in bundle["entry"]
    ]

    source = next(
        resource
        for resource in resources
        if resource["resourceType"] == "DocumentReference"
        and resource["content"][0]["attachment"][
            "contentType"
        ].startswith("text/plain")
    )

    decoded = b64decode(
        source["content"][0]["attachment"]["data"]
    ).decode("utf-8")

    assert decoded == original["source_text"]

    print("[PASS] FHIR export and document preservation")
    print("All Docker integration checks passed.")


if __name__ == "__main__":
    main()
