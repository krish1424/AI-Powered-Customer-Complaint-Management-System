from datetime import date, datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

RiskLevel = Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]


class ExtractedFields(BaseModel):
    complaint_source: str | None = None
    customer_name: str | None = None
    product_name: str | None = None
    product_strength: str | None = None
    batch_number: str | None = None
    manufacturing_date: date | str | None = None
    expiry_date: date | str | None = None
    quantity_affected: str | None = None
    complaint_date: date | str | None = None
    description: str | None = None
    severity: str | None = None
    priority: str | None = None
    category: str | None = None


class RootCause(BaseModel):
    cause: str
    confidence: Literal["low", "medium", "high"]
    reasoning: str


class DuplicateResult(BaseModel):
    duplicate_found: bool = False
    similarity_score: int = Field(default=0, ge=0, le=100)
    matching_complaint_ids: list[int] = Field(default_factory=list)
    explanation: str = "No likely duplicates found."


class AnalysisResult(BaseModel):
    extracted_fields: ExtractedFields
    missing_fields: list[str]
    missing_information_severity: Literal["low", "medium", "high"]
    completeness_score: int = Field(ge=0, le=100)
    complaint_category: str | None = None
    severity: str | None = None
    priority: str | None = None
    risk_score: int = Field(ge=0, le=100)
    risk_level: RiskLevel
    risk_reasons: list[str]
    duplicate_matches: DuplicateResult
    root_causes: list[RootCause]
    capa_recommendations: dict[str, list[str]]
    summary: str


class AnalyzeTextRequest(BaseModel):
    text: str = Field(min_length=10, max_length=50000)
    source_type: str = "pasted_text"


class ComplaintPayload(ExtractedFields):
    description: str = Field(min_length=10)
    status: str = "OPEN"


class ComplaintCreate(ComplaintPayload):
    analysis: AnalysisResult | None = None
    document: dict[str, str] | None = None


class ComplaintUpdate(ComplaintPayload):
    pass


class ComplaintRead(ComplaintPayload):
    model_config = ConfigDict(from_attributes=True)
    id: int
    complaint_number: str
    risk_score: int | None = None
    risk_level: str | None = None
    created_at: datetime
    updated_at: datetime


class ComplaintDetail(ComplaintRead):
    analysis: AnalysisResult | None = None


class DashboardStats(BaseModel):
    total_complaints: int
    open_complaints: int
    high_risk_complaints: int
    resolved_complaints: int
    risk_distribution: dict[str, int]
    recent_complaints: list[ComplaintRead]


class ChatRequest(BaseModel):
    question: str = Field(min_length=3, max_length=2000)


class ChatResponse(BaseModel):
    answer: str
