import io
import logging
from datetime import date, datetime
from pathlib import Path
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session
from app.ai.graph.workflow import analyze_complaint
from app.core.config import get_settings
from app.db.database import get_db
from app.models.complaint import Complaint, ComplaintAnalysis, ComplaintDocument
from app.schemas.complaint import AnalyzeTextRequest, AnalysisResult, ChatRequest, ChatResponse, ComplaintCreate, ComplaintDetail, ComplaintRead, ComplaintUpdate, DashboardStats

router = APIRouter()
logger = logging.getLogger(__name__)
MAX_ANALYZE_TEXT_LENGTH = 50000


def complaint_read(item: Complaint) -> ComplaintRead:
    return ComplaintRead.model_validate(item)


def detail_read(item: Complaint) -> ComplaintDetail:
    data = complaint_read(item).model_dump()
    if item.analysis:
        data["analysis"] = AnalysisResult(extracted_fields={key: getattr(item, key) for key in ["complaint_source", "customer_name", "product_name", "product_strength", "batch_number", "manufacturing_date", "expiry_date", "quantity_affected", "complaint_date", "description", "severity", "priority", "category"]}, missing_fields=item.analysis.missing_fields, missing_information_severity=("high" if len(item.analysis.missing_fields) >= 3 else "medium" if item.analysis.missing_fields else "low"), completeness_score=item.analysis.completeness_score, complaint_category=item.category, severity=item.severity, priority=item.priority, risk_score=item.risk_score or 0, risk_level=item.risk_level or "LOW", risk_reasons=item.analysis.risk_reasons, duplicate_matches=item.analysis.duplicate_matches, root_causes=item.analysis.root_causes, capa_recommendations=item.analysis.capa_recommendations, summary=item.analysis.summary)
    return ComplaintDetail.model_validate(data)


def parse_date_value(value):
    if value in {None, ""}:
        return None
    if isinstance(value, date):
        return value
    text = str(value).strip()
    for parser in (date.fromisoformat,):
        try:
            return parser(text)
        except ValueError:
            continue
    for fmt in ("%m/%d/%Y", "%m/%d/%y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise HTTPException(422, f"Invalid date value: {text}")


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.post("/api/complaints/analyze-text", response_model=AnalysisResult)
def analyze_text(payload: AnalyzeTextRequest, db: Session = Depends(get_db)):
    try:
        return analyze_complaint(db, payload.text, payload.source_type)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("analysis_failed")
        raise HTTPException(status_code=422, detail="Complaint analysis failed. Verify the input and AI service configuration.") from exc


@router.post("/api/complaints/analyze-file", response_model=AnalysisResult)
async def analyze_file(file: UploadFile = File(...), db: Session = Depends(get_db)):
    allowed = {".txt", ".pdf", ".docx"}
    extension = Path(file.filename or "").suffix.lower()
    if extension not in allowed:
        raise HTTPException(415, "Supported files are PDF, TXT, and DOCX.")
    content = await file.read()
    if len(content) > get_settings().max_upload_size_mb * 1024 * 1024:
        raise HTTPException(413, "File exceeds the configured size limit.")
    try:
        if extension == ".txt": text = content.decode("utf-8")
        elif extension == ".pdf":
            from pypdf import PdfReader
            text = "\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(content)).pages)
        else:
            from docx import Document
            text = "\n".join(p.text for p in Document(io.BytesIO(content)).paragraphs)
    except Exception as exc:
        raise HTTPException(422, "Unable to extract text from this document.") from exc
    if len(text.strip()) < 10:
        raise HTTPException(422, "No extractable text found. Scanned PDFs require OCR, which is not enabled.")
    if len(text) > MAX_ANALYZE_TEXT_LENGTH:
        raise HTTPException(413, "Extracted text exceeds the configured analysis limit.")
    return analyze_text(AnalyzeTextRequest(text=text, source_type=extension[1:]), db)


def apply_payload(item: Complaint, payload: ComplaintCreate | ComplaintUpdate):
    for key, value in payload.model_dump(exclude={"analysis", "document"}, exclude_unset=True).items():
        if key in {"manufacturing_date", "expiry_date", "complaint_date"}:
            value = parse_date_value(value)
        setattr(item, key, value)
    analysis = getattr(payload, "analysis", None)
    if analysis:
        result = analysis
        item.risk_score, item.risk_level, item.category = result.risk_score, result.risk_level, result.complaint_category
        item.severity, item.priority = result.severity or item.severity, result.priority or item.priority
        item.analysis = ComplaintAnalysis(completeness_score=result.completeness_score, missing_fields=result.missing_fields, risk_reasons=result.risk_reasons, duplicate_matches=result.duplicate_matches.model_dump(), root_causes=[cause.model_dump() for cause in result.root_causes], capa_recommendations=result.capa_recommendations, summary=result.summary)
    document = getattr(payload, "document", None)
    if document:
        item.documents.append(ComplaintDocument(filename=document.get("filename", "complaint.txt"), file_type=document.get("file_type", "text/plain"), extracted_text=document.get("extracted_text", "")))


@router.post("/api/complaints", response_model=ComplaintDetail, status_code=status.HTTP_201_CREATED)
def create_complaint(payload: ComplaintCreate, db: Session = Depends(get_db)):
    item = Complaint(complaint_number=f"CMP-{datetime.now():%Y%m%d}-{datetime.now().microsecond:06d}")
    apply_payload(item, payload)
    db.add(item)
    db.commit()
    db.refresh(item)
    return detail_read(item)


@router.get("/api/complaints", response_model=list[ComplaintRead])
def list_complaints(risk_level: str | None = None, severity: str | None = None, status_value: str | None = Query(None, alias="status"), product: str | None = None, db: Session = Depends(get_db)):
    query = db.query(Complaint)
    if risk_level: query = query.filter(Complaint.risk_level == risk_level)
    if severity: query = query.filter(Complaint.severity == severity)
    if status_value: query = query.filter(Complaint.status == status_value)
    if product: query = query.filter(Complaint.product_name.ilike(f"%{product}%"))
    return [complaint_read(item) for item in query.order_by(Complaint.created_at.desc()).all()]


@router.get("/api/complaints/{complaint_id}", response_model=ComplaintDetail)
def get_complaint(complaint_id: int, db: Session = Depends(get_db)):
    item = db.get(Complaint, complaint_id)
    if not item: raise HTTPException(404, "Complaint not found.")
    return detail_read(item)


@router.put("/api/complaints/{complaint_id}", response_model=ComplaintDetail)
def update_complaint(complaint_id: int, payload: ComplaintUpdate, db: Session = Depends(get_db)):
    item = db.get(Complaint, complaint_id)
    if not item: raise HTTPException(404, "Complaint not found.")
    apply_payload(item, payload)
    db.commit()
    db.refresh(item)
    return detail_read(item)


@router.delete("/api/complaints/{complaint_id}", status_code=204)
def delete_complaint(complaint_id: int, db: Session = Depends(get_db)):
    item = db.get(Complaint, complaint_id)
    if not item: raise HTTPException(404, "Complaint not found.")
    db.delete(item)
    db.commit()


@router.post("/api/complaints/{complaint_id}/reanalyze", response_model=AnalysisResult)
def reanalyze(complaint_id: int, db: Session = Depends(get_db)):
    item = db.get(Complaint, complaint_id)
    if not item: raise HTTPException(404, "Complaint not found.")
    result = analyze_text(AnalyzeTextRequest(text=item.description, source_type=item.complaint_source or "saved_complaint"), db)
    item.risk_score = result.risk_score
    item.risk_level = result.risk_level
    item.category = result.complaint_category
    item.severity = result.severity or item.severity
    item.priority = result.priority or item.priority
    analysis = item.analysis
    if analysis is None:
        analysis = ComplaintAnalysis(complaint=item)
        item.analysis = analysis
    analysis.completeness_score = result.completeness_score
    analysis.missing_fields = result.missing_fields
    analysis.risk_reasons = result.risk_reasons
    analysis.duplicate_matches = result.duplicate_matches.model_dump()
    analysis.root_causes = [cause.model_dump() for cause in result.root_causes]
    analysis.capa_recommendations = result.capa_recommendations
    analysis.summary = result.summary
    db.add(item)
    db.commit()
    db.refresh(item)
    return result


@router.get("/api/complaints/{complaint_id}/duplicates")
def duplicates(complaint_id: int, db: Session = Depends(get_db)):
    item = db.get(Complaint, complaint_id)
    if not item: raise HTTPException(404, "Complaint not found.")
    return item.analysis.duplicate_matches if item.analysis else {"duplicate_found": False, "matching_complaint_ids": []}


@router.post("/api/complaints/{complaint_id}/chat", response_model=ChatResponse)
def chat(complaint_id: int, payload: ChatRequest, db: Session = Depends(get_db)):
    item = db.get(Complaint, complaint_id)
    if not item: raise HTTPException(404, "Complaint not found.")
    settings = get_settings()
    if not settings.groq_api_key: raise HTTPException(503, "AI chat is unavailable: GROQ_API_KEY is not configured.")
    from langchain_groq import ChatGroq
    context = f"Complaint: {item.description}\nRisk: {item.risk_level} {item.risk_score}\nSummary: {item.analysis.summary if item.analysis else 'Not analyzed'}"
    answer = ChatGroq(model=settings.groq_model, temperature=0).invoke(f"You are a pharmaceutical QMS assistant. Use only this complaint context. Do not give medical advice.\n{context}\n\nQuestion: {payload.question}").content
    return ChatResponse(answer=str(answer))


@router.get("/api/dashboard/stats", response_model=DashboardStats)
def dashboard_stats(db: Session = Depends(get_db)):
    items = db.query(Complaint).order_by(Complaint.created_at.desc()).all()
    distribution = {level: sum(1 for item in items if item.risk_level == level) for level in ["LOW", "MEDIUM", "HIGH", "CRITICAL"]}
    return DashboardStats(total_complaints=len(items), open_complaints=sum(1 for item in items if item.status == "OPEN"), high_risk_complaints=sum(1 for item in items if item.risk_level in {"HIGH", "CRITICAL"}), resolved_complaints=sum(1 for item in items if item.status == "RESOLVED"), risk_distribution=distribution, recent_complaints=[complaint_read(item) for item in items[:5]])
