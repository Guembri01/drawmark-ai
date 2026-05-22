from pydantic import BaseModel, EmailStr, field_validator
from typing import Optional, List
from datetime import datetime


# ─── Auth ───────────────────────────────────────────────────────────────────

class UserCreate(BaseModel):
    email: str
    password: str
    full_name: str
    role: str = "reviewer"
    organization: Optional[str] = None
    license_number: Optional[str] = None


class UserLogin(BaseModel):
    email: str
    password: str


class UserOut(BaseModel):
    id: int
    email: str
    full_name: str
    role: str
    organization: Optional[str] = None
    license_number: Optional[str] = None
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class Token(BaseModel):
    access_token: str
    token_type: str
    user: UserOut


# ─── Building Projects ───────────────────────────────────────────────────────

class ProjectCreate(BaseModel):
    project_name: str
    address: str
    city: str
    state: str
    zip_code: str
    building_type: str
    occupancy_class: str
    construction_type: str
    total_area_sqft: float = 0.0
    stories: int = 1
    occupant_load: int = 0
    sprinklered: bool = False
    applicant_name: str
    architect_of_record: Optional[str] = None


class ProjectStatusUpdate(BaseModel):
    status: str


class ProjectAssign(BaseModel):
    reviewer_id: int


class ProjectOut(BaseModel):
    id: int
    permit_number: str
    project_name: str
    address: str
    city: str
    state: str
    zip_code: str
    building_type: str
    occupancy_class: str
    construction_type: str
    total_area_sqft: float
    stories: int
    occupant_load: int
    sprinklered: bool
    applicant_name: str
    architect_of_record: Optional[str] = None
    status: str
    submitted_at: datetime
    assigned_reviewer_id: Optional[int] = None
    ai_risk_score: float
    ai_complexity: str
    ai_source: Optional[str] = None
    assigned_reviewer: Optional[UserOut] = None

    model_config = {"from_attributes": True}


class ProjectDetailOut(ProjectOut):
    drawing_sets: List["DrawingSetOut"] = []
    reviews: List["ReviewDetailOut"] = []
    permit_packages: List["PermitPackageOut"] = []


# ─── Drawing Sets & Drawings ─────────────────────────────────────────────────

class DrawingSetCreate(BaseModel):
    project_id: int
    set_name: str
    version: str = "1.0"


class DrawingSetOut(BaseModel):
    id: int
    project_id: int
    set_name: str
    version: str
    submitted_at: datetime
    status: str
    drawings: List["DrawingOut"] = []

    model_config = {"from_attributes": True}


class DrawingOut(BaseModel):
    id: int
    drawing_set_id: int
    sheet_number: str
    sheet_title: str
    discipline: str
    filename: str
    file_size_kb: int
    scale: Optional[str] = None
    ai_analyzed: bool
    ai_elements_detected: Optional[str] = None
    uploaded_at: datetime

    model_config = {"from_attributes": True}


# ─── Compliance Reviews ───────────────────────────────────────────────────────

class ReviewCreate(BaseModel):
    review_type: str = "initial"
    code_standards: str = "IBC2021,ADA2010,NFPA72,ASHRAE90.1"


class ReviewComplete(BaseModel):
    overall_result: str
    ai_summary: Optional[str] = None


class ComplianceItemUpdate(BaseModel):
    status: Optional[str] = None
    finding: Optional[str] = None
    correction_required: Optional[str] = None
    sheet_reference: Optional[str] = None
    resolved: Optional[bool] = None


class ComplianceItemOut(BaseModel):
    id: int
    review_id: int
    code_standard: str
    code_section: str
    requirement: str
    status: str
    finding: Optional[str] = None
    severity: str
    sheet_reference: Optional[str] = None
    correction_required: Optional[str] = None
    resolved: bool
    resolved_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class ReviewOut(BaseModel):
    id: int
    project_id: int
    reviewer_id: int
    review_type: str
    code_standards: str
    status: str
    overall_result: Optional[str] = None
    ai_summary: Optional[str] = None
    ai_source: Optional[str] = None
    created_at: datetime
    completed_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class ReviewDetailOut(ReviewOut):
    compliance_items: List[ComplianceItemOut] = []


# ─── Annotations ─────────────────────────────────────────────────────────────

class AnnotationCreate(BaseModel):
    drawing_id: int
    compliance_item_id: Optional[int] = None
    annotation_type: str
    x_position: float
    y_position: float
    content: str
    color: str = "#FF0000"


class AnnotationUpdate(BaseModel):
    content: Optional[str] = None
    resolved: Optional[bool] = None
    color: Optional[str] = None


class AnnotationOut(BaseModel):
    id: int
    drawing_id: int
    compliance_item_id: Optional[int] = None
    author_id: int
    annotation_type: str
    x_position: float
    y_position: float
    content: str
    color: str
    resolved: bool
    created_at: datetime
    author: Optional[UserOut] = None

    model_config = {"from_attributes": True}


# ─── Permit Packages ─────────────────────────────────────────────────────────

class PermitPackageOut(BaseModel):
    id: int
    project_id: int
    package_type: str
    issued_at: Optional[datetime] = None
    expires_at: Optional[str] = None
    status: str
    conditions: Optional[str] = None
    ai_generated_conditions: Optional[str] = None

    model_config = {"from_attributes": True}


# ─── Analytics ───────────────────────────────────────────────────────────────

class DashboardAnalytics(BaseModel):
    total_projects: int
    approved_rate: float
    avg_review_days: float
    open_deficiencies: int
    by_status: dict
    by_building_type: dict
    by_occupancy: dict
    compliance_pass_rates_by_code: dict


# Update forward refs
ProjectDetailOut.model_rebuild()
DrawingSetOut.model_rebuild()
ReviewDetailOut.model_rebuild()
