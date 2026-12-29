
import json

import httpx
import pytest

from app.document_loader import load_synthetic_dataset
from app.ollama_extractor import (
    ExtractionProviderError,
    OllamaExtractor,
)
from app.seed_database import MANIFEST_PATH


@pytest.fixture
def document():
    return load_synthetic_dataset(MANIFEST_PATH).documents[0]


def mock_ollama_response(monkeypatch, quote):
    model_output = {
        "entities": [
            {
                "category": "medication",
                "name": "Metformin",
                "assertion": "affirmed",
                "dosage": "500 mg",
                "frequency": "twice daily",
                "quote": quote,
            }
        ]
    }

    def mock_post(url, **kwargs):
        return httpx.Response(
            200,
            json={
                "message": {
                    "content": json.dumps(model_output)
                }
            },
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(httpx, "post", mock_post)


def test_ollama_structured_extraction(monkeypatch, document):
    mock_ollama_response(
        monkeypatch,
        "Metformin 500 mg twice daily.",
    )

    result = OllamaExtractor(
        model="llama3.2:3b"
    ).extract(document)

    assert result.extractor == "ollama:llama3.2:3b"
    assert len(result.entities) == 1
    assert result.entities[0].name == "Metformin"

    evidence = result.entities[0].evidence

    assert (
        document.source_text[evidence.start:evidence.end]
        == evidence.quote
    )


def test_reject_invented_ollama_evidence(monkeypatch, document):
    mock_ollama_response(
        monkeypatch,
        "Metformin 1000 mg twice daily.",
    )

    with pytest.raises(
        ExtractionProviderError,
        match="invalid or unsupported evidence",
    ):
        OllamaExtractor().extract(document)


def test_ollama_unavailable(monkeypatch, document):

    def mock_post(url, **kwargs):
        raise httpx.ConnectError("Connection unavailable")

    monkeypatch.setattr(httpx, "post", mock_post)

    with pytest.raises(
        ExtractionProviderError,
        match="unavailable",
    ):
        OllamaExtractor().extract(document)
