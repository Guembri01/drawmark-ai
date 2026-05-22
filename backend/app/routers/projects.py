import random
import string
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload
from app.database import get_db
from app import models, schemas
from app.auth import get_current_user
from app.services.compliance_engine import run_all_checks
from app.services.ai_service import ai_service

router = APIRouter(prefix="/api/v1/projects", tags=["projects"])

# Roles that get full org-wide visibility on projects. Anything else (e.g.
# "reviewer") is restricted to assigned projects only. `plan_examiner` is
# included so the seed demo users keep full visibility.
_ADMIN_ROLES = {"admin", "plan_examiner"}


def _can_see_all_projects(user: models.User) -> bool:
    return getattr(user, "role", None) in _ADMIN_ROLES


def _apply_project_visibility(stmt, user: models.User):
    """Restrict a SELECT BuildingProject statement to the projects the
    current user is allowed to see, based on their role."""
    if _can_see_all_projects(user):
        return stmt
    # Reviewers only see projects they are assigned to.
    return stmt.where(models.BuildingProject.assigned_reviewer_id == user.id)


def _user_can_see_project(user: models.User, project: models.BuildingProject) -> bool:
    if _can_see_all_projects(user):
        return True
    return project.assigned_reviewer_id == user.id


def _generate_permit_number() -> str:
    year = datetime.now(timezone.utc).year
    suffix = "".join(random.choices(string.digits, k=5))
    return f"BP-{year}-{suffix}"


@router.get("/", response_model=list[schemas.ProjectOut])
async def list_projects(
    status: Optional[str] = Query(None),
    building_type: Optional[str] = Query(None),
    reviewer_id: Optional[int] = Query(None),
    search: Optional[str] = Query(None),
    skip: int = 0,
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    stmt = select(models.BuildingProject).options(selectinload(models.BuildingProject.assigned_reviewer))
    stmt = _apply_project_visibility(stmt, current_user)
    if status:
        stmt = stmt.where(models.BuildingProject.status == status)
    if building_type:
        stmt = stmt.where(models.BuildingProject.building_type == building_type)
    if reviewer_id:
        stmt = stmt.where(models.BuildingProject.assigned_reviewer_id == reviewer_id)
    if search:
        stmt = stmt.where(
            models.BuildingProject.project_name.ilike(f"%{search}%")
            | models.BuildingProject.permit_number.ilike(f"%{search}%")
            | models.BuildingProject.applicant_name.ilike(f"%{search}%")
        )
    stmt = stmt.order_by(models.BuildingProject.submitted_at.desc()).offset(skip).limit(limit)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.post("/", response_model=schemas.ProjectOut, status_code=status.HTTP_201_CREATED)
async def create_project(
    project_in: schemas.ProjectCreate,
    db: AsyncSession = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    # Generate unique permit number
    for _ in range(10):
        permit_number = _generate_permit_number()
        existing = await db.execute(
            select(models.BuildingProject).where(models.BuildingProject.permit_number == permit_number)
        )
        if not existing.scalar_one_or_none():
            break

    # Classify complexity with AI
    project_data = project_in.model_dump()
    complexity_result = await ai_service.classify_project_complexity(project_data)

    project = models.BuildingProject(
        permit_number=permit_number,
        **project_in.model_dump(),
        ai_risk_score=float(complexity_result.get("risk_score", 0)),
        ai_complexity=complexity_result.get("complexity", "standard"),
        ai_source=complexity_result.get("ai_source"),
    )
    db.add(project)
    await db.commit()
    await db.refresh(project)
    # Load relationship
    stmt = select(models.BuildingProject).options(
        selectinload(models.BuildingProject.assigned_reviewer)
    ).where(models.BuildingProject.id == project.id)
    result = await db.execute(stmt)
    return result.scalar_one()


@router.get("/{project_id}", response_model=schemas.ProjectDetailOut)
async def get_project(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    stmt = (
        select(models.BuildingProject)
        .options(
            selectinload(models.BuildingProject.assigned_reviewer),
            selectinload(models.BuildingProject.drawing_sets).selectinload(models.DrawingSet.drawings),
            selectinload(models.BuildingProject.reviews).selectinload(models.ComplianceReview.compliance_items),
            selectinload(models.BuildingProject.permit_packages),
        )
        .where(models.BuildingProject.id == project_id)
    )
    result = await db.execute(stmt)
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if not _user_can_see_project(current_user, project):
        # Don't leak existence to non-owners
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@router.patch("/{project_id}/status", response_model=schemas.ProjectOut)
async def update_project_status(
    project_id: int,
    status_update: schemas.ProjectStatusUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    valid_statuses = ["submitted", "under_review", "corrections_required", "approved", "approved_with_conditions", "denied", "expired"]
    if status_update.status not in valid_statuses:
        raise HTTPException(status_code=400, detail=f"Invalid status. Must be one of: {valid_statuses}")

    result = await db.execute(
        select(models.BuildingProject)
        .options(selectinload(models.BuildingProject.assigned_reviewer))
        .where(models.BuildingProject.id == project_id)
    )
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if not _user_can_see_project(current_user, project):
        raise HTTPException(status_code=404, detail="Project not found")

    project.status = status_update.status
    await db.commit()
    await db.refresh(project)
    return project


@router.post("/{project_id}/assign", response_model=schemas.ProjectOut)
async def assign_reviewer(
    project_id: int,
    assign: schemas.ProjectAssign,
    db: AsyncSession = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    # Verify reviewer exists
    reviewer_result = await db.execute(select(models.User).where(models.User.id == assign.reviewer_id))
    reviewer = reviewer_result.scalar_one_or_none()
    if not reviewer:
        raise HTTPException(status_code=404, detail="Reviewer not found")

    result = await db.execute(
        select(models.BuildingProject)
        .options(selectinload(models.BuildingProject.assigned_reviewer))
        .where(models.BuildingProject.id == project_id)
    )
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    project.assigned_reviewer_id = assign.reviewer_id
    if project.status == "submitted":
        project.status = "under_review"
    await db.commit()
    await db.refresh(project)

    # Reload with reviewer
    result = await db.execute(
        select(models.BuildingProject)
        .options(selectinload(models.BuildingProject.assigned_reviewer))
        .where(models.BuildingProject.id == project_id)
    )
    return result.scalar_one()


@router.post("/{project_id}/review", response_model=schemas.ReviewDetailOut, status_code=status.HTTP_201_CREATED)
async def start_compliance_review(
    project_id: int,
    review_in: schemas.ReviewCreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    result = await db.execute(
        select(models.BuildingProject).where(models.BuildingProject.id == project_id)
    )
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    review = models.ComplianceReview(
        project_id=project_id,
        reviewer_id=current_user.id,
        review_type=review_in.review_type,
        code_standards=review_in.code_standards,
        status="in_progress",
    )
    db.add(review)
    await db.flush()

    check_results = run_all_checks(project)
    for item_data in check_results:
        db.add(models.ComplianceItem(
            review_id=review.id,
            code_standard=item_data.get("code_standard", "IBC"),
            code_section=item_data.get("code_section", ""),
            requirement=item_data.get("requirement", ""),
            status=item_data.get("status", "needs_info"),
            finding=item_data.get("finding"),
            severity=item_data.get("severity", "major"),
            correction_required=item_data.get("correction_required"),
        ))

    if project.status == "submitted":
        project.status = "under_review"

    await db.commit()

    # Generate AI summary in background
    from app.routers.reviews import _generate_and_save_summary
    background_tasks.add_task(_generate_and_save_summary, review.id, project, db)

    stmt = (
        select(models.ComplianceReview)
        .options(selectinload(models.ComplianceReview.compliance_items))
        .where(models.ComplianceReview.id == review.id)
    )
    result = await db.execute(stmt)
    return result.scalar_one()


@router.get("/{project_id}/permit-conditions")
async def get_permit_conditions(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    result = await db.execute(
        select(models.BuildingProject).where(models.BuildingProject.id == project_id)
    )
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    # Get latest review if exists
    review_result = await db.execute(
        select(models.ComplianceReview)
        .where(models.ComplianceReview.project_id == project_id)
        .order_by(models.ComplianceReview.created_at.desc())
    )
    review = review_result.scalar_one_or_none()

    project_data = {
        "project_name": project.project_name,
        "permit_number": project.permit_number,
        "building_type": project.building_type,
        "occupancy_class": project.occupancy_class,
        "construction_type": project.construction_type,
        "stories": project.stories,
        "total_area_sqft": project.total_area_sqft,
        "sprinklered": project.sprinklered,
    }
    review_data = {
        "overall_result": review.overall_result if review else "approved_with_conditions",
    } if review else {}

    conditions_result = await ai_service.generate_permit_conditions(project_data, review_data)
    conditions_text = conditions_result.get("conditions", "")

    # Save to permit package
    pkg_result = await db.execute(
        select(models.PermitPackage).where(
            models.PermitPackage.project_id == project_id,
            models.PermitPackage.package_type == "building",
        )
    )
    pkg = pkg_result.scalar_one_or_none()
    if not pkg:
        pkg = models.PermitPackage(
            project_id=project_id,
            package_type="building",
            status="pending",
        )
        db.add(pkg)
    pkg.ai_generated_conditions = conditions_text
    await db.commit()

    return {
        "permit_number": project.permit_number,
        "conditions": conditions_text,
        "ai_source": conditions_result.get("ai_source"),
        "ai_model": conditions_result.get("ai_model"),
    }
