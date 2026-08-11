# PharmaQMS — AI-Powered Customer Complaint Management

An end-to-end pharmaceutical complaint intake and triage application. React and Redux provide the QMS workspace; FastAPI validates and persists records; a typed LangGraph workflow calls Groq for structured extraction and then performs deterministic completeness, explainable risk scoring, similarity duplicate detection, and recommendation nodes.

## Quick start

1. Copy `.env.example` to `.env` and add `GROQ_API_KEY` (create a free key at [console.groq.com](https://console.groq.com)). The default model is `llama-3.1-8b-instant`; the assignment's `gemma2-9b-it` is not hardcoded because Groq model availability changes.
2. Start PostgreSQL with `docker compose up db -d`, or use the full stack with `docker compose up`.
3. Native backend: `cd backend; python -m venv .venv; .venv\Scripts\activate; pip install -r requirements.txt; alembic upgrade head; uvicorn app.main:app --reload`.
4. Frontend: `cd frontend; npm install; npm run dev`.

API docs are at `http://localhost:8000/docs`. Set `DATABASE_URL` to a free hosted PostgreSQL connection string (Neon, Supabase, or Render Postgres) for deployment. Never put Groq or database credentials in frontend code or Git. Saved complaints can be opened from the Complaint Register to view the full analysis and ask the complaint-specific AI Copilot questions.

## Architecture

```mermaid
flowchart LR
 UI[React + Redux] --> API[FastAPI]
 API --> G[LangGraph typed state]
 G --> L[Groq structured output]
 G --> D[Completeness, risk, duplicates, CAPA]
 API --> PG[(PostgreSQL)]
```

The graph nodes are `parse_input`, `extract_complaint`, `validate_extraction`, `completeness_checker`, `classify_risk`, `duplicate_detector`, `root_cause_recommender`, `capa_recommender`, `complaint_summarizer`, and `final_validator`. Missing information stays null; scanned PDFs return a clear extraction error because OCR is intentionally not claimed.

## Tests and deployment

Run backend checks with `cd backend; pytest ../tests; ruff check app`. Run the frontend production check with `cd frontend; npm run build`. GitHub Actions runs both on push and pull request. Render can deploy `render.yaml` as a free web service; deploy `frontend` as a Vercel/Render static site with `VITE_API_BASE_URL` and configure backend `FRONTEND_ORIGINS`.

## Limitations

Groq requires a user-provided free API key and is subject to rate limits. Recommendations are not confirmed root causes or completed CAPA. Similarity is a transparent in-database baseline, not a vector search system. Authentication, OCR, and role-based QMS controls are future production work.
