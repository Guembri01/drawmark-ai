"""
DrawMark AI — Comprehensive Seed Data Script

Usage:
    python seed_data.py          # append-only (skips rows that already exist)
    python seed_data.py --reset  # drop_all + create_all + reseed
"""
import argparse
import asyncio
import os
from datetime import datetime, timezone, timedelta

os.environ.setdefault("SECRET_KEY", "seed-secret-key-for-dev-minimum-32-chars!!")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./drawmark_audit.db")

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from app.database import Base
from app import models
from passlib.context import CryptContext

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

DB_URL = os.environ.get("DATABASE_URL", "sqlite+aiosqlite:///./drawmark_audit.db")
engine = create_async_engine(DB_URL, echo=False, connect_args={"check_same_thread": False} if "sqlite" in DB_URL else {})
AsyncSessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


def dt(days_ago: int = 0) -> datetime:
    return (datetime.now(timezone.utc) - timedelta(days=days_ago)).replace(tzinfo=None)


def project_days_ago(index: int) -> int:
    """Deterministic submitted_at offset for project N — spread across the last 90 days.

    Returns days_ago value derived from index. Reproducible across runs.
    """
    # Hash-free linear spread: every project gets a slot in [1, 90]
    return ((index * 17) % 89) + 1


async def seed(reset: bool = False):
    if reset:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
            await conn.run_sync(Base.metadata.create_all)
    else:
        # Default: ensure tables exist but never drop existing data.
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    async def _get_or_create_user(db: AsyncSession, user_kwargs: dict) -> models.User:
        existing = await db.execute(
            select(models.User).where(models.User.email == user_kwargs["email"])
        )
        u = existing.scalar_one_or_none()
        if u:
            return u
        u = models.User(**user_kwargs)
        db.add(u)
        await db.flush()
        return u

    async with AsyncSessionLocal() as db:
        # ── Users ────────────────────────────────────────────────────────────────
        # NB: the demo admin email is admin@drawmark.test in some env files and
        # admin@drawmark.ai here — we keep both seeded so demo logins keep working.
        admin = await _get_or_create_user(db, dict(
            email="admin@drawmark.ai",
            hashed_password=pwd_context.hash("Admin123!"),
            full_name="Admin User",
            role="admin",
            organization="DrawMark AI",
            is_active=True,
            created_at=dt(120),
        ))
        admin_test = await _get_or_create_user(db, dict(
            email="admin@drawmark.test",
            hashed_password=pwd_context.hash("Admin123!"),
            full_name="Admin Demo",
            role="admin",
            organization="DrawMark AI",
            is_active=True,
            created_at=dt(120),
        ))
        examiner1 = await _get_or_create_user(db, dict(
            email="examiner@drawmark.test",
            hashed_password=pwd_context.hash("SecurePass123!"),
            full_name="James Carter",
            role="plan_examiner",
            organization="City Planning Department",
            license_number="PE-2024-0042",
            is_active=True,
            created_at=dt(90),
        ))
        examiner2 = await _get_or_create_user(db, dict(
            email="sofia.reyes@cityplanning.gov",
            hashed_password=pwd_context.hash("SecurePass123!"),
            full_name="Sofia Reyes",
            role="plan_examiner",
            organization="City Planning Department",
            license_number="PE-2024-0071",
            is_active=True,
            created_at=dt(60),
        ))
        await db.flush()

        # ── Projects ─────────────────────────────────────────────────────────────
        # P1 — Downtown Office Tower (Commercial, 25 stories, 450,000 sqft) — approved
        p1 = models.BuildingProject(
            permit_number="BP-2026-10001",
            project_name="Downtown Office Tower",
            address="1200 Commerce Plaza Drive",
            city="Chicago",
            state="IL",
            zip_code="60601",
            building_type="commercial",
            occupancy_class="B",
            construction_type="IA",
            total_area_sqft=450000.0,
            stories=25,
            occupant_load=3500,
            sprinklered=True,
            applicant_name="Apex Developers LLC",
            architect_of_record="Chen & Associates AIA",
            status="approved",
            submitted_at=dt(project_days_ago(1)),
            assigned_reviewer_id=examiner1.id,
            ai_risk_score=72.5,
            ai_complexity="High Complexity",
            ai_source="mock",
        )

        # P2 — Harbor Residential Complex (Residential, 8 stories, 120 units) — under_review
        p2 = models.BuildingProject(
            permit_number="BP-2026-10002",
            project_name="Harbor Residential Complex",
            address="845 Waterfront Boulevard",
            city="San Francisco",
            state="CA",
            zip_code="94105",
            building_type="residential",
            occupancy_class="R-2",
            construction_type="IIA",
            total_area_sqft=120000.0,
            stories=8,
            occupant_load=480,
            sprinklered=True,
            applicant_name="Blue Horizon Properties Inc.",
            architect_of_record="Marina Design Group PLLC",
            status="under_review",
            submitted_at=dt(project_days_ago(2)),
            assigned_reviewer_id=examiner1.id,
            ai_risk_score=48.0,
            ai_complexity="Standard",
            ai_source="mock",
        )

        # P3 — Westside Medical Center (Healthcare, 5 stories, 200 beds) — corrections_required
        p3 = models.BuildingProject(
            permit_number="BP-2026-10003",
            project_name="Westside Medical Center",
            address="3300 Health Sciences Parkway",
            city="Houston",
            state="TX",
            zip_code="77030",
            building_type="institutional",
            occupancy_class="I-2",
            construction_type="IA",
            total_area_sqft=280000.0,
            stories=5,
            occupant_load=1200,
            sprinklered=True,
            applicant_name="Meridian Health Systems",
            architect_of_record="Dr. Patricia Wong AIA, LEED AP",
            status="corrections_required",
            submitted_at=dt(project_days_ago(3)),
            assigned_reviewer_id=examiner2.id,
            ai_risk_score=88.0,
            ai_complexity="High Complexity",
            ai_source="mock",
        )

        # P4 — Transit Hub Renovation (Infrastructure, 2 levels, 50,000 sqft) — submitted
        p4 = models.BuildingProject(
            permit_number="BP-2026-10004",
            project_name="Transit Hub Renovation",
            address="500 Central Station Square",
            city="Denver",
            state="CO",
            zip_code="80202",
            building_type="assembly",
            occupancy_class="A-3",
            construction_type="IIB",
            total_area_sqft=50000.0,
            stories=2,
            occupant_load=800,
            sprinklered=False,
            applicant_name="Metro Transit Authority",
            architect_of_record="Urban Infrastructure Studio LLC",
            status="submitted",
            submitted_at=dt(project_days_ago(4)),
            assigned_reviewer_id=None,
            ai_risk_score=61.5,
            ai_complexity="Moderate",
            ai_source="mock",
        )

        # Check-then-insert: skip projects whose permit_number already exists.
        async def _swap_if_exists(p: models.BuildingProject):
            ex = await db.execute(
                select(models.BuildingProject).where(
                    models.BuildingProject.permit_number == p.permit_number
                )
            )
            existing = ex.scalar_one_or_none()
            # Returns (persisted_row_or_constructed, is_new)
            return (existing, False) if existing else (p, True)

        p1_obj, p1_new = await _swap_if_exists(p1)
        p2_obj, p2_new = await _swap_if_exists(p2)
        p3_obj, p3_new = await _swap_if_exists(p3)
        p4_obj, p4_new = await _swap_if_exists(p4)
        new_projects = [obj for obj, is_new in
                        [(p1_obj, p1_new), (p2_obj, p2_new), (p3_obj, p3_new), (p4_obj, p4_new)]
                        if is_new]
        if new_projects:
            db.add_all(new_projects)
            await db.flush()

        p1, p2, p3, p4 = p1_obj, p2_obj, p3_obj, p4_obj

        # If no project was newly inserted, downstream rows (drawings, reviews,
        # items, permits) are almost certainly present too — skip the heavy
        # bulk-insert path to keep the seed idempotent without unique violations.
        if not new_projects:
            await db.commit()
            print("Seed: all projects already present — nothing to insert (use --reset for clean reseed)")
            return

        # ── Drawing Sets ─────────────────────────────────────────────────────────
        def make_drawing_sets(project, sets_data):
            sets = []
            for s in sets_data:
                ds = models.DrawingSet(
                    project_id=project.id,
                    set_name=s["name"],
                    version=s["version"],
                    status=s["status"],
                    submitted_at=dt(s["days_ago"]),
                )
                sets.append(ds)
            return sets

        p1_sets = make_drawing_sets(p1, [
            {"name": "Architectural Drawings Set A", "version": "3.0", "status": "approved", "days_ago": 80},
            {"name": "Structural Engineering Drawings", "version": "2.1", "status": "approved", "days_ago": 78},
            {"name": "MEP Systems Drawings", "version": "2.0", "status": "approved", "days_ago": 75},
        ])
        p2_sets = make_drawing_sets(p2, [
            {"name": "Architectural Drawings Set A", "version": "1.0", "status": "under_review", "days_ago": 40},
            {"name": "Structural Engineering Drawings", "version": "1.0", "status": "pending_review", "days_ago": 38},
            {"name": "MEP Systems Drawings", "version": "1.0", "status": "pending_review", "days_ago": 36},
        ])
        p3_sets = make_drawing_sets(p3, [
            {"name": "Architectural Drawings Set A", "version": "2.0", "status": "corrections_required", "days_ago": 60},
            {"name": "Structural Engineering Drawings", "version": "1.5", "status": "approved", "days_ago": 58},
            {"name": "MEP Systems Drawings", "version": "1.2", "status": "corrections_required", "days_ago": 55},
            {"name": "Medical Equipment Plans", "version": "1.0", "status": "pending_review", "days_ago": 50},
        ])
        p4_sets = make_drawing_sets(p4, [
            {"name": "Architectural Drawings Set A", "version": "1.0", "status": "pending_review", "days_ago": 6},
            {"name": "Structural Engineering Drawings", "version": "1.0", "status": "pending_review", "days_ago": 5},
            {"name": "MEP Systems Drawings", "version": "1.0", "status": "pending_review", "days_ago": 4},
        ])

        all_sets = p1_sets + p2_sets + p3_sets + p4_sets
        db.add_all(all_sets)
        await db.flush()

        # ── Compliance Reviews ────────────────────────────────────────────────────
        # Review for P1 — completed (approved) — 18 days to complete
        r1_created = dt(88)
        r1_completed = dt(70)
        r1 = models.ComplianceReview(
            project_id=p1.id,
            reviewer_id=examiner1.id,
            review_type="full",
            code_standards="IBC2021,ADA2010,NFPA72,ASHRAE90.1",
            status="completed",
            overall_result="approved_with_conditions",
            created_at=r1_created,
            completed_at=r1_completed,
            ai_summary="""COMPLIANCE REVIEW SUMMARY — Downtown Office Tower
Permit: BP-2026-10001 | Standards: IBC 2021 · ADA 2010 · NFPA 72 · ASHRAE 90.1

IBC 2021 — STRUCTURAL & EGRESS
High-rise provisions (IBC §403) satisfied: automatic sprinkler system verified on A-201 through A-210. Means of egress width calculations confirm 1,050 inches total egress capacity for 3,500 occupants per IBC §1005.1. Travel distance measured at 215 ft max to nearest exit stair — within the 250-ft sprinklered limit for Occupancy B. Construction Type IA confirmed with 3-hour structural fire resistance as required by IBC Table 601.

ADA 2010 — ACCESSIBILITY
Accessible route from garage Level B1 through main lobby confirmed per ADA §206.2. Elevator bank (3 cabs) confirmed per ADA §407 — cab dimensions 80"×54" exceed minimum. Door schedule shows 36" clear width at all accessible entries. Parking: 175 accessible spaces provided (7 van-accessible), meeting ADA §502 requirements for 2,400-space garage.

NFPA 72 — FIRE ALARM & LIFE SAFETY
Fire alarm plans (E-501 through E-510) show complete coverage. Smoke detectors spaced per NFPA 72 Table 17.6.3.1. Voice evacuation system per high-rise requirements. Horn/strobe devices at all required locations including restrooms. FACP with remote annunciator at Fire Command Center — PASS.

ASHRAE 90.1 — ENERGY
Building envelope meets Climate Zone 5A requirements: R-20 ci wall insulation, R-30 roof. Window-to-wall ratio: 38% (below 40% maximum). Curtain wall SHGC = 0.25, U-factor = 0.38 — both compliant. LED lighting throughout, LPD = 0.82 W/sqft (below 0.90 office allowance).

ACTION REQUIRED
1. Provide hydraulic calculations for sprinkler system (deferred submittal)
2. Submit fire pump shop drawings within 30 days of permit issuance
3. Mechanical equipment cut sheets must be submitted prior to rough inspection""",
        )

        # Review for P2 — in progress (Harbor Residential)
        r2_created = dt(35)
        r2 = models.ComplianceReview(
            project_id=p2.id,
            reviewer_id=examiner1.id,
            review_type="full",
            code_standards="IBC2021,ADA2010,NFPA72,ASHRAE90.1",
            status="in_progress",
            overall_result=None,
            created_at=r2_created,
            completed_at=None,
            ai_summary="""COMPLIANCE REVIEW IN PROGRESS — Harbor Residential Complex
Permit: BP-2026-10002 | Standards: IBC 2021 · ADA 2010 · NFPA 72 · ASHRAE 90.1

IBC 2021 — STRUCTURAL & EGRESS
Egress width for 480 occupants requires minimum 144 inches — floor plans A-101 through A-108 submitted. Travel distance not yet verified. Exit stairs shown at north and south ends of building; exit discharge paths require clarification at grade level. Construction Type IIA confirmed.

ADA 2010 — ACCESSIBILITY
Site plan shows accessible parking — accessible route to main lobby elevator confirmed. Door schedule submitted but clear width dimensions missing on 6 units (Units 201, 202, 301, 302, 401, 402). Elevator cab dimensions: 80"×54" — PASS.

NFPA 72 — FIRE ALARM
Fire alarm plans submitted (E-401 through E-405). Smoke detector spacing requires verification on levels 5-8. No deficiencies in lobby/corridors. Pull station locations correct.

ASHRAE 90.1 — ENERGY (Not Applicable)
Residential occupancy R-2 is governed by California Title 24, not ASHRAE 90.1. Title 24 energy compliance documentation required separately.

PENDING ITEMS
Multiple items require drawing clarification before review can be completed. Primary deficiencies relate to ADA door clearances and NFPA smoke detector verification on upper floors.""",
        )

        # Review for P3 — completed (denied/corrections) — 22 days to complete
        r3_created = dt(62)
        r3_completed = dt(40)
        r3 = models.ComplianceReview(
            project_id=p3.id,
            reviewer_id=examiner2.id,
            review_type="full",
            code_standards="IBC2021,ADA2010,NFPA72,ASHRAE90.1",
            status="completed",
            overall_result="denied",
            created_at=r3_created,
            completed_at=r3_completed,
            ai_summary="""COMPLIANCE REVIEW — CORRECTIONS REQUIRED — Westside Medical Center
Permit: BP-2026-10003 | Standards: IBC 2021 · ADA 2010 · NFPA 72 · ASHRAE 90.1

IBC 2021 — CRITICAL DEFICIENCIES
Healthcare occupancy I-2 triggers stringent high-rise and area separation requirements. CRITICAL: Smoke compartment boundaries not shown on floor plans 2 through 5 — IBC §407.4 requires compartments not exceeding 22,500 sqft. Current plans show open floor plates of 56,000 sqft. Sprinkler system indicated but no hydraulic calculations submitted.

ADA 2010 — MAJOR DEFICIENCIES
Patient room layouts (units 200-series) do not show the required 60-inch clear floor space beside beds (ADA §805.2). Door maneuvering clearances at patient rooms are 12 inches on latch side — minimum 18 inches required. Accessible restroom in emergency department does not show 60-inch turning radius.

NFPA 72 — CRITICAL DEFICIENCIES
Healthcare occupancies require NFPA 72 Chapter 23 compliance (Protected Premises). Hospital-grade notification appliances required. Current plans show standard commercial equipment — not acceptable for I-2 occupancy. Mass notification system required per NFPA 72 §23.8.

ASHRAE 90.1 — DEFICIENCIES
HVAC schedule incomplete — efficiency ratings not provided for 22 of 38 air handling units. Chiller plant design submitted without energy model. LPD calculations for clinical areas missing.

CORRECTIONS REQUIRED — RESUBMIT ALL SHEETS
1. [CRITICAL] Add smoke compartmentation walls to all floor plans per IBC §407.4
2. [CRITICAL] Upgrade fire alarm to healthcare-grade NFPA 72 Chapter 23 compliant system
3. [MAJOR] Revise all patient room layouts for ADA §805.2 compliance
4. [MAJOR] Complete mechanical equipment schedule with efficiency ratings
5. [MAJOR] Submit full energy model per ASHRAE 90.1 Appendix G""",
        )

        db.add_all([r1, r2, r3])
        await db.flush()

        # ── Compliance Items ──────────────────────────────────────────────────────

        # P1 — Approved project — mostly passed items
        p1_items = [
            # IBC
            models.ComplianceItem(review_id=r1.id, code_standard="IBC", code_section="IBC 1005.1",
                requirement="Means of egress width: minimum 1,050 inches required for 3,500 occupants",
                status="pass", severity="critical", resolved=True, resolved_at=dt(75),
                finding="Egress width calculations verified on sheets A-201 through A-210. Total egress capacity = 1,120 inches."),
            models.ComplianceItem(review_id=r1.id, code_standard="IBC", code_section="IBC 403",
                requirement="High-rise requirements: automatic sprinkler system, smoke control, emergency power",
                status="pass", severity="critical", resolved=True, resolved_at=dt(76),
                finding="Building exceeds 75 ft. High-rise provisions verified. Sprinkler system indicated on all floors."),
            models.ComplianceItem(review_id=r1.id, code_standard="IBC", code_section="IBC 903.3",
                requirement="Automatic sprinkler system required for commercial building over 5,000 sqft",
                status="pass", severity="critical", resolved=True, resolved_at=dt(76),
                finding="NFPA 13 sprinkler system provided throughout. Hydraulic calculations deferred submittal approved."),
            models.ComplianceItem(review_id=r1.id, code_standard="IBC", code_section="IBC 1006.3",
                requirement="Minimum 4 exits required for 3,500 occupants",
                status="pass", severity="major", resolved=True, resolved_at=dt(74),
                finding="Six exit stairs provided at perimeter — exceeds minimum requirement."),
            models.ComplianceItem(review_id=r1.id, code_standard="IBC", code_section="IBC 1017.2",
                requirement="Maximum exit access travel distance: 350 ft (sprinkler allowance applied)",
                status="pass", severity="major", resolved=True, resolved_at=dt(74),
                finding="Maximum travel distance measured at 215 ft — within 350 ft sprinklered limit."),
            # ADA
            models.ComplianceItem(review_id=r1.id, code_standard="ADA", code_section="ADA 206.2",
                requirement="Accessible route from site arrival points to each accessible space",
                status="pass", severity="major", resolved=True, resolved_at=dt(73),
                finding="Accessible route from parking garage Level B1 through main lobby confirmed."),
            models.ComplianceItem(review_id=r1.id, code_standard="ADA", code_section="ADA 407",
                requirement="Elevator required for multi-story non-residential building",
                status="pass", severity="critical", resolved=True, resolved_at=dt(73),
                finding="3 elevator cabs provided: 80x54 inch cab dimensions exceed ADA minimum."),
            models.ComplianceItem(review_id=r1.id, code_standard="ADA", code_section="ADA 502",
                requirement="Accessible parking: 1 per 25 total spaces; van-accessible required",
                status="pass", severity="major", resolved=True, resolved_at=dt(72),
                finding="175 accessible spaces, 7 van-accessible — meets ADA requirements for 2,400-space garage."),
            # NFPA
            models.ComplianceItem(review_id=r1.id, code_standard="NFPA", code_section="NFPA 72",
                requirement="Fire alarm system: smoke detectors, pull stations, notification appliances",
                status="pass", severity="critical", resolved=True, resolved_at=dt(71),
                finding="Complete fire alarm coverage on sheets E-501 through E-510. Voice evacuation system provided."),
            models.ComplianceItem(review_id=r1.id, code_standard="NFPA", code_section="NFPA 13",
                requirement="NFPA 13 sprinkler design: hydraulic calculations, head spacing",
                status="needs_info", severity="critical", resolved=False,
                finding="Sprinkler shop drawings deferred — must be submitted within 30 days.",
                correction_required="Submit hydraulic calculations and shop drawings before rough inspection."),
            # ASHRAE
            models.ComplianceItem(review_id=r1.id, code_standard="ASHRAE", code_section="ASHRAE 90.1 5.4",
                requirement="Building envelope: wall/roof R-values per climate zone 5A",
                status="pass", severity="major", resolved=True, resolved_at=dt(72),
                finding="R-20 ci wall insulation, R-30 roof assembly confirmed on wall sections."),
            models.ComplianceItem(review_id=r1.id, code_standard="ASHRAE", code_section="ASHRAE 90.1 9.4",
                requirement="Lighting Power Density must not exceed Table 9.5.1 allowances",
                status="pass", severity="major", resolved=True, resolved_at=dt(71),
                finding="LPD = 0.82 W/sqft throughout — below 0.90 W/sqft office allowance. LED fixtures throughout."),
        ]

        # P2 — In-progress review — Harbor Residential — mix of needs_info/pass/fail
        p2_items = [
            # IBC
            models.ComplianceItem(review_id=r2.id, code_standard="IBC", code_section="IBC 1005.1",
                requirement="Means of egress width: minimum 144 inches for 480 occupants",
                status="needs_info", severity="critical",
                finding="Floor plans submitted but egress width dimensions not shown on A-101 corridor plans.",
                correction_required="Add egress width dimensions to all corridor plans per IBC §1005.1."),
            models.ComplianceItem(review_id=r2.id, code_standard="IBC", code_section="IBC 403",
                requirement="High-rise requirements: 8-story building exceeds 75-ft threshold",
                status="pass", severity="critical", resolved=True, resolved_at=dt(30),
                finding="Building height = 89 ft. Sprinkler system provided. High-rise provisions confirmed."),
            models.ComplianceItem(review_id=r2.id, code_standard="IBC", code_section="IBC 903.3",
                requirement="Automatic sprinkler system required for 120,000 sqft residential building",
                status="pass", severity="critical", resolved=True, resolved_at=dt(30),
                finding="NFPA 13R sprinkler system provided throughout all 8 floors."),
            models.ComplianceItem(review_id=r2.id, code_standard="IBC", code_section="IBC 1006.3",
                requirement="Minimum 2 exits required for 480 occupants",
                status="pass", severity="major", resolved=True, resolved_at=dt(28),
                finding="2 exit stairs at north and south ends of building confirmed."),
            models.ComplianceItem(review_id=r2.id, code_standard="IBC", code_section="IBC 1017.2",
                requirement="Maximum exit access travel distance: 350 ft (sprinkler allowance)",
                status="needs_info", severity="major",
                finding="Travel distance from Units 701-710 to exit stair not dimensioned on plans."),
            # ADA
            models.ComplianceItem(review_id=r2.id, code_standard="ADA", code_section="ADA 206.2",
                requirement="Accessible route from parking to all accessible spaces",
                status="pass", severity="major", resolved=True, resolved_at=dt(27),
                finding="Accessible route from street-level parking through main lobby elevator confirmed."),
            models.ComplianceItem(review_id=r2.id, code_standard="ADA", code_section="ADA 404.2.3",
                requirement="Accessible doors: minimum 32-inch clear width",
                status="fail", severity="critical",
                finding="Door schedule shows 30-inch clear width on 6 accessible units (201, 202, 301, 302, 401, 402).",
                correction_required="Revise door schedule and floor plans to show minimum 32-inch clear width at all accessible unit entries."),
            models.ComplianceItem(review_id=r2.id, code_standard="ADA", code_section="ADA 407",
                requirement="Elevator required: multi-story residential building",
                status="pass", severity="critical", resolved=True, resolved_at=dt(27),
                finding="Main elevator confirmed: 80x54 inch cab dimensions."),
            # NFPA
            models.ComplianceItem(review_id=r2.id, code_standard="NFPA", code_section="NFPA 72",
                requirement="Fire alarm: smoke detectors, pull stations, notification appliances",
                status="needs_info", severity="critical",
                finding="Fire alarm plans submitted for floors 1-4. Floors 5-8 smoke detector layout not provided.",
                correction_required="Submit fire alarm plans for floors 5 through 8 showing smoke detector spacing per NFPA 72."),
            models.ComplianceItem(review_id=r2.id, code_standard="NFPA", code_section="NFPA 101 7.9",
                requirement="Emergency lighting at 1.0 ft-candle along egress paths for 90 minutes",
                status="needs_info", severity="major",
                finding="Emergency lighting shown in corridors but not in stairwells on floors 5-8."),
            # ASHRAE — not applicable for residential, note it
            models.ComplianceItem(review_id=r2.id, code_standard="ASHRAE", code_section="ASHRAE 90.1",
                requirement="ASHRAE 90.1 applies to commercial buildings; residential governed by IECC/Title 24",
                status="needs_info", severity="minor",
                finding="California Title 24 energy compliance documentation must be submitted separately."),
        ]

        # P3 — Corrections required review — Medical Center — many critical failures
        p3_items = [
            # IBC — Critical failures
            models.ComplianceItem(review_id=r3.id, code_standard="IBC", code_section="IBC 407.4",
                requirement="Smoke compartment boundaries: max 22,500 sqft per compartment in I-2 occupancy",
                status="fail", severity="critical",
                finding="Floor plans 2-5 show open floor plates of 56,000 sqft. Smoke compartmentation walls completely absent.",
                correction_required="Add smoke compartment boundary walls to all floor plans. Maximum 22,500 sqft per compartment per IBC §407.4."),
            models.ComplianceItem(review_id=r3.id, code_standard="IBC", code_section="IBC 1005.1",
                requirement="Means of egress width: minimum 360 inches for 1,200 occupants",
                status="needs_info", severity="critical",
                finding="Egress width calculations not provided. Floor plans show corridors but no dimensions for egress capacity."),
            models.ComplianceItem(review_id=r3.id, code_standard="IBC", code_section="IBC 403",
                requirement="High-rise provisions: building exceeds 75 ft, sprinkler and smoke control required",
                status="pass", severity="critical", resolved=True, resolved_at=dt(45),
                finding="Sprinkler system provided. Building height = 68 ft — below 75-ft high-rise threshold."),
            models.ComplianceItem(review_id=r3.id, code_standard="IBC", code_section="IBC 903.3",
                requirement="Automatic sprinkler system required for 280,000 sqft institutional building",
                status="needs_info", severity="critical",
                finding="Sprinkler system indicated on plans but hydraulic calculations not submitted.",
                correction_required="Submit NFPA 13 hydraulic calculations and water supply test data."),
            models.ComplianceItem(review_id=r3.id, code_standard="IBC", code_section="IBC 1006.3",
                requirement="Minimum 4 exits required for 1,200 occupants",
                status="pass", severity="major", resolved=True, resolved_at=dt(44),
                finding="5 exit stairs provided on each floor — exceeds minimum."),
            # ADA — Major failures
            models.ComplianceItem(review_id=r3.id, code_standard="ADA", code_section="ADA 805.2",
                requirement="Patient room clear floor space: 60-inch clear beside bed sides for patient transfer",
                status="fail", severity="critical",
                finding="Patient room layouts show 42-inch clearance beside beds. ADA §805.2 requires 60-inch minimum.",
                correction_required="Revise all patient room layouts. Minimum 60-inch clear floor space required beside both sides of patient beds per ADA §805.2."),
            models.ComplianceItem(review_id=r3.id, code_standard="ADA", code_section="ADA 404.2.4",
                requirement="Door maneuvering clearances: 18-inch latch side on pull side",
                status="fail", severity="major",
                finding="Patient room entries show 12-inch latch side clearance. Minimum 18 inches required.",
                correction_required="Revise door maneuvering clearances at all patient room entries to minimum 18-inch latch side clearance."),
            models.ComplianceItem(review_id=r3.id, code_standard="ADA", code_section="ADA 603",
                requirement="Accessible restroom: 60-inch turning radius, grab bars, flush controls",
                status="fail", severity="major",
                finding="Emergency department accessible restroom shows 54-inch turning radius. Minimum 60-inch required.",
                correction_required="Revise accessible restroom layout in emergency department to provide 60-inch turning radius."),
            models.ComplianceItem(review_id=r3.id, code_standard="ADA", code_section="ADA 407",
                requirement="Elevator required: multi-story institutional building",
                status="pass", severity="critical", resolved=True, resolved_at=dt(44),
                finding="Medical-grade elevators provided: 96x60 inch cab — exceeds ADA minimum."),
            # NFPA — Critical failures
            models.ComplianceItem(review_id=r3.id, code_standard="NFPA", code_section="NFPA 72 Ch.23",
                requirement="Healthcare occupancy: NFPA 72 Chapter 23 hospital-grade fire alarm required",
                status="fail", severity="critical",
                finding="Plans show standard commercial NFPA 72 system. Healthcare occupancies require NFPA 72 Chapter 23 compliant system with hospital-grade devices.",
                correction_required="Replace all fire alarm specifications with NFPA 72 Chapter 23 compliant healthcare system. Resubmit all fire alarm plans."),
            models.ComplianceItem(review_id=r3.id, code_standard="NFPA", code_section="NFPA 72 §23.8",
                requirement="Mass notification system required for healthcare occupancy",
                status="fail", severity="critical",
                finding="No mass notification system shown on plans. NFPA 72 §23.8 requires mass notification capability.",
                correction_required="Add mass notification system to fire alarm plans per NFPA 72 §23.8."),
            models.ComplianceItem(review_id=r3.id, code_standard="NFPA", code_section="NFPA 101 7.9",
                requirement="Emergency lighting: 1.0 ft-candle along all egress paths",
                status="needs_info", severity="major",
                finding="Emergency lighting shown in main corridors but not in patient wing sub-corridors on floors 3-5."),
            # ASHRAE — Deficiencies
            models.ComplianceItem(review_id=r3.id, code_standard="ASHRAE", code_section="ASHRAE 90.1 6.4",
                requirement="HVAC equipment efficiency: schedules must show COP/EER compliance",
                status="fail", severity="major",
                finding="Mechanical schedule incomplete: 22 of 38 air handling units missing efficiency ratings.",
                correction_required="Provide complete mechanical equipment schedule with efficiency ratings for all 38 AHUs per ASHRAE 90.1 Table 6.8.1."),
            models.ComplianceItem(review_id=r3.id, code_standard="ASHRAE", code_section="ASHRAE 90.1 App G",
                requirement="Energy model required for buildings over 50,000 sqft using Appendix G",
                status="fail", severity="major",
                finding="Energy model not submitted. Building area 280,000 sqft requires Appendix G energy simulation.",
                correction_required="Submit full building energy model per ASHRAE 90.1 Appendix G. EnergyPlus or DOE-2 acceptable."),
            models.ComplianceItem(review_id=r3.id, code_standard="ASHRAE", code_section="ASHRAE 90.1 9.4",
                requirement="Lighting Power Density by space type per Table 9.5.1",
                status="needs_info", severity="major",
                finding="LPD calculations missing for clinical areas, operating rooms, and radiology department."),
        ]

        db.add_all(p1_items + p2_items + p3_items)
        await db.flush()

        # ── Drawings (for voice annotations to hang off) ──────────────────────────
        # Pick two arbitrary drawing sets that already exist and attach one PDF
        # drawing each. Voice annotations target those drawings.
        d1 = models.Drawing(
            drawing_set_id=p1_sets[0].id,
            sheet_number="A-101",
            sheet_title="Level 1 Floor Plan",
            discipline="architectural",
            filename="A-101_Level-1.pdf",
            file_size_kb=2048,
            scale='1/8" = 1\'-0"',
            ai_analyzed=True,
            ai_elements_detected=None,
            uploaded_at=dt(80),
        )
        d2 = models.Drawing(
            drawing_set_id=p2_sets[0].id,
            sheet_number="A-301",
            sheet_title="Building Section",
            discipline="architectural",
            filename="A-301_Section.pdf",
            file_size_kb=1536,
            scale='1/4" = 1\'-0"',
            ai_analyzed=False,
            uploaded_at=dt(40),
        )
        db.add_all([d1, d2])
        await db.flush()

        # ── Voice Annotations (Phase A — Whisper transcripts) ─────────────────────
        voice_annotations = [
            models.Annotation(
                drawing_id=d1.id, author_id=examiner1.id, annotation_type="voice",
                x_position=150.0, y_position=220.0, color="#FF5722",
                content="Need to verify the egress width on the main corridor — looks tight per IBC 1005.1",
                voice_file_url="blob://voice-annotations/p1-walkthrough-1.webm",
                voice_transcript="Need to verify the egress width on the main corridor — looks tight per IBC 1005.1",
                transcript_status="completed",
                created_at=dt(70),
            ),
            models.Annotation(
                drawing_id=d1.id, author_id=examiner1.id, annotation_type="voice",
                x_position=320.0, y_position=180.0, color="#FF5722",
                content="The accessible parking aisle by the lobby looks narrow — confirm 96-inch ADA van-accessible aisle.",
                voice_file_url="blob://voice-annotations/p1-walkthrough-2.webm",
                voice_transcript="The accessible parking aisle by the lobby looks narrow — confirm 96-inch ADA van-accessible aisle.",
                transcript_status="completed",
                created_at=dt(68),
            ),
            models.Annotation(
                drawing_id=d1.id, author_id=examiner1.id, annotation_type="voice",
                x_position=410.0, y_position=540.0, color="#FF5722",
                content="Fire alarm pull station spacing on this floor looks fine. NFPA 72 17.14 compliant.",
                voice_file_url="blob://voice-annotations/p1-walkthrough-3.webm",
                voice_transcript="Fire alarm pull station spacing on this floor looks fine. NFPA 72 17.14 compliant.",
                transcript_status="completed",
                created_at=dt(66),
            ),
            models.Annotation(
                drawing_id=d2.id, author_id=examiner2.id, annotation_type="voice",
                x_position=80.0, y_position=310.0, color="#FF5722",
                content="Door clear width on units 201 and 301 reads as 30 inches — that's a hard fail under ADA 404.2.3.",
                voice_file_url="blob://voice-annotations/p2-walkthrough-1.webm",
                voice_transcript="Door clear width on units 201 and 301 reads as 30 inches — that's a hard fail under ADA 404.2.3.",
                transcript_status="completed",
                created_at=dt(30),
            ),
            models.Annotation(
                drawing_id=d2.id, author_id=examiner2.id, annotation_type="voice",
                x_position=250.0, y_position=400.0, color="#FF5722",
                content="Sprinkler riser detail unclear — request shop drawings from contractor with hydraulic calcs.",
                voice_file_url="blob://voice-annotations/p2-walkthrough-2.webm",
                voice_transcript="Sprinkler riser detail unclear — request shop drawings from contractor with hydraulic calcs.",
                transcript_status="completed",
                created_at=dt(28),
            ),
        ]
        db.add_all(voice_annotations)
        await db.flush()

        # ── Permit Packages ───────────────────────────────────────────────────────
        # At least 3 packages tied to the approved P1 (the only "approved" project).
        pkg1 = models.PermitPackage(
            project_id=p1.id,
            package_type="building",
            status="issued",
            issued_at=dt(65),
            expires_at="2027-05-17",
            conditions="1. Hydraulic calculations for sprinkler system must be submitted within 30 days.\n2. Fire pump shop drawings required prior to rough inspection.\n3. Mechanical equipment cut sheets to be submitted before Certificate of Occupancy.",
            ai_generated_conditions="Building Permit BP-2026-10001 is issued subject to the following AI-generated conditions based on the compliance review:\n\n1. DEFERRED SUBMITTALS: Fire suppression hydraulic calculations (NFPA 13) must be submitted and approved prior to rough frame inspection.\n2. SPECIAL INSPECTIONS: Structural special inspection program per IBC §1705 is required for Type IA construction. Approved special inspector must be on site during concrete pours and structural steel erection.\n3. HIGH-RISE PROVISIONS: Emergency power system (IBC §403.4.8) commissioning documentation required prior to Certificate of Occupancy.\n4. ENERGY COMPLIANCE: Final ASHRAE 90.1 compliance documentation including commissioning report required for C of O.",
        )
        pkg2 = models.PermitPackage(
            project_id=p1.id,
            package_type="electrical",
            status="issued",
            issued_at=dt(60),
            expires_at="2027-05-17",
            conditions="1. Service entrance and panel grounding shall be inspected before drywall.\n2. Emergency lighting circuit segregation required per NFPA 70 700.10.",
            ai_generated_conditions="Electrical permit conditions auto-generated:\n1. Panel schedules must be available on site during rough electrical inspection.\n2. GFCI/AFCI per NEC 210.8 / 210.12 enforced at all required circuits.",
        )
        pkg3 = models.PermitPackage(
            project_id=p1.id,
            package_type="mechanical",
            status="issued",
            issued_at=dt(58),
            expires_at="2027-05-17",
            conditions="1. Duct leakage testing required for high-rise systems per IMC 603.10.\n2. Refrigerant line set pressure test results must be witnessed.",
            ai_generated_conditions="Mechanical permit conditions auto-generated:\n1. ASHRAE 90.1 efficiency tags must remain attached to all installed equipment until final inspection.\n2. Commissioning report required for HVAC controls prior to C of O.",
        )
        db.add_all([pkg1, pkg2, pkg3])
        await db.flush()

        await db.commit()
        print("Seed data inserted successfully")
        print(f"  Users: admin, 2 examiners")
        print(f"  Projects: 4 (Downtown Office Tower, Harbor Residential, Westside Medical Center, Transit Hub)")
        print(f"  Drawing sets: {len(all_sets)}")
        print(f"  Drawings (with voice annotations): 2")
        print(f"  Voice annotations: {len(voice_annotations)}")
        print(f"  Reviews: 3 (1 completed/approved, 1 in-progress, 1 completed/denied)")
        print(f"  Compliance items: {len(p1_items) + len(p2_items) + len(p3_items)}")
        print(f"  Permit packages: 3 (all on approved project)")
        print(f"\nLogin: examiner@drawmark.test / SecurePass123!")
        print(f"       admin@drawmark.ai / Admin123!")


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="DrawMark AI seed-data loader")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Drop all tables and recreate from scratch before seeding (DANGEROUS).",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = _parse_args()
    asyncio.run(seed(reset=args.reset))
