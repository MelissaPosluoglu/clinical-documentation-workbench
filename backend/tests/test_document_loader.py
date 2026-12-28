
import json
import shutil
from pathlib import Path

import pytest

from app.document_loader import load_synthetic_dataset


DATASET_ROOT = (
    Path(__file__).resolve().parents[2]
    / "data"
    / "synthetic"
)


@pytest.fixture
def temporary_manifest(tmp_path):
    dataset_path = tmp_path / "synthetic"
    shutil.copytree(DATASET_ROOT, dataset_path)

    return dataset_path / "manifest.json"


def test_load_synthetic_dataset():
    dataset = load_synthetic_dataset(
        DATASET_ROOT / "manifest.json"
    )

    assert len(dataset.patients) == 1
    assert len(dataset.encounters) == 2
    assert len(dataset.documents) == 2


def test_preserve_source_document():
    dataset = load_synthetic_dataset(
        DATASET_ROOT / "manifest.json"
    )

    expected_text = (
        DATASET_ROOT / "documents" / "DOC-001.txt"
    ).read_bytes().decode("utf-8")

    assert dataset.documents[0].source_text == expected_text


def test_reject_unknown_patient(temporary_manifest):
    data = json.loads(
        temporary_manifest.read_text(encoding="utf-8-sig")
    )

    data["encounters"][0]["patient_id"] = "PT-UNKNOWN"

    temporary_manifest.write_text(
        json.dumps(data),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="Unknown patient ID"):
        load_synthetic_dataset(temporary_manifest)


def test_reject_unknown_encounter(temporary_manifest):
    data = json.loads(
        temporary_manifest.read_text(encoding="utf-8-sig")
    )

    data["documents"][0]["encounter_id"] = "ENC-UNKNOWN"

    temporary_manifest.write_text(
        json.dumps(data),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="Unknown encounter ID"):
        load_synthetic_dataset(temporary_manifest)



@pytest.mark.parametrize(
    "collection, entity",
    [
        ("patients", "patient"),
        ("encounters", "encounter"),
        ("documents", "document"),
    ],
)
def test_reject_duplicate_ids(
    temporary_manifest, collection, entity
):
    data = json.loads(
        temporary_manifest.read_text(encoding="utf-8-sig")
    )

    data[collection].append(data[collection][0])

    temporary_manifest.write_text(
        json.dumps(data),
        encoding="utf-8",
    )

    with pytest.raises(
        ValueError, match=f"Duplicate {entity} IDs"
    ):
        load_synthetic_dataset(temporary_manifest)


@pytest.mark.parametrize(
    "file_path",
    [
        "documents/../outside.txt",
        "documents/DOC-001.pdf",
    ],
)
def test_reject_invalid_document_path(
    temporary_manifest, file_path
):
    data = json.loads(
        temporary_manifest.read_text(encoding="utf-8-sig")
    )

    data["documents"][0]["file"] = file_path

    temporary_manifest.write_text(
        json.dumps(data),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="Invalid document path"):
        load_synthetic_dataset(temporary_manifest)
