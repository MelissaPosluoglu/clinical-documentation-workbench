# Clinical Documentation Workbench

Evidence-linked, AI-assisted clinical documentation review
and structured healthcare data management using synthetic patient records.

[![Backend CI](https://github.com/MelissaPosluoglu/clinical-documentation-workbench/actions/workflows/backend-ci.yml/badge.svg)](https://github.com/MelissaPosluoglu/clinical-documentation-workbench/actions/workflows/backend-ci.yml)
[![Frontend CI](https://github.com/MelissaPosluoglu/clinical-documentation-workbench/actions/workflows/frontend-ci.yml/badge.svg)](https://github.com/MelissaPosluoglu/clinical-documentation-workbench/actions/workflows/frontend-ci.yml)
[![Docker Integration](https://github.com/MelissaPosluoglu/clinical-documentation-workbench/actions/workflows/docker-ci.yml/badge.svg)](https://github.com/MelissaPosluoglu/clinical-documentation-workbench/actions/workflows/docker-ci.yml)
![License](https://img.shields.io/badge/license-MIT-green)

## Overview

Clinical documentation often contains unstructured information,
incomplete medication details, and statements that require
careful interpretation before they can be represented as structured data.

Clinical Documentation Workbench explores how deterministic rules,
local language models, source-grounded extraction, and human review
can support a traceable documentation quality workflow.

The system is designed as a medical informatics and software
engineering demonstrator. All patient records are synthetic.

![Clinical review dashboard](docs/images/clinical-review.png)

## Core Features

| Feature | Description |
|---|---|
| Clinical data management | Patient records, encounters, and original clinical documents |
| Information extraction | Extraction of explicitly documented diagnoses, medications, and investigations |
| Local language model | Optional Ollama integration with structured output validation |
| Evidence grounding | Extracted information linked to exact source quotations and character offsets |
| Documentation validation | Configurable checks for incomplete or conflicting documentation |
| Human-in-the-loop review | Confirm, correct, or reject extracted information |
| Audit trail | Persistent history of review decisions |
| Interoperability | FHIR R4-oriented documentation bundle export |
| Evaluation | Reproducible comparison of rule-based and LLM extraction |
| Deployment | Containerized application with automated integration checks |

## Documentation Quality and Human Review

The application does not automatically resolve missing clinical
information or generate treatment recommendations.

Instead, it identifies predefined documentation issues and
presents them alongside the original source text for human review.

![Documentation validation findings](docs/images/validation-findings.png)

The workflow distinguishes between extracted information,
validation findings, and human review decisions.

Completed reviews remain traceable through stored analysis runs
and review events.

## System Architecture

The system follows a modular monolith architecture with
a separate React frontend and FastAPI backend.

```mermaid
flowchart TD
    U[Clinical reviewer]
    UI[React and TypeScript]
    N[Nginx reverse proxy]
    API[FastAPI]
    E[Information extraction]
    V[Documentation validation]
    R[Human review and audit]
    F[FHIR R4 export]
    DB[(PostgreSQL)]
    LLM[Local Ollama model]

    U --> UI
    UI --> N
    N --> API
    API --> E
    API --> V
    API --> R
    API --> F
    E -. Optional .-> LLM
    API --> DB
```

### Processing Workflow

1. Load a synthetic clinical document.
2. Select a rule-based or local LLM extraction provider.
3. Extract structured clinical information.
4. Verify evidence against the original document.
5. Apply configurable documentation validation rules.
6. Persist the analysis and original document snapshot.
7. Record human review decisions.
8. Export the documentation and analysis results.

## Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | React, TypeScript, Vite, Lucide |
| Backend | Python 3.11, FastAPI, Pydantic |
| Persistence | PostgreSQL, SQLAlchemy, Alembic |
| Local AI | Ollama, Llama 3.2 3B |
| Interoperability | FHIR R4 |
| Testing | pytest, HTTP integration testing, ESLint |
| Deployment | Docker, Docker Compose, Nginx |
| CI | GitHub Actions |

## Getting Started

### Prerequisites

- Git
- Docker and Docker Compose
- Ollama is optional for local LLM extraction

### 1. Clone the repository

```bash
git clone https://github.com/MelissaPosluoglu/clinical-documentation-workbench.git
cd clinical-documentation-workbench
```

### 2. Configure the local environment

Create a `.env` file using `.env.example` as a template
and replace the placeholder with a strong local database password.

On Windows PowerShell:

```powershell
if (-not (Test-Path .env)) {
    Copy-Item .env.example .env
}
notepad .env
```

Do not commit the `.env` file or change the password of an existing
database volume without updating its database credentials.

### 3. Start the application

```bash
docker compose up -d --build --wait
```

The application automatically applies database migrations
and imports the synthetic demonstration dataset.

| Service | Address |
|---|---|
| Review dashboard | http://127.0.0.1:8082 |
| OpenAPI documentation | http://127.0.0.1:8082/docs |
| Health endpoint | http://127.0.0.1:8082/health |

The default deployment is restricted to localhost.

### Optional: Local LLM

The rule-based provider works without an installed language model.

To enable LLM extraction, install Ollama and make the
`llama3.2:3b` model available:

```bash
ollama pull llama3.2:3b
```

Docker uses `host.docker.internal:11434` to access the host's
Ollama instance by default. Host connectivity depends on the
Docker environment and local Ollama configuration.

The model and endpoint can be configured through
`OLLAMA_MODEL` and `CLINICAL_OLLAMA_BASE_URL`.

### Stop the application

```bash
docker compose down
```

The named PostgreSQL volume preserves the stored data.

## Extraction Evaluation

A handcrafted benchmark of six synthetic documents containing
14 reference entities compares the deterministic baseline with
local Llama 3.2 inference.

| Metric | Rule-based | Llama 3.2 3B |
|---|---:|---:|
| Precision | 100.00% | 81.82% |
| Recall | 57.14% | 64.29% |
| F1 score | 72.73% | 72.00% |
| Exact document matches | 4/6 | 4/6 |
| Failed cases | 0 | 1 |

The language model demonstrated broader vocabulary coverage,
while the deterministic baseline achieved higher precision
and a slightly higher F1 score in this benchmark.

One LLM response failed evidence validation and was retained
as a failed case rather than excluded from the evaluation.

These results illustrate engineering trade-offs between
deterministic extraction and local generative models.
They do not establish clinical accuracy or safety.

Detailed methodology, results, and reproducibility instructions:
[Extraction Evaluation](docs/evaluation/README.md).

## FHIR Interoperability

The application provides a FHIR R4-oriented collection Bundle
containing:

- Patient
- Encounter
- DocumentReference for the original clinical document
- DocumentReference for the structured analysis report

The export preserves the original document and includes
review information in the analysis report.

The implementation is a limited documentation export,
not a complete FHIR server. Full standards conformance
has not been verified using an external FHIR validator.

## API

Selected endpoints:

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Application and database health |
| GET | `/api/patients` | List patients |
| GET | `/api/documents/{document_id}` | Retrieve source document |
| POST | `/api/documents/{document_id}/analyze` | Run and persist an analysis |
| GET | `/api/documents/{document_id}/analyses` | List analysis runs |
| POST | `/api/analyses/{run_id}/reviews` | Record a review decision |
| GET | `/api/analyses/{run_id}/reviews` | Retrieve review history |
| GET | `/api/analyses/{run_id}/fhir` | Export FHIR documentation bundle |

Interactive API documentation is available at `/docs`.

## Testing and Engineering Quality

The project includes 78 automated backend tests covering:

- Data model and referential integrity validation
- REST API behavior
- Database persistence
- Evidence-grounded information extraction
- Documentation validation
- Human review and review history
- FHIR export
- Extraction evaluation

Frontend linting, TypeScript compilation, production builds,
and Docker smoke tests are integrated into GitHub Actions.

### Run backend tests

With Python 3.11 and an active virtual environment:

```bash
pip install -r backend/requirements.txt
cd backend
python -m pytest -v
```

### Run frontend checks

```bash
cd frontend
npm ci
npm run lint
npm run build
```

### Run Docker integration checks

With the Docker application running, execute from the
repository root:

```bash
python scripts/docker_smoke_test.py
```

The smoke test creates a synthetic analysis and review event
to verify the complete application workflow.

## Repository Structure

```text
clinical-documentation-workbench/
├── backend/
│   ├── app/                 # API and domain services
│   ├── migrations/          # Alembic database migrations
│   └── tests/               # Automated backend tests
├── frontend/
│   └── src/                 # Clinical review interface
├── data/
│   ├── synthetic/           # Synthetic patient records
│   └── evaluation/          # Benchmark reference cases
├── docs/
│   ├── evaluation/          # Evaluation reports
│   └── images/              # Application screenshots
├── scripts/                 # Integration smoke tests
├── .github/workflows/       # Continuous integration
└── compose.yaml             # Container orchestration
```

## Project Scope and Limitations

- Uses synthetic patient data exclusively.
- Does not generate diagnoses or treatment recommendations.
- Requires human review of extracted information.
- Evidence matching does not guarantee clinical correctness.
- The evaluation dataset is small and not independently
  or clinically validated.
- Reviewer identities are demonstration identities,
  not authenticated clinical users.
- The audit trail is not a tamper-proof compliance system.
- Not intended for real patient data, clinical deployment,
  or clinical decision-making.

## Further Documentation

- [Project Requirements](docs/requirements.md)
- [System Architecture](docs/architecture.md)
- [Extraction Evaluation](docs/evaluation/README.md)

## License

MIT License. See [LICENSE](LICENSE).