import sys
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[1] / "backend"))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.db.database import Base
from app.ai.graph import workflow
from app.schemas.complaint import ExtractedFields


def test_langgraph_executes_all_nodes_without_groq(monkeypatch):
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()

    def fake_extract(_: str):
        return ExtractedFields(customer_name="Synthetic Customer", product_name="Paracetamol API", batch_number="API-24-017", complaint_date=date(2026, 7, 18), description="Several tablets were received broken inside the blister.")

    monkeypatch.setattr(workflow, "_llm_extract", fake_extract)
    result = workflow.analyze_complaint(db, "Several tablets were received broken inside the blister.", "txt")
    assert result.completeness_score == 100
    assert result.risk_level == "LOW"
    assert result.root_causes
    assert result.capa_recommendations["corrective_actions"]
    assert "Complaint Overview" in result.summary
