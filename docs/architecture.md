
# System Architecture

## 1. Architecture Overview

The Clinical Documentation Workbench follows a modular monolith
architecture with a separate web frontend and backend API.

This approach provides clear separation of responsibilities while
avoiding the operational complexity of distributed microservices.

## 2. System Components

```mermaid
flowchart TD
    UI[React and TypeScript Frontend]
    API[FastAPI Backend]
    PM[Patient Management]
    DM[Document Management]
    EE[Extraction Engine]
    VE[Validation Engine]
    RS[Review Service]
    AS[Audit Service]
    DB[(PostgreSQL)]
    LLM[LLM Provider]

    UI <-->|REST API| API
    API --> PM
    API --> DM
    API --> EE
    API --> VE
    API --> RS
    API --> AS

    PM --> DB
    DM --> DB
    EE --> LLM
    EE --> DB
    VE --> DB
    RS --> DB
    AS --> DB
```

## 3. Backend Modules

| Module | Responsibility |
|---|---|
| Patient Management | Manage synthetic patient records and encounters |
| Document Management | Import and store clinical documents |
| Extraction Engine | Extract explicitly documented clinical information |
| Validation Engine | Identify documentation quality issues |
| Review Service | Support manual confirmation, correction, and rejection |
| Audit Service | Record review decisions and changes |

## 4. Technology Stack

| Layer | Technology |
|---|---|
| Frontend | React, TypeScript |
| Backend | Python, FastAPI |
| Data Validation | Pydantic |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| Database Migrations | Alembic |
| AI Integration | Provider-independent LLM interface |
| Interoperability | HL7 FHIR |
| Testing | Pytest |
| Deployment | Docker |
| CI/CD | GitHub Actions |

## 5. Document Processing Workflow

1. Import a synthetic clinical document.
2. Store the original document and its metadata.
3. Extract explicitly documented clinical information.
4. Validate extracted entities and their source references.
5. Apply predefined documentation quality rules.
6. Present findings for human review.
7. Record review decisions and corrections.

## 6. Architectural Decisions

### Modular Monolith

A modular monolith reduces deployment complexity while maintaining
clear boundaries between backend components.

### Initial Document Format

The initial implementation supports plain text documents.
PDF processing will be introduced in a later development stage.

### Provider-Independent Extraction

The extraction engine communicates with an abstract interface.
This allows deterministic test implementations and the integration
of different LLM providers.

### Human-in-the-Loop Review

AI-generated results remain unverified until explicitly reviewed.
The original clinical document remains the source of evidence.

## 7. Data Safety and Scope

- Use synthetic patient records exclusively.
- Preserve original source documents.
- Validate source references before presenting extracted information.
- Never infer undocumented diagnoses or treatment recommendations.
- Keep API credentials outside the source code.
- Record review decisions and modifications.

## 8. Future Extensions

- PDF document import
- FHIR resource mapping and export
- Configurable validation rules
- Clinical event timeline
- Extraction quality evaluation
