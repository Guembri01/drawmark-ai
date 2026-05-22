from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from app.database import get_db
from app import models, schemas
from app.auth import get_current_user

router = APIRouter(prefix="/api/v1/annotations", tags=["annotations"])


@router.get("/drawing/{drawing_id}", response_model=list[schemas.AnnotationOut])
async def list_annotations(
    drawing_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    # Verify drawing exists
    result = await db.execute(
        select(models.Drawing).where(models.Drawing.id == drawing_id)
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Drawing not found")

    stmt = (
        select(models.Annotation)
        .options(selectinload(models.Annotation.author))
        .where(models.Annotation.drawing_id == drawing_id)
        .order_by(models.Annotation.created_at.desc())
    )
    result = await db.execute(stmt)
    return result.scalars().all()


@router.post("/", response_model=schemas.AnnotationOut, status_code=status.HTTP_201_CREATED)
async def create_annotation(
    annotation_in: schemas.AnnotationCreate,
    db: AsyncSession = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    # Verify drawing exists
    result = await db.execute(
        select(models.Drawing).where(models.Drawing.id == annotation_in.drawing_id)
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Drawing not found")

    annotation = models.Annotation(
        **annotation_in.model_dump(),
        author_id=current_user.id,
    )
    db.add(annotation)
    await db.commit()
    await db.refresh(annotation)

    # Return with author
    stmt = (
        select(models.Annotation)
        .options(selectinload(models.Annotation.author))
        .where(models.Annotation.id == annotation.id)
    )
    result = await db.execute(stmt)
    return result.scalar_one()


@router.patch("/{annotation_id}", response_model=schemas.AnnotationOut)
async def update_annotation(
    annotation_id: int,
    update: schemas.AnnotationUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    result = await db.execute(
        select(models.Annotation)
        .options(selectinload(models.Annotation.author))
        .where(models.Annotation.id == annotation_id)
    )
    annotation = result.scalar_one_or_none()
    if not annotation:
        raise HTTPException(status_code=404, detail="Annotation not found")

    if annotation.author_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to update this annotation")

    if update.content is not None:
        annotation.content = update.content
    if update.resolved is not None:
        annotation.resolved = update.resolved
    if update.color is not None:
        annotation.color = update.color

    await db.commit()
    await db.refresh(annotation)

    stmt = (
        select(models.Annotation)
        .options(selectinload(models.Annotation.author))
        .where(models.Annotation.id == annotation_id)
    )
    result = await db.execute(stmt)
    return result.scalar_one()


@router.delete("/{annotation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_annotation(
    annotation_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    result = await db.execute(
        select(models.Annotation).where(models.Annotation.id == annotation_id)
    )
    annotation = result.scalar_one_or_none()
    if not annotation:
        raise HTTPException(status_code=404, detail="Annotation not found")

    if annotation.author_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to delete this annotation")

    await db.delete(annotation)
    await db.commit()
