from __future__ import annotations
"""
DrawMark AI — ordered integration tests.
All tests share state via module-level variables to simulate a user session.
"""
import pytest

# Shared state across ordered tests
_state: dict = {}


@pytest.mark.asyncio
async def test_register(client):
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "examiner@drawmark.test",
            "password": "SecurePass123!",
            "full_name": "Plan Examiner",
            "role": "reviewer",
            "organization": "City Building Dept",
            "license_number": "PE-99001",
        },
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert "access_token" in data
    assert data["user"]["email"] == "examiner@drawmark.test"
    _state["token"] = data["access_token"]
    _state["user_id"] = data["user"]["id"]


@pytest.mark.asyncio
async def test_login(client):
    resp = await client.post(
        "/api/v1/auth/login",
        json={
            "email": "examiner@drawmark.test",
            "password": "SecurePass123!",
        },
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert "access_token" in data
    _state["token"] = data["access_token"]


@pytest.mark.asyncio
async def test_create_project(client):
    headers = {"Authorization": f"Bearer {_state['token']}"}
    resp = await client.post(
        "/api/v1/projects/",
        headers=headers,
        json={
            "project_name": "Downtown Office Tower",
            "address": "123 Main Street",
            "city": "Springfield",
            "state": "IL",
            "zip_code": "62701",
            "building_type": "commercial",
            "occupancy_class": "B",
            "construction_type": "IIA",
            "total_area_sqft": 45000.0,
            "stories": 6,
            "occupant_load": 350,
            "sprinklered": True,
            "applicant_name": "Apex Developers LLC",
            "architect_of_record": "Jane Doe, AIA",
        },
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert "permit_number" in data
    assert data["building_type"] == "commercial"
    assert data["ai_risk_score"] >= 0
    assert data["ai_complexity"] in ["simple", "standard", "complex", "high_complexity"]
    _state["project_id"] = data["id"]
    _state["permit_number"] = data["permit_number"]


@pytest.mark.asyncio
async def test_create_review(client):
    headers = {"Authorization": f"Bearer {_state['token']}"}
    resp = await client.post(
        "/api/v1/reviews/",
        headers=headers,
        params={"project_id": _state["project_id"]},
        json={
            "review_type": "initial",
            "code_standards": "IBC2021,ADA2010,NFPA72,ASHRAE90.1",
        },
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["project_id"] == _state["project_id"]
    assert data["status"] == "in_progress"
    assert "compliance_items" in data
    assert len(data["compliance_items"]) > 0
    _state["review_id"] = data["id"]
    _state["compliance_items"] = data["compliance_items"]


@pytest.mark.asyncio
async def test_list_compliance_items(client):
    headers = {"Authorization": f"Bearer {_state['token']}"}
    resp = await client.get(
        f"/api/v1/reviews/{_state['review_id']}",
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["id"] == _state["review_id"]
    items = data["compliance_items"]
    assert len(items) > 0

    # Verify items contain expected code standards
    standards = {item["code_standard"] for item in items}
    assert "IBC" in standards
    assert "ADA" in standards
    assert "NFPA" in standards

    # Store first item id for next test
    _state["item_id"] = items[0]["id"]


@pytest.mark.asyncio
async def test_update_compliance_item(client):
    headers = {"Authorization": f"Bearer {_state['token']}"}
    resp = await client.patch(
        f"/api/v1/reviews/{_state['review_id']}/items/{_state['item_id']}",
        headers=headers,
        json={
            "status": "pass",
            "finding": "Verified on floor plans – egress width meets IBC 1005.1 requirements.",
            "sheet_reference": "A-101",
            "resolved": True,
        },
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["status"] == "pass"
    assert data["resolved"] is True
    assert data["sheet_reference"] == "A-101"


@pytest.mark.asyncio
async def test_complete_review(client):
    headers = {"Authorization": f"Bearer {_state['token']}"}
    resp = await client.patch(
        f"/api/v1/reviews/{_state['review_id']}/complete",
        headers=headers,
        json={
            "overall_result": "approved_with_conditions",
            "ai_summary": "Review completed. Building meets major code requirements with minor conditions.",
        },
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["status"] == "completed"
    assert data["overall_result"] == "approved_with_conditions"
    assert data["completed_at"] is not None


@pytest.mark.asyncio
async def test_analytics(client):
    headers = {"Authorization": f"Bearer {_state['token']}"}
    resp = await client.get("/api/v1/analytics/dashboard", headers=headers)
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert "total_projects" in data
    assert data["total_projects"] >= 1
    assert "approved_rate" in data
    assert "avg_review_days" in data
    assert "open_deficiencies" in data
    assert "by_status" in data
    assert "by_building_type" in data
    assert "by_occupancy" in data
    assert "compliance_pass_rates_by_code" in data
    assert data["open_deficiencies"] >= 0
