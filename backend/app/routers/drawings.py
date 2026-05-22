import json
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, status
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from app.database import get_db
from app import models, schemas
from app.auth import get_current_user
from app.services.ai_service import ai_service
from app.services.drawing_review_analyzer import DrawingReviewAnalyzer
from app.services.review_brief_pdf_service import render_review_brief_pdf, safe_pdf_filename

router = APIRouter(prefix="/api/v1/drawings", tags=["drawings"])

# Upload validation limits for drawings
_DRAWING_MAX_BYTES = 50 * 1024 * 1024  # 50 MB
_DRAWING_ALLOWED_MIME = {"application/pdf", "image/png", "image/jpeg"}


@router.post("/sets", response_model=schemas.DrawingSetOut, status_code=status.HTTP_201_CREATED)
async def create_drawing_set(
    drawing_set_in: schemas.DrawingSetCreate,
    db: AsyncSession = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    # Verify project exists
    result = await db.execute(
        select(models.BuildingProject).where(models.BuildingProject.id == drawing_set_in.project_id)
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Project not found")

    drawing_set = models.DrawingSet(**drawing_set_in.model_dump())
    db.add(drawing_set)
    await db.commit()
    await db.refresh(drawing_set)

    # Load with empty drawings
    stmt = (
        select(models.DrawingSet)
        .options(selectinload(models.DrawingSet.drawings))
        .where(models.DrawingSet.id == drawing_set.id)
    )
    result = await db.execute(stmt)
    return result.scalar_one()


@router.post("/upload", response_model=schemas.DrawingOut, status_code=status.HTTP_201_CREATED)
async def upload_drawing(
    set_id: int = Form(...),
    sheet_number: str = Form(...),
    sheet_title: str = Form(...),
    discipline: str = Form(...),
    scale: Optional[str] = Form(None),
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    # Verify drawing set exists
    result = await db.execute(
        select(models.DrawingSet).where(models.DrawingSet.id == set_id)
    )
    drawing_set = result.scalar_one_or_none()
    if not drawing_set:
        raise HTTPException(status_code=404, detail="Drawing set not found")

    # MIME whitelist (drawings: PDF / PNG / JPEG)
    content_type = (file.content_type or "").lower()
    if content_type not in _DRAWING_ALLOWED_MIME:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported file type {content_type!r}. Allowed: {sorted(_DRAWING_ALLOWED_MIME)}",
        )

    # Read once, then enforce size cap
    content = await file.read()
    if len(content) > _DRAWING_MAX_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"File too large: {len(content)} bytes (limit {_DRAWING_MAX_BYTES} bytes / 50 MB)",
        )
    file_size_kb = len(content) // 1024

    drawing = models.Drawing(
        drawing_set_id=set_id,
        sheet_number=sheet_number,
        sheet_title=sheet_title,
        discipline=discipline,
        filename=file.filename or f"{sheet_number}.pdf",
        file_size_kb=file_size_kb,
        scale=scale,
    )
    db.add(drawing)
    await db.commit()
    await db.refresh(drawing)
    return drawing


@router.get("/project/{project_id}", response_model=list[schemas.DrawingOut])
async def list_project_drawings(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    # Get all drawing sets for project, then drawings
    sets_result = await db.execute(
        select(models.DrawingSet)
        .options(selectinload(models.DrawingSet.drawings))
        .where(models.DrawingSet.project_id == project_id)
    )
    drawing_sets = sets_result.scalars().all()
    drawings = []
    for ds in drawing_sets:
        drawings.extend(ds.drawings)
    return drawings


@router.get("/{drawing_set_id}/drawings", response_model=list[schemas.DrawingOut])
async def list_drawings_in_set(
    drawing_set_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    result = await db.execute(
        select(models.Drawing)
        .where(models.Drawing.drawing_set_id == drawing_set_id)
        .order_by(models.Drawing.sheet_number)
    )
    return result.scalars().all()


@router.post("/{drawing_id}/analyze", response_model=schemas.DrawingOut)
async def analyze_drawing(
    drawing_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    result = await db.execute(
        select(models.Drawing)
        .options(selectinload(models.Drawing.drawing_set))
        .where(models.Drawing.id == drawing_id)
    )
    drawing = result.scalar_one_or_none()
    if not drawing:
        raise HTTPException(status_code=404, detail="Drawing not found")

    # Get project context
    project_result = await db.execute(
        select(models.BuildingProject).where(
            models.BuildingProject.id == drawing.drawing_set.project_id
        )
    )
    project = project_result.scalar_one_or_none()
    project_context = {}
    if project:
        project_context = {
            "project_name": project.project_name,
            "building_type": project.building_type,
            "occupancy_class": project.occupancy_class,
            "stories": project.stories,
            "total_area_sqft": project.total_area_sqft,
        }

    analysis = await ai_service.analyze_drawing(
        drawing.sheet_number, drawing.discipline, project_context
    )

    drawing.ai_analyzed = True
    drawing.ai_elements_detected = json.dumps(analysis)
    await db.commit()
    await db.refresh(drawing)
    return drawing


# ===== Phase B + C — voice annotation ↔ compliance findings cross-validation =====

async def _gather_drawing_review(drawing_id: int, db: AsyncSession):
    drawing_q = await db.execute(
        select(models.Drawing).where(models.Drawing.id == drawing_id)
    )
    drawing = drawing_q.scalar_one_or_none()
    if not drawing:
        raise HTTPException(status_code=404, detail="Drawing not found")

    # Latest voice annotation on this drawing
    ann_q = await db.execute(
        select(models.Annotation)
        .where(
            (models.Annotation.drawing_id == drawing_id)
            & (models.Annotation.voice_transcript.isnot(None))
        )
        .order_by(models.Annotation.created_at.desc())
    )
    latest_ann = ann_q.scalars().first()
    transcript = (latest_ann.voice_transcript if latest_ann else "") or ""

    # Compliance items for this drawing's project (cross-reference set)
    set_q = await db.execute(
        select(models.DrawingSet).where(models.DrawingSet.id == drawing.drawing_set_id)
    )
    ds = set_q.scalar_one_or_none()
    items: list = []
    if ds:
        rev_q = await db.execute(
            select(models.ComplianceReview).where(
                models.ComplianceReview.project_id == ds.project_id
            )
        )
        review_ids = [r.id for r in rev_q.scalars().all()]
        if review_ids:
            it_q = await db.execute(
                select(models.ComplianceItem).where(
                    models.ComplianceItem.review_id.in_(review_ids)
                )
            )
            items = list(it_q.scalars().all())

    item_dicts = [
        {
            "id": it.id,
            "code_standard": it.code_standard,
            "code_section": it.code_section,
            "requirement": it.requirement,
            "status": it.status,
            "finding": it.finding,
            "severity": it.severity,
            "sheet_reference": it.sheet_reference,
            "correction_required": it.correction_required,
        }
        for it in items
    ]

    drawing_dict = {
        "id": drawing.id,
        "sheet_number": drawing.sheet_number,
        "sheet_title": drawing.sheet_title,
        "discipline": drawing.discipline,
    }

    analyzer = DrawingReviewAnalyzer()
    result = await analyzer.analyze(transcript, drawing_dict, item_dicts)
    return drawing, drawing_dict, transcript, item_dicts, result


@router.post("/{drawing_id}/voice-cross-validate")
async def voice_cross_validate(
    drawing_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Phase B — cross-check the latest voice annotation against AI compliance findings."""
    drawing, drawing_dict, transcript, items, result = await _gather_drawing_review(drawing_id, db)
    return {
        "status": "completed" if transcript else "no_transcript",
        "mode": result.get("mode"),
        "drawing_id": drawing_id,
        "transcript_excerpt": transcript[:500],
        "compliance_items_checked": len(items),
        "code_domains": result.get("code_domains", {}),
        "voice_severity": result.get("voice_severity"),
        "voice_only_findings": result.get("voice_only_findings", []),
        "ai_only_findings": result.get("ai_only_findings", []),
        "severity_drift": result.get("severity_drift", []),
        "talking_points": result.get("talking_points", []),
        "narrative": result.get("narrative"),
    }


@router.get("/{drawing_id}/review-brief.pdf")
async def review_brief_pdf(
    drawing_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Phase C — render the Construction Review Brief PDF."""
    drawing, drawing_dict, transcript, items, result = await _gather_drawing_review(drawing_id, db)
    pdf_bytes = render_review_brief_pdf(
        drawing=drawing_dict,
        transcript=transcript or None,
        code_domains=result.get("code_domains", {}),
        voice_severity=result.get("voice_severity", "unspecified"),
        voice_only_findings=result.get("voice_only_findings", []),
        ai_only_findings=result.get("ai_only_findings", []),
        severity_drift=result.get("severity_drift", []),
        compliance_items=items,
        talking_points=result.get("talking_points", []),
        narrative=result.get("narrative"),
        generated_by=getattr(current_user, "email", None) or str(current_user.id),
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{safe_pdf_filename(drawing.sheet_number)}"',
            "X-DrawMark-VoiceOnly": str(len(result.get("voice_only_findings", []))),
            "X-DrawMark-AIOnly": str(len(result.get("ai_only_findings", []))),
            "X-DrawMark-Mode": result.get("mode", "unknown"),
        },
    )
