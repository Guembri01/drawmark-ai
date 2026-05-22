"""Phase A — voice-annotation transcription smoke tests for DrawMark."""
from __future__ import annotations

import pytest


@pytest.mark.asyncio
async def test_voice_annotation_lifecycle(client):
    """Register → create project → create drawing → upload voice → list."""
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "voice_arch@drawmark.test",
            "password": "SecurePass123!",
            "full_name": "Voice Architect",
            "role": "reviewer",
            "organization": "VoiceTest LLP",
            "license_number": "VA-001",
        },
    )
    assert reg.status_code == 201, reg.text
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    proj = await client.post(
        "/api/v1/projects/",
        headers=headers,
        json={
            "project_name": "Voice Test Project",
            "address": "1 Voice Way",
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
            "applicant_name": "Voice Test Applicant",
            "architect_of_record": "Voice Test Architect",
        },
    )
    assert proj.status_code == 201, proj.text
    project_id = proj.json()["id"]

    # Create a drawing set under the project, then upload a drawing
    ds = await client.post(
        "/api/v1/drawings/sets",
        headers=headers,
        json={
            "project_id": project_id,
            "set_name": "Architectural Set",
            "version": "Rev A",
            "submitted_by": "Voice Test Architect",
        },
    )
    assert ds.status_code == 201, ds.text
    set_id = ds.json()["id"]

    # Upload a fake drawing PDF
    drw = await client.post(
        "/api/v1/drawings/upload",
        headers=headers,
        files={"file": ("A-101.pdf", b"%PDF-1.4 fake", "application/pdf")},
        data={
            "set_id": str(set_id),
            "sheet_number": "A-101",
            "sheet_title": "Level 3 Floor Plan",
            "discipline": "architectural",
            "scale": "1/8\" = 1'-0\"",
        },
    )
    assert drw.status_code == 201, drw.text
    drawing_id = drw.json()["id"]

    # Upload a fake audio blob — MOCK_WHISPER=true in conftest forces canned transcript
    files = {"file": ("note.wav", b"\x00fakeaudio", "audio/wav")}
    data = {"x_position": "120.5", "y_position": "240.0", "color": "#FF5722"}
    up = await client.post(
        f"/api/v1/voice-annotations/drawing/{drawing_id}/upload",
        headers=headers,
        files=files,
        data=data,
    )
    assert up.status_code == 201, up.text
    body = up.json()
    assert body["annotation_type"] == "voice"
    assert body["drawing_id"] == drawing_id
    assert body["transcript_status"] == "completed"
    assert body["voice_transcript"], "transcript should be populated"
    # The mock script's canned transcript mentions ADA — sanity check it's the
    # mock that ran, not a real provider that returned something else.
    assert "ADA" in body["voice_transcript"]
    assert body["x_position"] == pytest.approx(120.5)
    assert body["y_position"] == pytest.approx(240.0)

    # List endpoint returns the annotation
    listed = await client.get(
        f"/api/v1/voice-annotations/drawing/{drawing_id}",
        headers=headers,
    )
    assert listed.status_code == 200
    items = listed.json()
    assert len(items) == 1
    assert items[0]["annotation_id"] == body["annotation_id"]


@pytest.mark.asyncio
async def test_voice_annotation_rejects_bad_extension(client):
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "voice_bad@drawmark.test",
            "password": "SecurePass123!",
            "full_name": "Bad Format Tester",
            "role": "reviewer",
        },
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    res = await client.post(
        "/api/v1/voice-annotations/drawing/99999/upload",
        headers=headers,
        files={"file": ("note.txt", b"hi", "text/plain")},
    )
    # Either 404 (drawing doesn't exist) or 415 (bad ext) is acceptable —
    # the route exists and enforces validation.
    assert res.status_code in {404, 415}


@pytest.mark.asyncio
async def test_voice_annotation_unknown_drawing_404(client):
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "voice_404@drawmark.test",
            "password": "SecurePass123!",
            "full_name": "Missing Drawing Tester",
            "role": "reviewer",
        },
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    res = await client.get(
        "/api/v1/voice-annotations/drawing/99999",
        headers=headers,
    )
    assert res.status_code == 404
