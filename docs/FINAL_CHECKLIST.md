# Final checklist

- [x] React, Redux Toolkit, Router, responsive QMS interface
- [x] FastAPI, Pydantic, SQLAlchemy, PostgreSQL/SQLite local fallback, Alembic
- [x] Typed multi-node LangGraph and Groq configurable model
- [x] Text/PDF/DOCX analysis with explicit scanned-PDF limitation
- [x] Persistence, duplicate baseline, dashboard, chat endpoint
- [x] Docker Compose, Render config, GitHub Actions, env example
- [x] API contract tests, mocked-Groq graph execution, duplicate detection, and five synthetic sample paths (7 tests passing)
- [x] Frontend dependency install and production build
- [x] Complaint Details route with risk, completeness, duplicates, root causes, CAPA, summary, and re-analysis
- [x] Complaint-specific AI Copilot chat UI wired to the existing backend chat endpoint
- [x] Alembic migration verified against SQLite fallback; required tables created
- [x] Ruff lint and pip check
- [ ] Live Groq verification (requires `GROQ_API_KEY`)
- [ ] Docker PostgreSQL verification (Docker daemon unavailable in current environment)
- [ ] Browser-level E2E (browser runtime could not start due local filesystem permission error)
- [ ] Production auth/OCR/retention controls

## Current verification

Backend, LangGraph, structured schemas, persistence APIs, duplicate baseline, risk, completeness, root causes, CAPA, summary, frontend build, and CI lint commands pass locally. Deployment is not yet declared ready until a Groq key and PostgreSQL service are supplied and the Docker/hosted smoke test is run.
