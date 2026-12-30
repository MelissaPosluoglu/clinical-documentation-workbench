# Changelog

## [1.0.0] - 2026-12-30

### Added

- Validated synthetic clinical dataset and domain models.
- FastAPI REST API with OpenAPI documentation.
- PostgreSQL persistence and Alembic migrations.
- Rule-based and local Ollama information extraction.
- Source-grounded evidence validation.
- Configurable documentation quality checks.
- Persistent analysis runs and human review events.
- Evidence-linked React and TypeScript review dashboard.
- JSON analysis and FHIR R4 documentation bundle exports.
- Reproducible extraction benchmark and evaluation reports.
- Docker Compose deployment with Nginx reverse proxy.
- Automated backend, frontend, and Docker integration checks.

### Validation

- 78 automated backend tests passed.
- Frontend linting and production build passed.
- Six Docker integration checks passed.
- Local LLM inference verified through the containerized API.

### Limitations

- Synthetic data and educational use only.
- No clinical validation or authenticated reviewer identities.
- Limited FHIR R4 export without external conformance validation.