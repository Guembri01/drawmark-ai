from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from app.database import get_db
from app import models, schemas
from app.auth import get_current_user
from app.services.compliance_engine import run_all_checks
from app.services.ai_service import ai_service

router = APIRouter(prefix="/api/v1/reviews", tags=["reviews"])


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _project_dict(project: models.BuildingProject) -> dict:
    return {
        "project_name": project.project_name,
        "permit_number": project.permit_number,
        "building_type": project.building_type,
        "occupancy_class": project.occupancy_class,
        "construction_type": project.construction_type,
        "stories": project.stories,
        "total_area_sqft": project.total_area_sqft,
        "sprinklered": project.sprinklered,
        "occupant_load": project.occupant_load,
    }


async def _generate_and_save_summary(review_id: int, project: models.BuildingProject, db: AsyncSession) -> None:
    """Generate AI summary for a review and persist it."""
    stmt = (
        select(models.ComplianceReview)
        .options(selectinload(models.ComplianceReview.compliance_items))
        .where(models.ComplianceReview.id == review_id)
    )
    result = await db.execute(stmt)
    review = result.scalar_one_or_none()
    if not review:
        return
    items_data = [
        {
            "code_standard": i.code_standard,
            "code_section": i.code_section,
            "requirement": i.requirement,
            "status": i.status,
            "finding": i.finding,
            "severity": i.severity,
            "correction_required": i.correction_required,
        }
        for i in review.compliance_items
    ]
    summary_result = await ai_service.generate_compliance_summary(_project_dict(project), items_data)
    review.ai_summary = summary_result.get("summary")
    review.ai_source = summary_result.get("ai_source")
    await db.commit()


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@router.get("/", response_model=list[schemas.ReviewOut])
async def list_reviews(
    project_id: Optional[int] = Query(None),
    status: Optional[str] = Query(None),
    reviewer_id: Optional[int] = Query(None),
    skip: int = 0,
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    stmt = select(models.ComplianceReview)
    if project_id:
        stmt = stmt.where(models.ComplianceReview.project_id == project_id)
    if status:
        stmt = stmt.where(models.ComplianceReview.status == status)
    if reviewer_id:
        stmt = stmt.where(models.ComplianceReview.reviewer_id == reviewer_id)
    stmt = stmt.order_by(models.ComplianceReview.created_at.desc()).offset(skip).limit(limit)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.get("/{review_id}", response_model=schemas.ReviewDetailOut)
async def get_review(
    review_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    stmt = (
        select(models.ComplianceReview)
        .options(selectinload(models.ComplianceReview.compliance_items))
        .where(models.ComplianceReview.id == review_id)
    )
    result = await db.execute(stmt)
    review = result.scalar_one_or_none()
    if not review:
        raise HTTPException(status_code=404, detail="Review not found")
    return review


@router.post("/", response_model=schemas.ReviewDetailOut, status_code=status.HTTP_201_CREATED)
async def create_review(
    review_in: schemas.ReviewCreate,
    background_tasks: BackgroundTasks,
    project_id: int = Query(...),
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

    # Generate AI summary in background so the response is instant
    background_tasks.add_task(_generate_and_save_summary, review.id, project, db)

    stmt = (
        select(models.ComplianceReview)
        .options(selectinload(models.ComplianceReview.compliance_items))
        .where(models.ComplianceReview.id == review.id)
    )
    result = await db.execute(stmt)
    return result.scalar_one()


@router.post("/{review_id}/generate-summary", response_model=schemas.ReviewDetailOut)
async def generate_review_summary(
    review_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """(Re)generate the AI compliance summary for a review synchronously."""
    stmt = (
        select(models.ComplianceReview)
        .options(selectinload(models.ComplianceReview.compliance_items))
        .where(models.ComplianceReview.id == review_id)
    )
    result = await db.execute(stmt)
    review = result.scalar_one_or_none()
    if not review:
        raise HTTPException(status_code=404, detail="Review not found")

    project_result = await db.execute(
        select(models.BuildingProject).where(models.BuildingProject.id == review.project_id)
    )
    project = project_result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    items_data = [
        {
            "code_standard": i.code_standard,
            "code_section": i.code_section,
            "requirement": i.requirement,
            "status": i.status,
            "finding": i.finding,
            "severity": i.severity,
            "correction_required": i.correction_required,
        }
        for i in review.compliance_items
    ]
    summary_result = await ai_service.generate_compliance_summary(
        _project_dict(project), items_data
    )
    review.ai_summary = summary_result.get("summary")
    review.ai_source = summary_result.get("ai_source")
    await db.commit()
    await db.refresh(review)

    stmt = (
        select(models.ComplianceReview)
        .options(selectinload(models.ComplianceReview.compliance_items))
        .where(models.ComplianceReview.id == review_id)
    )
    result = await db.execute(stmt)
    return result.scalar_one()


@router.patch("/{review_id}/items/{item_id}", response_model=schemas.ComplianceItemOut)
async def update_compliance_item(
    review_id: int,
    item_id: int,
    update: schemas.ComplianceItemUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    result = await db.execute(
        select(models.ComplianceItem).where(
            models.ComplianceItem.id == item_id,
            models.ComplianceItem.review_id == review_id,
        )
    )
    item = result.scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=404, detail="Compliance item not found")

    if update.status is not None:
        item.status = update.status
    if update.finding is not None:
        item.finding = update.finding
    if update.correction_required is not None:
        item.correction_required = update.correction_required
    if update.sheet_reference is not None:
        item.sheet_reference = update.sheet_reference
    if update.resolved is not None:
        item.resolved = update.resolved
        if update.resolved:
            item.resolved_at = datetime.now(timezone.utc)

    await db.commit()
    await db.refresh(item)
    return item


@router.patch("/{review_id}/complete", response_model=schemas.ReviewDetailOut)
async def complete_review(
    review_id: int,
    complete: schemas.ReviewComplete,
    db: AsyncSession = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    valid_results = ["approved", "approved_with_conditions", "denied"]
    if complete.overall_result not in valid_results:
        raise HTTPException(
            status_code=400,
            detail=f"overall_result must be one of: {valid_results}",
        )

    result = await db.execute(
        select(models.ComplianceReview).where(models.ComplianceReview.id == review_id)
    )
    review = result.scalar_one_or_none()
    if not review:
        raise HTTPException(status_code=404, detail="Review not found")

    review.status = "completed"
    review.overall_result = complete.overall_result
    review.completed_at = datetime.now(timezone.utc)
    if complete.ai_summary:
        review.ai_summary = complete.ai_summary

    project_result = await db.execute(
        select(models.BuildingProject).where(models.BuildingProject.id == review.project_id)
    )
    project = project_result.scalar_one_or_none()
    if project:
        if complete.overall_result in ("approved", "approved_with_conditions"):
            project.status = "approved"
        elif complete.overall_result == "denied":
            project.status = "corrections_required"

    await db.commit()

    stmt = (
        select(models.ComplianceReview)
        .options(selectinload(models.ComplianceReview.compliance_items))
        .where(models.ComplianceReview.id == review_id)
    )
    result = await db.execute(stmt)
    return result.scalar_one()
