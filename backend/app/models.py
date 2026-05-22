from datetime import datetime, timezone
from typing import Optional, List
from sqlalchemy import Integer, String, Text, Float, Boolean, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255))
    full_name: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(50), default="reviewer")
    organization: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    license_number: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))

    assigned_projects: Mapped[List["BuildingProject"]] = relationship(
        "BuildingProject", foreign_keys="BuildingProject.assigned_reviewer_id", back_populates="assigned_reviewer"
    )
    reviews: Mapped[List["ComplianceReview"]] = relationship("ComplianceReview", back_populates="reviewer")
    annotations: Mapped[List["Annotation"]] = relationship("Annotation", back_populates="author")


class BuildingProject(Base):
    __tablename__ = "building_projects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    permit_number: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    project_name: Mapped[str] = mapped_column(String(255))
    address: Mapped[str] = mapped_column(Text)
    city: Mapped[str] = mapped_column(String(100))
    state: Mapped[str] = mapped_column(String(2))
    zip_code: Mapped[str] = mapped_column(String(10))
    building_type: Mapped[str] = mapped_column(String(100))
    occupancy_class: Mapped[str] = mapped_column(String(50))
    construction_type: Mapped[str] = mapped_column(String(20))
    total_area_sqft: Mapped[float] = mapped_column(Float, default=0.0)
    stories: Mapped[int] = mapped_column(Integer, default=1)
    occupant_load: Mapped[int] = mapped_column(Integer, default=0)
    sprinklered: Mapped[bool] = mapped_column(Boolean, default=False)
    applicant_name: Mapped[str] = mapped_column(String(255))
    architect_of_record: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(50), default="submitted")
    submitted_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
    assigned_reviewer_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    ai_risk_score: Mapped[float] = mapped_column(Float, default=0.0)
    ai_complexity: Mapped[str] = mapped_column(String(20), default="standard")
    # Indicates how ai_risk_score / ai_complexity were generated: "openai" or "mock".
    ai_source: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)

    assigned_reviewer: Mapped[Optional["User"]] = relationship(
        "User", foreign_keys=[assigned_reviewer_id], back_populates="assigned_projects"
    )
    drawing_sets: Mapped[List["DrawingSet"]] = relationship("DrawingSet", back_populates="project")
    reviews: Mapped[List["ComplianceReview"]] = relationship("ComplianceReview", back_populates="project")
    permit_packages: Mapped[List["PermitPackage"]] = relationship("PermitPackage", back_populates="project")


class DrawingSet(Base):
    __tablename__ = "drawing_sets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(Integer, ForeignKey("building_projects.id"))
    set_name: Mapped[str] = mapped_column(String(200))
    version: Mapped[str] = mapped_column(String(20), default="1.0")
    submitted_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
    status: Mapped[str] = mapped_column(String(50), default="pending_review")

    project: Mapped["BuildingProject"] = relationship("BuildingProject", back_populates="drawing_sets")
    drawings: Mapped[List["Drawing"]] = relationship("Drawing", back_populates="drawing_set")


class Drawing(Base):
    __tablename__ = "drawings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    drawing_set_id: Mapped[int] = mapped_column(Integer, ForeignKey("drawing_sets.id"))
    sheet_number: Mapped[str] = mapped_column(String(50))
    sheet_title: Mapped[str] = mapped_column(String(255))
    discipline: Mapped[str] = mapped_column(String(50))
    filename: Mapped[str] = mapped_column(String(255))
    file_size_kb: Mapped[int] = mapped_column(Integer, default=0)
    scale: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    ai_analyzed: Mapped[bool] = mapped_column(Boolean, default=False)
    ai_elements_detected: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))

    drawing_set: Mapped["DrawingSet"] = relationship("DrawingSet", back_populates="drawings")
    annotations: Mapped[List["Annotation"]] = relationship("Annotation", back_populates="drawing")


class ComplianceReview(Base):
    __tablename__ = "compliance_reviews"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(Integer, ForeignKey("building_projects.id"))
    reviewer_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"))
    review_type: Mapped[str] = mapped_column(String(50))
    code_standards: Mapped[str] = mapped_column(String(200), default="IBC2021,ADA2010,NFPA72,ASHRAE90.1")
    status: Mapped[str] = mapped_column(String(50), default="in_progress")
    overall_result: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    ai_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # Indicates how ai_summary was generated: "openai" or "mock".
    ai_source: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    project: Mapped["BuildingProject"] = relationship("BuildingProject", back_populates="reviews")
    reviewer: Mapped["User"] = relationship("User", back_populates="reviews")
    compliance_items: Mapped[List["ComplianceItem"]] = relationship("ComplianceItem", back_populates="review")


class ComplianceItem(Base):
    __tablename__ = "compliance_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    review_id: Mapped[int] = mapped_column(Integer, ForeignKey("compliance_reviews.id"))
    code_standard: Mapped[str] = mapped_column(String(50))
    code_section: Mapped[str] = mapped_column(String(50))
    requirement: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(50))
    finding: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    severity: Mapped[str] = mapped_column(String(20), default="major")
    sheet_reference: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    correction_required: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    resolved: Mapped[bool] = mapped_column(Boolean, default=False)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    review: Mapped["ComplianceReview"] = relationship("ComplianceReview", back_populates="compliance_items")
    annotations: Mapped[List["Annotation"]] = relationship("Annotation", back_populates="compliance_item")


class Annotation(Base):
    __tablename__ = "annotations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    drawing_id: Mapped[int] = mapped_column(Integer, ForeignKey("drawings.id"))
    compliance_item_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("compliance_items.id"), nullable=True)
    author_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"))
    annotation_type: Mapped[str] = mapped_column(String(50))
    x_position: Mapped[float] = mapped_column(Float)
    y_position: Mapped[float] = mapped_column(Float)
    content: Mapped[str] = mapped_column(Text)
    color: Mapped[str] = mapped_column(String(20), default="#FF0000")
    resolved: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))

    # Voice-annotation surface (Phase A from the audit-pipeline recipe).
    # Architects record verbal notes during site walks; Whisper Large v3
    # transcribes them so the comment can be queried + cross-referenced with
    # IBC/ADA codes later. `content` stays the canonical text body — for
    # voice annotations it gets populated from `voice_transcript`.
    voice_file_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    voice_transcript: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    transcript_status: Mapped[str] = mapped_column(String(50), default="not_applicable")

    drawing: Mapped["Drawing"] = relationship("Drawing", back_populates="annotations")
    compliance_item: Mapped[Optional["ComplianceItem"]] = relationship("ComplianceItem", back_populates="annotations")
    author: Mapped["User"] = relationship("User", back_populates="annotations")


class PermitPackage(Base):
    __tablename__ = "permit_packages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(Integer, ForeignKey("building_projects.id"))
    package_type: Mapped[str] = mapped_column(String(50))
    issued_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    expires_at: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    status: Mapped[str] = mapped_column(String(50), default="pending")
    conditions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    ai_generated_conditions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    project: Mapped["BuildingProject"] = relationship("BuildingProject", back_populates="permit_packages")
