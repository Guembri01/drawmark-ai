"""Phase B + C tests for DrawMark — voice annotation ↔ AI compliance cross-validation."""
from __future__ import annotations

import os
import uuid

import pytest


@pytest.fixture(autouse=True)
def _mock_fraud_gpt():
    os.environ["MOCK_FRAUD_GPT"] = "true"
    yield
    os.environ.pop("MOCK_FRAUD_GPT", None)


@pytest.mark.asyncio
async def test_detect_voice_only_and_ai_only_findings():
    from app.services.drawing_review_analyzer import (
        detect_code_domains, detect_voice_severity,
        detect_voice_only_findings, detect_ai_only_findings,
        detect_severity_drift, DrawingReviewAnalyzer,
    )
    transcript = (
        "The accessibility ramp on the east side has a turning radius that "
        "doesn't meet ADA. This is a critical, life-safety issue."
    )
    assert "ADA" in detect_code_domains(transcript)
    assert detect_voice_severity(transcript) == "critical"

    # AI flagged an egress violation but the reviewer did NOT mention egress.
    items = [
        {
            "id": 11, "code_standard": "IBC2021", "code_section": "1004",
            "requirement": "Occupant load egress width", "status": "failed",
            "severity": "major", "finding": "Door swing into egress path obstructs exit.",
        },
    ]
    voice_only = detect_voice_only_findings(transcript, items)
    assert any(v["topic"] == "accessibility" for v in voice_only)

    ai_only = detect_ai_only_findings(transcript, items)
    assert any(a["topic"] == "egress" for a in ai_only)

    drift = detect_severity_drift("critical", items)
    assert drift, drift  # major vs critical

    analyzer = DrawingReviewAnalyzer()
    result = await analyzer.analyze(
        transcript,
        drawing={"id": 1, "sheet_number": "A-101", "discipline": "architectural"},
        compliance_items=items,
    )
    assert result["mode"] == "deterministic"
    assert any(tp["severity"] == "critical" for tp in result["talking_points"])


@pytest.mark.asyncio
async def test_no_drift_when_voice_matches_record():
    from app.services.drawing_review_analyzer import DrawingReviewAnalyzer
    transcript = "Reviewed the egress widths. Door swing okay. Minor nit on the legend font."
    items = [{
        "id": 1, "code_standard": "IBC2021", "code_section": "1004",
        "requirement": "Egress door swing", "status": "passed",
        "severity": "minor", "finding": "OK",
    }]
    analyzer = DrawingReviewAnalyzer()
    result = await analyzer.analyze(transcript, {}, items)
    assert result["ai_only_findings"] == []
    assert result["severity_drift"] == []
    topics = {tp["topic"] for tp in result["talking_points"]}
    assert "summary" in topics


@pytest.mark.asyncio
async def test_empty_transcript_no_transcript_mode():
    from app.services.drawing_review_analyzer import DrawingReviewAnalyzer
    analyzer = DrawingReviewAnalyzer()
    result = await analyzer.analyze("", {}, [])
    assert result["mode"] == "no_transcript"


async def _register_and_seed(client, transcript: str | None) -> tuple[dict, int]:
    """Register user, create project + drawing + (optional) voice annotation +
    compliance review with one failed item. Return (headers, drawing_id)."""
    unique = uuid.uuid4().hex[:6]
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": f"phaseb_{unique}@drawmark.test",
            "password": "SecurePass123!",
            "full_name": "Phase B Reviewer",
            "role": "reviewer",
            "organization": "Phase B LLP",
            "license_number": f"PB-{unique}",
        },
    )
    assert reg.status_code == 201, reg.text
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    proj = await client.post(
        "/api/v1/projects/",
        headers=headers,
        json={
            "project_name": f"Phase B Project {unique}",
            "address": "1 Test Way",
            "city": "Springfield",
            "state": "IL",
            "zip_code": "62701",
            "building_type": "commercial",
            "occupancy_class": "B",
            "construction_type": "II-B",
            "total_area_sqft": 5000,
            "stories": 1,
            "occupant_load": 50,
            "sprinklered": True,
            "applicant_name": "Phase B Applicant",
            "architect_of_record": "Phase B Architect",
        },
    )
    assert proj.status_code == 201, proj.text
    project_id = proj.json()["id"]

    ds = await client.post(
        "/api/v1/drawings/sets",
        headers=headers,
        json={
            "project_id": project_id,
            "set_name": "Architectural Set",
            "version": "Rev A",
            "submitted_by": "Phase B Architect",
        },
    )
    assert ds.status_code == 201, ds.text
    set_id = ds.json()["id"]

    drw = await client.post(
        "/api/v1/drawings/upload",
        headers=headers,
        files={"file": ("A-201.pdf", b"%PDF-1.4 fake", "application/pdf")},
        data={
            "set_id": str(set_id),
            "sheet_number": f"A-{unique}",
            "sheet_title": "Floor Plan",
            "discipline": "architectural",
            "scale": "1/8\"",
        },
    )
    assert drw.status_code == 201, drw.text
    drawing_id = drw.json()["id"]

    # Inject a voice annotation + a failed compliance review/item directly via the DB session.
    from app import models
    from app.database import AsyncSessionLocal
    async with AsyncSessionLocal() as session:
        # Need the user id
        from sqlalchemy import select
        user_q = await session.execute(
            select(models.User).where(models.User.email == f"phaseb_{unique}@drawmark.test")
        )
        user = user_q.scalar_one()

        if transcript is not None:
            ann = models.Annotation(
                drawing_id=drawing_id,
                author_id=user.id,
                annotation_type="voice",
                x_position=10.0,
                y_position=10.0,
                content=transcript,
                voice_file_url="blob://test/audio.wav",
                voice_transcript=transcript,
                transcript_status="completed",
            )
            session.add(ann)

        review = models.ComplianceReview(
            project_id=project_id,
            reviewer_id=user.id,
            review_type="permit",
            code_standards="IBC2021,ADA2010",
            status="in_progress",
        )
        session.add(review)
        await session.flush()
        item = models.ComplianceItem(
            review_id=review.id,
            code_standard="IBC2021",
            code_section="1004",
            requirement="Egress door swing must not obstruct exit",
            status="failed",
            severity="major",
            finding="Door D-12 swings into the egress path.",
        )
        session.add(item)
        await session.commit()

    return headers, drawing_id


@pytest.mark.asyncio
async def test_voice_cross_validate_endpoint(client):
    transcript = (
        "I'm worried about the accessibility ramp turning radius — doesn't "
        "look ADA compliant. Life-safety, critical."
    )
    headers, drawing_id = await _register_and_seed(client, transcript)
    res = await client.post(
        f"/api/v1/drawings/{drawing_id}/voice-cross-validate", headers=headers,
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["status"] == "completed"
    assert body["mode"] == "deterministic"
    assert "ADA" in body["code_domains"]
    # AI flagged egress; voice didn't.
    assert any(a["topic"] == "egress" for a in body["ai_only_findings"])
    # Voice raised accessibility; AI didn't.
    assert any(v["topic"] == "accessibility" for v in body["voice_only_findings"])
    assert body["voice_severity"] == "critical"


@pytest.mark.asyncio
async def test_voice_cross_validate_no_transcript(client):
    headers, drawing_id = await _register_and_seed(client, transcript=None)
    res = await client.post(
        f"/api/v1/drawings/{drawing_id}/voice-cross-validate", headers=headers,
    )
    assert res.status_code == 200, res.text
    assert res.json()["status"] == "no_transcript"


@pytest.mark.asyncio
async def test_review_brief_pdf_renders(client):
    transcript = (
        "Major issue with the ADA accessibility ramp turning radius — needs fix before permit."
    )
    headers, drawing_id = await _register_and_seed(client, transcript)
    pdf = await client.get(
        f"/api/v1/drawings/{drawing_id}/review-brief.pdf", headers=headers,
    )
    assert pdf.status_code == 200, pdf.text
    assert pdf.headers["content-type"].startswith("application/pdf")
    assert pdf.content[:4] == b"%PDF"
    assert "drawmark-review-" in pdf.headers.get("content-disposition", "")
    assert pdf.headers.get("x-drawmark-mode") == "deterministic"


@pytest.mark.asyncio
async def test_voice_cross_validate_unknown_drawing_404(client):
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "phaseb_404@drawmark.test",
            "password": "SecurePass123!",
            "full_name": "404 Reviewer",
            "role": "reviewer",
            "organization": "404 LLP",
            "license_number": "404-0",
        },
    )
    assert reg.status_code == 201, reg.text
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    res = await client.post("/api/v1/drawings/999999/voice-cross-validate", headers=headers)
    assert res.status_code == 404
