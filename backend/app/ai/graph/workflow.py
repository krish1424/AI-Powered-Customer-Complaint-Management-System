import logging
from difflib import SequenceMatcher
from datetime import datetime
from typing import Any, TypedDict
from langgraph.graph import END, START, StateGraph
from sqlalchemy.orm import Session
from app.core.config import get_settings
from app.models.complaint import Complaint
from app.schemas.complaint import AnalysisResult, DuplicateResult, ExtractedFields, RootCause

logger = logging.getLogger(__name__)
REQUIRED_FIELDS = ["customer_name", "product_name", "batch_number", "complaint_date", "description"]
VALID_SEVERITIES = {"LOW", "MEDIUM", "HIGH", "CRITICAL"}
VALID_PRIORITIES = {"LOW", "MEDIUM", "HIGH", "URGENT"}


def _normalize_choice(value: str | None, valid: set[str]) -> str | None:
    if not value:
        return None
    normalized = value.strip().upper()
    return normalized if normalized in valid else None


def _normalize_date_string(value: str | None) -> str | None:
    if not value:
        return None
    text = value.strip()
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y"):
        try:
            return datetime.strptime(text, fmt).date().isoformat()
        except ValueError:
            continue
    return text


class ComplaintState(TypedDict, total=False):
    raw_text: str
    source_type: str
    extracted_fields: dict[str, Any]
    missing_fields: list[str]
    completeness_score: int
    missing_information_severity: str
    complaint_category: str | None
    severity: str | None
    priority: str | None
    risk_score: int
    risk_level: str
    risk_reasons: list[str]
    duplicate_matches: dict[str, Any]
    root_causes: list[dict[str, Any]]
    capa_recommendations: dict[str, list[str]]
    summary: str


def _llm_extract(text: str) -> ExtractedFields:
    settings = get_settings()
    if not settings.groq_api_key:
        raise RuntimeError("AI analysis is unavailable: GROQ_API_KEY is not configured.")
    from langchain_groq import ChatGroq
    prompt = """Extract only facts explicitly present in this pharmaceutical quality complaint. Return null for absent fields. Never infer dates, batch numbers, names, or severity. Description must be a concise factual restatement. Category may be a conservative issue type if explicit.\n\nComplaint:\n""" + text
    llm = ChatGroq(model=settings.groq_model, temperature=0).with_structured_output(ExtractedFields)
    result = llm.invoke(prompt)
    return ExtractedFields.model_validate(result)


def parse_input(state: ComplaintState) -> ComplaintState:
    if not state["raw_text"].strip():
        raise ValueError("Complaint text is empty.")
    return {"raw_text": state["raw_text"].strip()}


def extract_complaint(state: ComplaintState) -> ComplaintState:
    logger.info("workflow_stage=extract_complaint")
    fields = _llm_extract(state["raw_text"])
    values = fields.model_dump(mode="json")
    values["complaint_source"] = values.get("complaint_source") or state.get("source_type")
    values["severity"] = _normalize_choice(values.get("severity"), VALID_SEVERITIES)
    values["priority"] = _normalize_choice(values.get("priority"), VALID_PRIORITIES)
    values["manufacturing_date"] = _normalize_date_string(values.get("manufacturing_date"))
    values["expiry_date"] = _normalize_date_string(values.get("expiry_date"))
    values["complaint_date"] = _normalize_date_string(values.get("complaint_date"))
    return {"extracted_fields": values, "complaint_category": values.get("category"), "severity": values.get("severity"), "priority": values.get("priority")}


def validate_extraction(state: ComplaintState) -> ComplaintState:
    # A second schema boundary ensures provider output cannot enter the graph unchecked.
    validated = ExtractedFields.model_validate(state["extracted_fields"])
    values = validated.model_dump(mode="json")
    values["severity"] = _normalize_choice(values.get("severity"), VALID_SEVERITIES)
    values["priority"] = _normalize_choice(values.get("priority"), VALID_PRIORITIES)
    values["manufacturing_date"] = _normalize_date_string(values.get("manufacturing_date"))
    values["expiry_date"] = _normalize_date_string(values.get("expiry_date"))
    values["complaint_date"] = _normalize_date_string(values.get("complaint_date"))
    return {"extracted_fields": values, "severity": values.get("severity"), "priority": values.get("priority")}


def completeness_checker(state: ComplaintState) -> ComplaintState:
    fields = state["extracted_fields"]
    missing = [name for name in REQUIRED_FIELDS if not fields.get(name)]
    score = round((len(REQUIRED_FIELDS) - len(missing)) / len(REQUIRED_FIELDS) * 100)
    severity = "high" if len(missing) >= 3 else "medium" if missing else "low"
    return {"missing_fields": missing, "completeness_score": score, "missing_information_severity": severity}


def classify_risk(state: ComplaintState) -> ComplaintState:
    text = state["raw_text"].lower()
    signals = {"contamination": 40, "foreign particle": 35, "adverse": 35, "hospital": 25, "recall": 35, "wrong strength": 35, "incorrect strength": 35, "mislabel": 30, "incorrect label": 30, "leak": 20, "broken": 15, "damage": 15}
    matched = [label for label in signals if label in text]
    score = min(100, sum(signals[label] for label in matched))
    if not matched: score = 15
    level = "CRITICAL" if score >= 80 else "HIGH" if score >= 55 else "MEDIUM" if score >= 30 else "LOW"
    reasons = [f"Detected complaint signal: {label}." for label in matched] or ["No high-severity safety or quality signal was detected in the submitted text."]
    return {"risk_score": score, "risk_level": level, "risk_reasons": reasons}


def duplicate_detector(db: Session):
    def node(state: ComplaintState) -> ComplaintState:
        fields = state["extracted_fields"]
        candidates = db.query(Complaint).order_by(Complaint.created_at.desc()).limit(250).all()
        scores: list[tuple[int, int]] = []
        for item in candidates:
            description_score = SequenceMatcher(None, (fields.get("description") or "").lower(), item.description.lower()).ratio()
            product_match = bool(fields.get("product_name") and item.product_name and fields["product_name"].lower() == item.product_name.lower())
            batch_match = bool(fields.get("batch_number") and item.batch_number and fields["batch_number"].lower() == item.batch_number.lower())
            score = round(description_score * 55 + product_match * 25 + batch_match * 20)
            if score >= 55: scores.append((item.id, score))
        scores.sort(key=lambda x: x[1], reverse=True)
        ids = [item[0] for item in scores[:5]]
        best = scores[0][1] if scores else 0
        result = DuplicateResult(duplicate_found=bool(ids), similarity_score=best, matching_complaint_ids=ids, explanation=("Likely duplicate based on matching product, batch, and complaint description." if ids else "No likely duplicate found among stored complaints.")).model_dump()
        return {"duplicate_matches": result}
    return node


def root_cause_recommender(state: ComplaintState) -> ComplaintState:
    category = (state.get("complaint_category") or "quality issue").lower()
    mapping = [("Packaging process issue", "medium", "Review packaging-line setup and inspection records."), ("Manufacturing process deviation", "medium", "Review batch manufacturing records and in-process controls."), ("Storage or transportation damage", "low", "Verify distribution conditions and handling records.")]
    if "label" in category: mapping.insert(0, ("Labeling control error", "high", "Review approved artwork, reconciliation, and line-clearance records."))
    causes = [RootCause(cause=a, confidence=b, reasoning=c).model_dump() for a, b, c in mapping]
    return {"root_causes": causes}


def capa_recommender(state: ComplaintState) -> ComplaintState:
    return {"capa_recommendations": {"corrective_actions": ["Quarantine and inspect affected retained samples where applicable.", "Review the relevant batch manufacturing and packaging records.", "Document the investigation in the quality management system."], "preventive_actions": ["Trend similar complaints by product and batch.", "Review SOP adherence and retrain personnel where investigation indicates.", "Assess whether additional in-process controls are warranted."]}}


def complaint_summarizer(state: ComplaintState) -> ComplaintState:
    f = state["extracted_fields"]
    summary = f"Complaint Overview\nCustomer: {f.get('customer_name') or 'Not provided'}\n\nProduct Information\nProduct: {f.get('product_name') or 'Not provided'}; Batch: {f.get('batch_number') or 'Not provided'}\n\nIssue Reported\n{f.get('description') or 'Not provided'}\n\nPotential Impact\nRequires quality investigation; this tool does not provide medical advice.\n\nRisk Assessment\n{state['risk_level']} ({state['risk_score']}/100): {' '.join(state['risk_reasons'])}\n\nMissing Information\n{', '.join(state['missing_fields']) or 'None'}\n\nRecommended Next Steps\nReview AI recommendations and initiate the appropriate quality investigation."
    return {"summary": summary}


def final_validator(state: ComplaintState) -> ComplaintState:
    result = AnalysisResult(extracted_fields=state["extracted_fields"], missing_fields=state["missing_fields"], missing_information_severity=state["missing_information_severity"], completeness_score=state["completeness_score"], complaint_category=state.get("complaint_category"), severity=state.get("severity"), priority=state.get("priority"), risk_score=state["risk_score"], risk_level=state["risk_level"], risk_reasons=state["risk_reasons"], duplicate_matches=state["duplicate_matches"], root_causes=state["root_causes"], capa_recommendations=state["capa_recommendations"], summary=state["summary"])
    return result.model_dump(mode="json")


def build_workflow(db: Session):
    graph = StateGraph(ComplaintState)
    graph.add_node("parse_input", parse_input)
    graph.add_node("extract_complaint", extract_complaint)
    graph.add_node("validate_extraction", validate_extraction)
    graph.add_node("completeness_checker", completeness_checker)
    graph.add_node("classify_risk", classify_risk)
    graph.add_node("duplicate_detector", duplicate_detector(db))
    graph.add_node("root_cause_recommender", root_cause_recommender)
    graph.add_node("capa_recommender", capa_recommender)
    graph.add_node("complaint_summarizer", complaint_summarizer)
    graph.add_node("final_validator", final_validator)
    names = ["parse_input", "extract_complaint", "validate_extraction", "completeness_checker", "classify_risk", "duplicate_detector", "root_cause_recommender", "capa_recommender", "complaint_summarizer", "final_validator"]
    graph.add_edge(START, names[0])
    for left, right in zip(names, names[1:]): graph.add_edge(left, right)
    graph.add_edge(names[-1], END)
    return graph.compile()


def analyze_complaint(db: Session, text: str, source_type: str) -> AnalysisResult:
    output = build_workflow(db).invoke({"raw_text": text, "source_type": source_type})
    return AnalysisResult.model_validate(output)
