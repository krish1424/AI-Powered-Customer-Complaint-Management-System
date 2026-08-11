import sys
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[1] / "backend"))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.db.database import Base
from app.ai.graph import workflow
from app.schemas.complaint import ExtractedFields


def test_all_synthetic_samples_change_deterministic_risk(monkeypatch):
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()

    def extract(text: str):
        return ExtractedFields(customer_name="Synthetic Customer", product_name="Synthetic Product", batch_number="SYN-001", complaint_date=date(2026, 8, 1), description=text[:300])

    monkeypatch.setattr(workflow, "_llm_extract", extract)
    scores = []
    for path in sorted((Path(__file__).parents[1] / "sample_data").glob("*.txt")):
        result = workflow.analyze_complaint(db, path.read_text(), "txt")
        scores.append(result.risk_score)
        assert result.summary and result.root_causes and result.capa_recommendations
    assert len(set(scores)) >= 4
