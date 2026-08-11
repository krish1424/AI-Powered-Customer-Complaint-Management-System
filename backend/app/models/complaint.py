from datetime import date, datetime
from typing import Any
from sqlalchemy import Date, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON
from app.db.database import Base

JsonType = JSON().with_variant(JSONB, "postgresql")


class Complaint(Base):
    __tablename__ = "complaints"
    id: Mapped[int] = mapped_column(primary_key=True)
    complaint_number: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    complaint_source: Mapped[str | None] = mapped_column(String(50))
    customer_name: Mapped[str | None] = mapped_column(String(255))
    product_name: Mapped[str | None] = mapped_column(String(255), index=True)
    product_strength: Mapped[str | None] = mapped_column(String(100))
    batch_number: Mapped[str | None] = mapped_column(String(100), index=True)
    manufacturing_date: Mapped[date | None] = mapped_column(Date)
    expiry_date: Mapped[date | None] = mapped_column(Date)
    quantity_affected: Mapped[str | None] = mapped_column(String(100))
    complaint_date: Mapped[date | None] = mapped_column(Date)
    description: Mapped[str] = mapped_column(Text)
    severity: Mapped[str | None] = mapped_column(String(20))
    priority: Mapped[str | None] = mapped_column(String(20))
    risk_score: Mapped[int | None] = mapped_column(Integer)
    risk_level: Mapped[str | None] = mapped_column(String(20))
    category: Mapped[str | None] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(String(30), default="OPEN")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    analysis: Mapped["ComplaintAnalysis | None"] = relationship(back_populates="complaint", cascade="all, delete-orphan", uselist=False)
    documents: Mapped[list["ComplaintDocument"]] = relationship(back_populates="complaint", cascade="all, delete-orphan")


class ComplaintAnalysis(Base):
    __tablename__ = "complaint_analysis"
    id: Mapped[int] = mapped_column(primary_key=True)
    complaint_id: Mapped[int] = mapped_column(ForeignKey("complaints.id"), unique=True)
    completeness_score: Mapped[int] = mapped_column(Integer)
    missing_fields: Mapped[list[str]] = mapped_column(JsonType, default=list)
    risk_reasons: Mapped[list[str]] = mapped_column(JsonType, default=list)
    duplicate_matches: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict)
    root_causes: Mapped[list[dict[str, Any]]] = mapped_column(JsonType, default=list)
    capa_recommendations: Mapped[dict[str, list[str]]] = mapped_column(JsonType, default=dict)
    summary: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    complaint: Mapped[Complaint] = relationship(back_populates="analysis")


class ComplaintDocument(Base):
    __tablename__ = "complaint_documents"
    id: Mapped[int] = mapped_column(primary_key=True)
    complaint_id: Mapped[int] = mapped_column(ForeignKey("complaints.id"))
    filename: Mapped[str] = mapped_column(String(255))
    file_type: Mapped[str] = mapped_column(String(100))
    extracted_text: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    complaint: Mapped[Complaint] = relationship(back_populates="documents")
