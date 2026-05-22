from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.database import get_db
from app import models, schemas
from app.auth import get_current_user

router = APIRouter(prefix="/api/v1/analytics", tags=["analytics"])


@router.get("/dashboard", response_model=schemas.DashboardAnalytics)
async def get_dashboard(
    db: AsyncSession = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    # Total projects
    total_result = await db.execute(select(func.count(models.BuildingProject.id)))
    total_projects = total_result.scalar() or 0

    # Projects by status
    status_result = await db.execute(
        select(models.BuildingProject.status, func.count(models.BuildingProject.id))
        .group_by(models.BuildingProject.status)
    )
    by_status = {row[0]: row[1] for row in status_result.all()}

    # Approved rate
    approved_count = by_status.get("approved", 0)
    approved_rate = round((approved_count / total_projects * 100), 1) if total_projects > 0 else 0.0

    # Projects by building type
    type_result = await db.execute(
        select(models.BuildingProject.building_type, func.count(models.BuildingProject.id))
        .group_by(models.BuildingProject.building_type)
    )
    by_building_type = {row[0]: row[1] for row in type_result.all()}

    # Projects by occupancy class
    occupancy_result = await db.execute(
        select(models.BuildingProject.occupancy_class, func.count(models.BuildingProject.id))
        .group_by(models.BuildingProject.occupancy_class)
    )
    by_occupancy = {row[0]: row[1] for row in occupancy_result.all()}

    # Average review days (from submitted_at to completed_at)
    reviews_result = await db.execute(
        select(models.ComplianceReview.created_at, models.ComplianceReview.completed_at)
        .where(models.ComplianceReview.completed_at.isnot(None))
    )
    completed_reviews = reviews_result.all()
    if completed_reviews:
        total_days = sum(
            (r.completed_at - r.created_at).total_seconds() / 86400
            for r in completed_reviews
        )
        avg_review_days = round(total_days / len(completed_reviews), 1)
    else:
        avg_review_days = 0.0

    # Open deficiencies (compliance items that are fail or needs_info and not resolved)
    deficiency_result = await db.execute(
        select(func.count(models.ComplianceItem.id)).where(
            models.ComplianceItem.resolved == False,
            models.ComplianceItem.status.in_(["fail", "needs_info"]),
        )
    )
    open_deficiencies = deficiency_result.scalar() or 0

    # Compliance pass rates by code standard.
    # Aggregate on the normalized `compliance_items.code_standard` column so
    # buckets stay stable as the four canonical standards (IBC/ADA/NFPA/ASHRAE)
    # — the older `compliance_reviews.code_standards` CSV string would have
    # double-counted variants like "IBC2021" vs "IBC".
    pass_rate_result = await db.execute(
        select(
            models.ComplianceItem.code_standard,
            func.count(models.ComplianceItem.id),
            func.sum(
                func.cast(models.ComplianceItem.status == "pass", type_=models.ComplianceItem.id.type)
            ),
        ).group_by(models.ComplianceItem.code_standard)
    )
    raw_pass_rates: dict = {}
    for row in pass_rate_result.all():
        standard, total, passed = row
        if not standard:
            continue
        # Normalize legacy variants like "IBC2021" → "IBC"
        for canonical in ("IBC", "ADA", "NFPA", "ASHRAE"):
            if standard.upper().startswith(canonical):
                key = canonical
                break
        else:
            key = standard
        bucket = raw_pass_rates.setdefault(key, {"total": 0, "passed": 0})
        bucket["total"] += int(total or 0)
        bucket["passed"] += int(passed or 0)

    # Always emit the four canonical standards so the dashboard x-axis is stable
    compliance_pass_rates_by_code: dict = {}
    for canonical in ("IBC", "ADA", "NFPA", "ASHRAE"):
        bucket = raw_pass_rates.get(canonical)
        if bucket and bucket["total"] > 0:
            compliance_pass_rates_by_code[canonical] = round(
                bucket["passed"] / bucket["total"] * 100, 1
            )
        else:
            compliance_pass_rates_by_code[canonical] = 0.0

    return schemas.DashboardAnalytics(
        total_projects=total_projects,
        approved_rate=approved_rate,
        avg_review_days=avg_review_days,
        open_deficiencies=open_deficiencies,
        by_status=by_status,
        by_building_type=by_building_type,
        by_occupancy=by_occupancy,
        compliance_pass_rates_by_code=compliance_pass_rates_by_code,
    )
