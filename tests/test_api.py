import os
import sys
from pathlib import Path
os.environ["DATABASE_URL"] = f"sqlite:///{(Path(__file__).parent / 'test.db').as_posix()}"
sys.path.insert(0, str(Path(__file__).parents[1] / "backend"))
from fastapi.testclient import TestClient
from app.main import app
from app.ai.graph import workflow
from app.schemas.complaint import ExtractedFields
from datetime import date
from app.db.database import Base, engine

Base.metadata.create_all(engine)

client = TestClient(app)

def test_health():
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/openapi.json").status_code == 200

def test_empty_text_rejected():
    assert client.post("/api/complaints/analyze-text", json={"text": ""}).status_code == 422

def test_invalid_file_type():
    assert client.post("/api/complaints/analyze-file", files={"file": ("bad.exe", b"x", "application/octet-stream")}).status_code == 415

def test_missing_ai_service_is_explicit(monkeypatch):
    def unavailable(_: str):
        raise RuntimeError("AI analysis is unavailable: GROQ_API_KEY is not configured.")
    monkeypatch.setattr(workflow, "_llm_extract", unavailable)
    response = client.post("/api/complaints/analyze-text", json={"text": "A valid complaint with enough text."})
    assert response.status_code == 503
    assert "GROQ_API_KEY" in response.json()["detail"]

def test_analysis_crud_duplicates_and_dashboard(monkeypatch):
    monkeypatch.setattr(workflow, "_llm_extract", lambda _: ExtractedFields(customer_name="Synthetic Customer", product_name="Paracetamol API", batch_number="API-24-017", complaint_date=date(2026, 7, 18), description="Several tablets were received broken inside the blister."))
    analysis = client.post("/api/complaints/analyze-text", json={"text": "Several tablets were received broken inside the blister."})
    assert analysis.status_code == 200
    result = analysis.json()
    assert result["completeness_score"] == 100
    payload = {**result["extracted_fields"], "analysis": result}
    created = client.post("/api/complaints", json=payload)
    assert created.status_code == 201
    complaint_id = created.json()["id"]
    second_analysis = client.post("/api/complaints/analyze-text", json={"text": "Several tablets were received broken inside the blister."})
    assert second_analysis.status_code == 200
    assert second_analysis.json()["duplicate_matches"]["duplicate_found"] is True
    assert complaint_id in second_analysis.json()["duplicate_matches"]["matching_complaint_ids"]
    assert client.get(f"/api/complaints/{complaint_id}").status_code == 200
    assert client.get(f"/api/complaints/{complaint_id}/duplicates").status_code == 200
    assert client.get("/api/complaints").status_code == 200
    assert client.get("/api/dashboard/stats").json()["total_complaints"] >= 1
    updated = {**payload, "status": "RESOLVED"}
    assert client.put(f"/api/complaints/{complaint_id}", json=updated).status_code == 200
