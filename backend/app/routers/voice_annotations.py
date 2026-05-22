"""Voice-annotation router — Whisper Large v3 transcription per drawing.

Phase A from the audit-pipeline recipe, adapted to DrawMark's schema:
- entity = `Drawing` (not Claim)
- persists into the existing `Annotation` table with annotation_type="voice"
  and the new voice_* columns
- spatial coordinates are optional (default to 0,0 — architects can move the
  pin later in the drawing viewer); the PDF spec calls for OCR-driven spatial
  linking which is a future enhancement
"""
from __future__ import annotations

import os
import tempfile
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app import models
from app.auth import get_current_user
from app.database import get_db
from app.services.whisper_service import WhisperService

router = APIRouter(prefix="/api/v1/voice-annotations", tags=["voice-annotations"])

_ALLOWED_AUDIO_EXT = {".wav", ".mp3", ".m4a", ".mp4", ".webm", ".ogg", ".flac"}

# Upload validation limits for voice annotations
_VOICE_MAX_BYTES = 25 * 1024 * 1024  # 25 MB
_VOICE_ALLOWED_MIME = {
    "audio/wav",
    "audio/mp3",
    "audio/mpeg",
    "audio/x-wav",
    "audio/webm",
    "audio/ogg",
}


def _validate_audio_filename(filename: str) -> str:
    if not filename:
        raise HTTPException(status_code=400, detail="Missing filename")
    ext = os.path.splitext(filename)[1].lower()
    if ext not in _ALLOWED_AUDIO_EXT:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported audio type {ext!r}. Allowed: {sorted(_ALLOWED_AUDIO_EXT)}",
        )
    return ext


def _serialize(a: models.Annotation) -> Dict[str, Any]:
    return {
        "annotation_id": a.id,
        "drawing_id": a.drawing_id,
        "annotation_type": a.annotation_type,
        "content": a.content,
        "voice_file_url": a.voice_file_url,
        "voice_transcript": a.voice_transcript,
        "transcript_status": a.transcript_status,
        "x_position": a.x_position,
        "y_position": a.y_position,
        "color": a.color,
        "resolved": a.resolved,
        "created_at": a.created_at.isoformat() if a.created_at else None,
    }


@router.post("/drawing/{drawing_id}/upload", status_code=status.HTTP_201_CREATED)
async def upload_voice_annotation(
    drawing_id: int,
    file: UploadFile = File(...),
    x_position: float = Form(0.0),
    y_position: float = Form(0.0),
    color: str = Form("#FF5722"),
    db: AsyncSession = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Upload a voice annotation: audio → Whisper transcription → persisted as
    an Annotation row with annotation_type=`voice`."""
    drawing_q = await db.execute(
        select(models.Drawing).where(models.Drawing.id == drawing_id)
    )
    if not drawing_q.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Drawing not found")

    ext = _validate_audio_filename(file.filename or "")

    # MIME whitelist for voice uploads
    content_type = (file.content_type or "").lower()
    if content_type and content_type not in _VOICE_ALLOWED_MIME:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported audio MIME {content_type!r}. Allowed: {sorted(_VOICE_ALLOWED_MIME)}",
        )

    content_bytes = await file.read()
    if not content_bytes:
        raise HTTPException(status_code=400, detail="Empty audio file")
    if len(content_bytes) > _VOICE_MAX_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"Audio file too large: {len(content_bytes)} bytes (limit {_VOICE_MAX_BYTES} bytes / 25 MB)",
        )

    with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
        tmp.write(content_bytes)
        tmp_path = tmp.name

    try:
        whisper = WhisperService()
        result = await whisper.transcribe_audio(tmp_path)
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass

    if "error" in result:
        raise HTTPException(status_code=502, detail=result["error"])

    transcript = result.get("transcript", "") or ""

    ann = models.Annotation(
        drawing_id=drawing_id,
        author_id=current_user.id,
        annotation_type="voice",
        x_position=x_position,
        y_position=y_position,
        content=transcript or "(voice annotation — transcription pending)",
        color=color,
        resolved=False,
        voice_file_url=f"blob://voice-annotations/{file.filename}",
        voice_transcript=transcript,
        transcript_status="completed" if transcript else "failed",
    )
    db.add(ann)
    await db.commit()
    await db.refresh(ann)
    return _serialize(ann)


@router.get("/drawing/{drawing_id}")
async def list_voice_annotations(
    drawing_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
) -> List[Dict[str, Any]]:
    """List voice annotations for a drawing (most recent first)."""
    drawing_q = await db.execute(
        select(models.Drawing).where(models.Drawing.id == drawing_id)
    )
    if not drawing_q.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Drawing not found")

    q = await db.execute(
        select(models.Annotation)
        .options(selectinload(models.Annotation.author))
        .where(
            (models.Annotation.drawing_id == drawing_id)
            & (models.Annotation.annotation_type == "voice")
        )
        .order_by(models.Annotation.created_at.desc())
    )
    return [_serialize(a) for a in q.scalars().all()]
