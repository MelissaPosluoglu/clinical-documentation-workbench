# Clinical Documentation Workbench - Frontend

React and TypeScript interface for reviewing synthetic clinical documentation.

## Features

- Patient records and encounter timeline
- Evidence-linked clinical information extraction
- Configurable documentation validation
- Human-in-the-loop review workflow
- Review history and audit trail
- Analysis report export

## Development

npm ci
npm run dev

The development server proxies API requests to the FastAPI backend
running at http://127.0.0.1:8001.

## Quality checks

npm run lint
npm run build

## Scope

Research and educational demonstrator using synthetic data only.
Not intended for clinical decision-making or real patient records.
