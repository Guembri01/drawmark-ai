"""
AI Service: OpenAI GPT-4.1-mini with mock fallback when no API key.
"""
import json
import logging
from typing import Optional
from app.config import settings

logger = logging.getLogger(__name__)

DISCIPLINE_ELEMENTS = {
    "architectural": [
        "Floor plans", "Exterior elevations", "Building sections", "Wall sections",
        "Door schedule", "Window schedule", "Finish schedule", "Roof plan",
        "Reflected ceiling plan", "Interior elevations", "Stair details", "Toilet room plans"
    ],
    "structural": [
        "Foundation plan", "Framing plan", "Column schedule", "Beam schedule",
        "Connection details", "Footing details", "Shear wall schedule",
        "Structural notes", "Load tables", "Special inspection requirements"
    ],
    "mechanical": [
        "HVAC floor plan", "Equipment schedule", "Ductwork layout",
        "Control diagrams", "Exhaust fan schedule", "Diffuser/grille schedule",
        "Energy calculations", "Plumbing fixture schedule"
    ],
    "electrical": [
        "Electrical floor plan", "Panel schedules", "Load calculations",
        "Single-line diagram", "Lighting plan", "Emergency lighting",
        "Exit sign locations", "Fire alarm devices", "Grounding details"
    ],
    "plumbing": [
        "Plumbing floor plan", "Fixture schedule", "Isometric diagrams",
        "Water heater details", "Backflow prevention", "Grease interceptor details",
        "Storm drainage", "Sanitary riser diagram"
    ],
    "civil": [
        "Site plan", "Grading plan", "Drainage plan", "Utility plan",
        "Erosion control plan", "Paving plan", "Landscape plan",
        "ADA parking layout", "Accessible routes"
    ],
    "fire_protection": [
        "Sprinkler floor plan", "Hydraulic calculations", "Head schedule",
        "Riser diagram", "Underground connection detail", "Water supply data",
        "Backflow preventer detail", "Seismic bracing details"
    ],
}

DISCIPLINE_ISSUES = {
    "architectural": [
        "Stair dimensions may not meet IBC 1011 requirements – verify riser height and tread depth",
        "Accessible toilet room clearances require verification per ADA 604",
        "Door hardware height must be confirmed at 34-48 inches AFF per ADA 404.2.7",
        "Egress path width along corridor may be constrained by projections",
    ],
    "structural": [
        "Hold-down anchor schedule not found – verify shear wall connections",
        "Beam splice locations require special inspection callout",
        "Foundation depth must be confirmed below frost depth for jurisdiction",
    ],
    "mechanical": [
        "Economizer provisions may be required per ASHRAE 90.1 6.5.1",
        "Exhaust fan capacities must match ASHRAE 62.1 ventilation requirements",
        "Equipment clearances for maintenance access not shown",
    ],
    "electrical": [
        "Emergency lighting coverage gaps may exist near stair landings",
        "Panel load calculation headroom should be verified at 80% capacity rule",
        "Exit sign spacing exceeds 100 ft maximum between signs in corridor",
    ],
    "plumbing": [
        "Water heater efficiency rating not listed – verify ASHRAE 90.1 Table 7.8 compliance",
        "Accessible lavatory clearance (17-inch knee clearance) not dimensioned",
        "Backflow preventer required at all irrigation connections",
    ],
    "civil": [
        "Accessible route slope from parking may exceed 1:20 – verify grading",
        "Van-accessible space 8-ft aisle may conflict with drive aisle layout",
        "Stormwater detention sizing documentation not included",
    ],
    "fire_protection": [
        "Hydraulic calculations must be submitted separately to authority",
        "Concealed space above ceiling may require additional sprinkler heads",
        "Attic sprinkler coverage per NFPA 13 must be shown",
    ],
}


class AIService:
    def __init__(self):
        self.has_api_key = bool(settings.openai_api_key)
        if self.has_api_key:
            try:
                from openai import AsyncOpenAI
                self.client = AsyncOpenAI(api_key=settings.openai_api_key)
            except Exception as e:
                logger.warning(f"Failed to initialize OpenAI client: {e}")
                self.has_api_key = False
                self.client = None
        else:
            self.client = None

    async def analyze_drawing(self, sheet_number: str, discipline: str, project_context: dict) -> dict:
        """Analyze a drawing and return detected elements and potential issues."""
        if self.has_api_key and self.client:
            return await self._ai_analyze_drawing(sheet_number, discipline, project_context)
        return self._mock_analyze_drawing(sheet_number, discipline, project_context)

    async def _ai_analyze_drawing(self, sheet_number: str, discipline: str, project_context: dict) -> dict:
        try:
            prompt = f"""You are a licensed building plan examiner reviewing technical drawings for permit compliance.

Sheet Number: {sheet_number}
Discipline: {discipline}
Project: {project_context.get('project_name', 'Unknown')}
Building Type: {project_context.get('building_type', 'Unknown')}
Occupancy Class: {project_context.get('occupancy_class', 'Unknown')}
Stories: {project_context.get('stories', 1)}
Area (sqft): {project_context.get('total_area_sqft', 0)}

List the typical drawing elements you would expect on this sheet, and flag any potential compliance issues.
Return JSON with keys: "elements_detected" (list of strings), "potential_issues" (list of strings), "confidence" (float 0-1).
Only return raw JSON, no markdown."""

            response = await self.client.chat.completions.create(
                model=settings.openai_model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.3,
                max_tokens=800,
            )
            content = response.choices[0].message.content.strip()
            payload = json.loads(content)
            payload["ai_source"] = "openai"
            payload["ai_model"] = settings.openai_model
            return payload
        except Exception as e:
            logger.error(f"OpenAI drawing analysis failed: {e}")
            return self._mock_analyze_drawing(sheet_number, discipline, project_context)

    def _mock_analyze_drawing(self, sheet_number: str, discipline: str, project_context: dict) -> dict:
        import random
        elements = DISCIPLINE_ELEMENTS.get(discipline, DISCIPLINE_ELEMENTS["architectural"])
        issues = DISCIPLINE_ISSUES.get(discipline, DISCIPLINE_ISSUES["architectural"])
        selected_elements = random.sample(elements, min(len(elements), random.randint(5, len(elements))))
        selected_issues = random.sample(issues, min(len(issues), random.randint(1, min(2, len(issues)))))
        return {
            "elements_detected": selected_elements,
            "potential_issues": selected_issues,
            "confidence": round(random.uniform(0.78, 0.94), 2),
            "ai_source": "mock",
            "ai_model": None,
        }

    async def generate_compliance_summary(self, project: dict, items: list) -> dict:
        """Generate a human-readable compliance review summary.

        Returns a dict with keys:
          - "summary": the human-readable text
          - "ai_source": "openai" | "mock"
          - "ai_model": settings.openai_model | None
        """
        if self.has_api_key and self.client:
            return await self._ai_compliance_summary(project, items)
        return self._mock_compliance_summary(project, items)

    async def _ai_compliance_summary(self, project: dict, items: list) -> dict:
        try:
            pass_count = sum(1 for i in items if i.get("status") == "pass")
            fail_count = sum(1 for i in items if i.get("status") == "fail")
            needs_info = sum(1 for i in items if i.get("status") == "needs_info")
            critical = sum(1 for i in items if i.get("severity") == "critical")

            prompt = f"""You are a senior building department plan examiner writing a compliance review summary.

Project: {project.get('project_name')}
Building Type: {project.get('building_type')} | Occupancy: {project.get('occupancy_class')}
Stories: {project.get('stories')} | Area: {project.get('total_area_sqft'):,.0f} sqft
Sprinklered: {project.get('sprinklered')}

Compliance Check Results:
- Pass: {pass_count}
- Fail: {fail_count}
- Needs Info: {needs_info}
- Critical Items: {critical}

Failed items: {[i['requirement'][:80] for i in items if i.get('status') == 'fail']}
Critical items: {[i['requirement'][:80] for i in items if i.get('severity') == 'critical']}

Write a professional 3-4 paragraph compliance summary for the permit applicant. Be specific about what corrections are needed and reference code sections."""

            response = await self.client.chat.completions.create(
                model=settings.openai_model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.4,
                max_tokens=600,
            )
            return {
                "summary": response.choices[0].message.content.strip(),
                "ai_source": "openai",
                "ai_model": settings.openai_model,
            }
        except Exception as e:
            logger.error(f"OpenAI summary generation failed: {e}")
            return self._mock_compliance_summary(project, items)

    def _mock_compliance_summary(self, project: dict, items: list) -> dict:
        pass_count = sum(1 for i in items if i.get("status") == "pass")
        fail_count = sum(1 for i in items if i.get("status") == "fail")
        needs_info = sum(1 for i in items if i.get("status") == "needs_info")
        critical = sum(1 for i in items if i.get("severity") == "critical")
        ibc_items = [i for i in items if i.get("code_standard") == "IBC"]
        ada_items = [i for i in items if i.get("code_standard") == "ADA"]
        nfpa_items = [i for i in items if i.get("code_standard") == "NFPA"]
        ashrae_items = [i for i in items if i.get("code_standard") == "ASHRAE"]

        summary = f"""COMPLIANCE REVIEW SUMMARY — {project.get('project_name', 'Building Project')}
Permit: {project.get('permit_number', 'N/A')} | {project.get('building_type', '').title()} | Occupancy {project.get('occupancy_class', '')} | {project.get('stories', 1)} Stories | {project.get('total_area_sqft', 0):,.0f} sqft

REVIEW RESULTS OVERVIEW:
A total of {len(items)} compliance items were evaluated across four code standards (IBC 2021, ADA 2010, NFPA 72/101, ASHRAE 90.1). Of these, {pass_count} items passed review, {fail_count} items failed and require correction, and {needs_info} items require additional information or drawing clarification before a determination can be made. There are {critical} critical-severity items that must be resolved prior to permit issuance.

IBC FINDINGS ({len(ibc_items)} items): International Building Code review identified egress system compliance as the primary area requiring attention. Means of egress width calculations (IBC 1005.1), exit counts (IBC 1006.3), and travel distance measurements (IBC 1017.2) must be dimensioned and confirmed on the floor plans. {"A sprinkler system deficiency has been flagged and must be corrected prior to approval." if fail_count > 0 else "Structural fire resistance and construction type documentation appear adequate pending final drawing review."}

ADA FINDINGS ({len(ada_items)} items): Americans with Disabilities Act review requires verification of accessible routes, door clear widths, parking layout, and restroom clearances on the submitted drawings. {"Elevator or accessible vertical access provisions must be shown for this multi-story building." if project.get('stories', 1) > 1 and project.get('building_type') != 'residential' else "Single-story configuration reduces vertical accessibility concerns."} All items flagged as 'needs_info' require written response and updated drawings.

NFPA/ASHRAE FINDINGS ({len(nfpa_items)} NFPA, {len(ashrae_items)} ASHRAE items): Fire protection plans and energy compliance documentation must be submitted as part of the drawing set. Emergency lighting, exit sign placement, and fire alarm device layout require engineering plans sealed by a licensed engineer. {"ASHRAE 90.1 energy compliance forms, including LPD calculations and equipment efficiency schedules, must be included with mechanical and electrical drawings." if ashrae_items else ""}

ACTION REQUIRED: Applicant must submit corrected drawings addressing all 'fail' and 'needs_info' items before permit issuance. A written response letter keyed to each compliance item is required with the resubmittal."""

        return {"summary": summary, "ai_source": "mock", "ai_model": None}

    async def generate_permit_conditions(self, project: dict, review: dict) -> dict:
        """Generate permit conditions text.

        Returns a dict with keys "conditions" (text), "ai_source", "ai_model".
        """
        if self.has_api_key and self.client:
            return await self._ai_permit_conditions(project, review)
        return self._mock_permit_conditions(project, review)

    async def _ai_permit_conditions(self, project: dict, review: dict) -> dict:
        try:
            prompt = f"""You are a building official generating permit conditions for approval.

Project: {project.get('project_name')}
Building Type: {project.get('building_type')}
Occupancy: {project.get('occupancy_class')}
Construction Type: {project.get('construction_type')}
Stories: {project.get('stories')}
Sprinklered: {project.get('sprinklered')}
Review Result: {review.get('overall_result', 'approved_with_conditions')}

Generate 6-8 specific permit conditions as a numbered list. Each condition should reference applicable code sections. Be specific and enforceable. Do not include markdown formatting."""

            response = await self.client.chat.completions.create(
                model=settings.openai_model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.3,
                max_tokens=600,
            )
            return {
                "conditions": response.choices[0].message.content.strip(),
                "ai_source": "openai",
                "ai_model": settings.openai_model,
            }
        except Exception as e:
            logger.error(f"OpenAI permit conditions failed: {e}")
            return self._mock_permit_conditions(project, review)

    def _mock_permit_conditions(self, project: dict, review: dict) -> dict:
        sprinkler_cond = (
            "3. The automatic fire sprinkler system shall be installed per NFPA 13 and inspected by the local fire authority prior to concealment of any piping. Hydraulic calculations and sprinkler head shop drawings must be submitted for approval prior to installation."
            if project.get("sprinklered")
            else "3. If a sprinkler system is installed, all work must comply with NFPA 13 and be permitted separately under a fire protection permit."
        )
        elevator_cond = (
            "4. Elevator installation requires a separate elevator permit and inspection by the state elevator inspection division. Final certificate of occupancy will not be issued until elevator inspection approval is received."
            if project.get("stories", 1) > 1 and project.get("building_type") != "residential"
            else "4. All stairways must be constructed per approved plans and inspected prior to drywall enclosure."
        )

        conditions_text = f"""PERMIT CONDITIONS — {project.get('project_name', 'Building Project')}
Permit Number: {project.get('permit_number', 'N/A')}
Building Type: {project.get('building_type', '').title()} | Occupancy: {project.get('occupancy_class', '')} | Construction Type: {project.get('construction_type', '')}

This permit is issued subject to the following conditions. All conditions must be satisfied prior to final inspection and certificate of occupancy:

1. Construction shall comply with the approved drawings and specifications on file with the Building Department. Any deviation from the approved plans requires written approval prior to construction. Changes that affect life safety, fire resistance, or accessibility require an amended permit application.

2. Special inspections per IBC Chapter 17 shall be performed by an approved special inspection agency. A statement of special inspections must be submitted and approved prior to commencing structural work. Inspection records shall be maintained on the jobsite and submitted to the building department upon project completion.

{sprinkler_cond}

{elevator_cond}

5. Accessibility compliance (ADA 2010 Standards / CBC Chapter 11B where applicable) shall be verified during field inspection. All accessible parking spaces, routes, restrooms, and entrances must be fully complete and functional prior to final inspection. A qualified accessibility consultant's sign-off may be required.

6. Energy compliance (ASHRAE 90.1 or applicable energy code) shall be verified during construction. Insulation R-values, fenestration performance, HVAC equipment efficiencies, and lighting power densities must match approved energy compliance documentation. Certificate of compliance forms must be posted in the building upon completion.

7. A temporary certificate of occupancy will not be issued until all life-safety systems (fire alarm, emergency lighting, exit signs, egress paths) are operational and inspected. Permanent certificate of occupancy requires all punch list items to be resolved to the satisfaction of the building official.

8. This permit expires 180 days from issuance or from the date of the last approved inspection if no inspection has been requested within 180 days. Extension requests must be submitted in writing prior to permit expiration."""

        return {"conditions": conditions_text, "ai_source": "mock", "ai_model": None}

    async def classify_project_complexity(self, project: dict) -> dict:
        """Classify project complexity and risk score."""
        if self.has_api_key and self.client:
            return await self._ai_classify_complexity(project)
        return self._mock_classify_complexity(project)

    async def _ai_classify_complexity(self, project: dict) -> dict:
        try:
            prompt = f"""Classify the complexity of this building permit project for plan review resource allocation.

Building Type: {project.get('building_type')}
Occupancy: {project.get('occupancy_class')}
Construction Type: {project.get('construction_type')}
Stories: {project.get('stories')}
Area (sqft): {project.get('total_area_sqft')}
Occupant Load: {project.get('occupant_load')}
Sprinklered: {project.get('sprinklered')}

Return JSON with keys: "complexity" (simple/standard/complex/high_complexity), "risk_score" (0-100 integer), "review_priority" (low/normal/high/urgent).
Only return raw JSON."""

            response = await self.client.chat.completions.create(
                model=settings.openai_model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.2,
                max_tokens=200,
            )
            payload = json.loads(response.choices[0].message.content.strip())
            payload["ai_source"] = "openai"
            payload["ai_model"] = settings.openai_model
            return payload
        except Exception as e:
            logger.error(f"OpenAI complexity classification failed: {e}")
            return self._mock_classify_complexity(project)

    def _mock_classify_complexity(self, project: dict) -> dict:
        area = project.get("total_area_sqft", 0)
        stories = project.get("stories", 1)
        occupant_load = project.get("occupant_load", 0)
        building_type = project.get("building_type", "residential")

        score = 0
        # Area contribution (0-25)
        if area < 2000:
            score += 5
        elif area < 10000:
            score += 15
        elif area < 50000:
            score += 20
        else:
            score += 25

        # Stories contribution (0-25)
        if stories == 1:
            score += 5
        elif stories <= 3:
            score += 12
        elif stories <= 6:
            score += 20
        else:
            score += 25

        # Occupant load contribution (0-20)
        if occupant_load < 50:
            score += 5
        elif occupant_load < 200:
            score += 10
        elif occupant_load < 500:
            score += 15
        else:
            score += 20

        # Building type contribution (0-30)
        type_scores = {
            "residential": 5,
            "commercial": 15,
            "mixed_use": 20,
            "industrial": 18,
            "institutional": 22,
            "assembly": 25,
        }
        score += type_scores.get(building_type, 10)

        # Determine complexity level
        if score < 25:
            complexity = "simple"
            priority = "low"
        elif score < 50:
            complexity = "standard"
            priority = "normal"
        elif score < 70:
            complexity = "complex"
            priority = "high"
        else:
            complexity = "high_complexity"
            priority = "urgent"

        return {
            "complexity": complexity,
            "risk_score": min(score, 100),
            "review_priority": priority,
            "ai_source": "mock",
            "ai_model": None,
        }


ai_service = AIService()
