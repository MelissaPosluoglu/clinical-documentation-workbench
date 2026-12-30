import json
from base64 import b64encode
from datetime import datetime, timezone
from uuid import NAMESPACE_URL, uuid4, uuid5

from app.analysis_service import StoredAnalysis
from app.models import Encounter, Patient
from app.review_service import ReviewEvent, ReviewState


ENCOUNTER_CLASSES = {
    "outpatient": "AMB",
    "inpatient": "IMP",
    "emergency": "EMER",
}

IDENTIFIER_SYSTEM = "urn:clinical-documentation-workbench"


def resource_id(kind: str, identifier: str) -> str:
    return str(
        uuid5(
            NAMESPACE_URL,
            f"{IDENTIFIER_SYSTEM}:{kind}:{identifier}",
        )
    )


def reference(identifier: str) -> dict:
    return {"reference": f"urn:uuid:{identifier}"}


def synthetic_metadata() -> dict:
    return {
        "tag": [
            {
                "system": f"{IDENTIFIER_SYSTEM}:tags",
                "code": "synthetic-data",
                "display": "Synthetic data only",
            }
        ]
    }


def identifier(kind: str, value: str) -> list[dict]:
    return [
        {
            "system": f"{IDENTIFIER_SYSTEM}:{kind}",
            "value": value,
        }
    ]


def bundle_entry(resource: dict) -> dict:
    return {
        "fullUrl": f"urn:uuid:{resource['id']}",
        "resource": resource,
    }


def attachment(
    content: bytes,
    content_type: str,
    title: str,
    creation: str,
) -> dict:
    return {
        "contentType": content_type,
        "data": b64encode(content).decode("ascii"),
        "size": len(content),
        "title": title,
        "creation": creation,
    }


def build_fhir_bundle(
    patient: Patient,
    encounter: Encounter,
    analysis: StoredAnalysis,
    review_state: ReviewState,
    events: list[ReviewEvent],
) -> dict:

    document = analysis.document
    exported_at = datetime.now(timezone.utc).isoformat()

    patient_id = resource_id("Patient", patient.id)
    encounter_id = resource_id("Encounter", encounter.id)

    source_id = resource_id(
        "DocumentReference",
        f"source:{analysis.run_id}",
    )

    report_id = str(uuid4())

    patient_resource = {
        "resourceType": "Patient",
        "id": patient_id,
        "meta": synthetic_metadata(),
        "identifier": identifier("patient", patient.id),
        "name": [
            {"text": patient.display_name}
        ],
        "birthDate": patient.birth_date.isoformat(),
    }

    encounter_resource = {
        "resourceType": "Encounter",
        "id": encounter_id,
        "meta": synthetic_metadata(),
        "identifier": identifier("encounter", encounter.id),
        "status": "unknown",
        "class": {
            "system": (
                "http://terminology.hl7.org/CodeSystem/v3-ActCode"
            ),
            "code": ENCOUNTER_CLASSES[encounter.encounter_type],
        },
        "subject": reference(patient_id),
        "period": {
            "start": encounter.encounter_date.isoformat()
        },
    }

    source_resource = {
        "resourceType": "DocumentReference",
        "id": source_id,
        "meta": synthetic_metadata(),
        "identifier": identifier("document", document.id),
        "status": "current",
        "type": {
            "text": document.document_type.replace("_", " ")
        },
        "subject": reference(patient_id),
        "description": (
            "Original synthetic clinical document snapshot."
        ),
        "content": [
            {
                "attachment": attachment(
                    document.source_text.encode("utf-8"),
                    "text/plain; charset=utf-8",
                    document.id,
                    document.document_date.isoformat(),
                )
            }
        ],
        "context": {
            "encounter": [reference(encounter_id)]
        },
    }

    report = {
        "synthetic_data_only": True,
        "scope": (
            "Documentation quality review. "
            "Not clinical diagnosis or treatment advice."
        ),
        "exported_at": exported_at,
        "analysis": analysis.model_dump(mode="json"),
        "review_state": review_state.model_dump(mode="json"),
        "audit_history": [
            event.model_dump(mode="json")
            for event in events
        ],
    }

    report_content = json.dumps(
        report,
        ensure_ascii=False,
        indent=2,
    ).encode("utf-8")

    report_resource = {
        "resourceType": "DocumentReference",
        "id": report_id,
        "meta": synthetic_metadata(),
        "identifier": identifier("analysis", analysis.run_id),
        "status": "current",
        "type": {
            "text": "Documentation quality review report"
        },
        "subject": reference(patient_id),
        "date": exported_at,
        "description": (
            "Synthetic extraction results, validation findings "
            "and human review history. Not clinical approval."
        ),
        "content": [
            {
                "attachment": attachment(
                    report_content,
                    "application/json",
                    "Clinical documentation review report",
                    exported_at,
                )
            }
        ],
        "context": {
            "encounter": [reference(encounter_id)],
            "related": [reference(source_id)],
        },
    }

    return {
        "resourceType": "Bundle",
        "id": str(uuid4()),
        "meta": synthetic_metadata(),
        "type": "collection",
        "timestamp": exported_at,
        "entry": [
            bundle_entry(patient_resource),
            bundle_entry(encounter_resource),
            bundle_entry(source_resource),
            bundle_entry(report_resource),
        ],
    }
