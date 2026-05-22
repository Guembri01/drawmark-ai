from __future__ import annotations
"""
Compliance Engine: runs real code checks for IBC, ADA, NFPA, and ASHRAE standards.
"""
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.models import BuildingProject


def run_ibc_checks(project: "BuildingProject") -> list[dict]:
    items = []

    # IBC 1005.1 - Means of egress width
    required_width = project.occupant_load * 0.3
    items.append({
        "code_standard": "IBC",
        "code_section": "IBC 1005.1",
        "requirement": f"Means of egress width: minimum {required_width:.0f} inches required for {project.occupant_load} occupants",
        "status": "needs_info",
        "severity": "critical",
        "finding": "Egress width must be verified on floor plans and egress diagrams.",
    })

    # IBC 403 - High-rise requirements (>4 stories)
    if project.stories > 4:
        sprinkler_status = "pass" if project.sprinklered else "fail"
        items.append({
            "code_standard": "IBC",
            "code_section": "IBC 403",
            "requirement": "High-rise requirements apply: automatic sprinkler system, smoke control, emergency power required",
            "status": sprinkler_status,
            "severity": "critical",
            "finding": "Building exceeds 4 stories. High-rise provisions of IBC Section 403 are triggered."
                       + ("" if project.sprinklered else " Sprinkler system NOT indicated on plans."),
            "correction_required": None if project.sprinklered else "Provide automatic fire sprinkler system per IBC 403.3.",
        })

    # IBC 903.3 - Automatic sprinkler systems by occupancy/area
    if project.total_area_sqft > 5000 and not project.sprinklered:
        items.append({
            "code_standard": "IBC",
            "code_section": "IBC 903.3",
            "requirement": f"Automatic sprinkler system required for {project.building_type} building over 5,000 sqft",
            "status": "fail",
            "severity": "critical",
            "finding": f"Building area {project.total_area_sqft:,.0f} sqft exceeds 5,000 sqft threshold and sprinkler system is not provided.",
            "correction_required": "Install NFPA 13 automatic fire sprinkler system throughout the building.",
        })
    elif project.total_area_sqft > 5000 and project.sprinklered:
        items.append({
            "code_standard": "IBC",
            "code_section": "IBC 903.3",
            "requirement": f"Automatic sprinkler system required for {project.building_type} building over 5,000 sqft",
            "status": "pass",
            "severity": "critical",
            "finding": "Sprinkler system indicated on plans. Verify shop drawings submitted separately.",
        })

    # IBC 1006.3 - Number of exits required
    min_exits = 1
    if project.occupant_load > 49:
        min_exits = 2
    if project.occupant_load > 499:
        min_exits = 3
    if project.occupant_load > 999:
        min_exits = 4
    items.append({
        "code_standard": "IBC",
        "code_section": "IBC 1006.3",
        "requirement": f"Minimum {min_exits} exits required for occupant load of {project.occupant_load}",
        "status": "needs_info",
        "severity": "major",
        "finding": f"Verify that {min_exits} or more exits are shown on the floor plans.",
    })

    # IBC 1017 - Exit access travel distance
    travel_distance_limits = {
        "A": 200, "B": 250, "E": 200, "F1": 200, "F2": 300,
        "H": 75, "I1": 200, "I2": 200, "M": 250, "R1": 250, "R2": 250, "R3": 300, "S1": 250
    }
    occ_key = project.occupancy_class[:2] if len(project.occupancy_class) >= 2 else project.occupancy_class[0]
    limit = travel_distance_limits.get(occ_key, 200)
    if project.sprinklered and limit < 300:
        limit = min(limit + 100, 400)  # Sprinkler allowance per IBC 1017.2
    items.append({
        "code_standard": "IBC",
        "code_section": "IBC 1017.2",
        "requirement": f"Maximum exit access travel distance: {limit} ft for occupancy {project.occupancy_class}" +
                       (" (sprinkler allowance applied)" if project.sprinklered else ""),
        "status": "needs_info",
        "severity": "major",
        "finding": "Verify travel distance from most remote point to exit on floor plans.",
    })

    # IBC 1008 - Corridor widths
    corridor_min = 44 if project.occupant_load <= 50 else 60
    items.append({
        "code_standard": "IBC",
        "code_section": "IBC 1020.2",
        "requirement": f"Corridor minimum width: {corridor_min} inches required",
        "status": "needs_info",
        "severity": "major",
        "finding": "Verify all corridor widths on floor plans meet minimum clear width requirements.",
    })

    # IBC Table 601 - Fire resistance of structural components by construction type
    type_ia_ib = project.construction_type in ["IA", "IB"]
    items.append({
        "code_standard": "IBC",
        "code_section": "IBC Table 601",
        "requirement": f"Structural fire resistance rating for Construction Type {project.construction_type}",
        "status": "pass" if type_ia_ib else "needs_info",
        "severity": "major",
        "finding": f"Construction Type {project.construction_type} structural elements fire rating must be verified on structural drawings.",
    })

    return items


def run_ada_checks(project: "BuildingProject") -> list[dict]:
    items = []

    # ADA 206.2 - Accessible routes
    items.append({
        "code_standard": "ADA",
        "code_section": "ADA 206.2",
        "requirement": "At least one accessible route required from site arrival points to each accessible space",
        "status": "needs_info",
        "severity": "major",
        "finding": "Verify site plan shows accessible route from parking/public way to all accessible building entrances.",
    })

    # ADA 404.2.3 - Door clear width
    items.append({
        "code_standard": "ADA",
        "code_section": "ADA 404.2.3",
        "requirement": "Accessible doors: minimum 32-inch clear width required (36-inch preferred), verify on floor plans",
        "status": "needs_info",
        "severity": "major",
        "finding": "Door schedule must show clear opening width for all accessible doors.",
    })

    # ADA 404.2.4 - Door maneuvering clearances
    items.append({
        "code_standard": "ADA",
        "code_section": "ADA 404.2.4",
        "requirement": "Door maneuvering clearances: 18-inch latch side clearance on pull side of accessible doors",
        "status": "needs_info",
        "severity": "major",
        "finding": "Verify floor plans show door hardware side clearances at accessible doors.",
    })

    # ADA 502 - Parking spaces
    if project.building_type in ["commercial", "institutional", "assembly", "mixed_use"]:
        # Required accessible parking: 1 per 25 regular spaces (Van: 1 per 6 accessible)
        items.append({
            "code_standard": "ADA",
            "code_section": "ADA 502",
            "requirement": "Accessible parking spaces required: 1 per 25 total spaces; van-accessible spaces required",
            "status": "needs_info",
            "severity": "major",
            "finding": "Site plan must show accessible parking count, van-accessible spaces, access aisles (8-ft standard, 5-ft van).",
        })

    # ADA 604 - Water closets (toilet rooms)
    if project.building_type in ["commercial", "institutional", "assembly", "mixed_use", "industrial"]:
        items.append({
            "code_standard": "ADA",
            "code_section": "ADA 604",
            "requirement": "At least one accessible toilet room required: proper clearances, grab bars, flush controls",
            "status": "needs_info",
            "severity": "major",
            "finding": "Restroom plans must show 60-inch turning radius, side/rear grab bars, and toilet at 17-19 inches AFF.",
        })

    # ADA 407 - Elevators (>1 story, non-residential)
    if project.stories > 1 and project.building_type != "residential":
        items.append({
            "code_standard": "ADA",
            "code_section": "ADA 407",
            "requirement": "Elevator or accessible vertical access required for multi-story non-residential building",
            "status": "needs_info",
            "severity": "critical",
            "finding": f"Building has {project.stories} stories. Elevator or platform lift must be shown on plans.",
            "correction_required": "Provide elevator or LULA lift with cab dimensions per ADA 407.4.",
        })

    # ADA 308 - Reach ranges (shelving, controls)
    items.append({
        "code_standard": "ADA",
        "code_section": "ADA 308",
        "requirement": "Accessible reach ranges: controls/outlets must be 15-48 inches AFF for forward reach, 9-54 inches for side reach",
        "status": "needs_info",
        "severity": "minor",
        "finding": "Electrical plans must show outlet/switch heights. Architectural plans must show counter heights.",
    })

    # ADA 505 - Handrails
    if project.stories > 1:
        items.append({
            "code_standard": "ADA",
            "code_section": "ADA 505",
            "requirement": "Handrails required on both sides of stairs: 34-38 inches high, 12-inch horizontal extensions",
            "status": "needs_info",
            "severity": "major",
            "finding": "Stair sections must show handrail heights, extensions, and graspable profile.",
        })

    return items


def run_nfpa_checks(project: "BuildingProject") -> list[dict]:
    items = []

    # NFPA 72 - Fire alarm system
    items.append({
        "code_standard": "NFPA",
        "code_section": "NFPA 72",
        "requirement": "Fire alarm system design required: smoke detectors, pull stations, notification appliances, FACP",
        "status": "needs_info",
        "severity": "critical",
        "finding": "Fire alarm plans must show detector spacing (per NFPA 72 Table 17.6.3.1), pull station locations at all exits, and horn/strobe coverage.",
    })

    # NFPA 101 7.2 - Exit requirements and travel
    min_exits = max(2, project.occupant_load // 500 + 2)
    items.append({
        "code_standard": "NFPA",
        "code_section": "NFPA 101 7.2",
        "requirement": f"Exit capacity: {project.occupant_load} occupants require minimum {min_exits} exits per Life Safety Code",
        "status": "needs_info",
        "severity": "critical",
        "finding": f"Life Safety Code requires {min_exits} exits for {project.occupant_load} occupants. Verify exit locations and discharge paths.",
    })

    # NFPA 13 - Sprinkler system (if required)
    if project.sprinklered:
        items.append({
            "code_standard": "NFPA",
            "code_section": "NFPA 13",
            "requirement": "Automatic fire sprinkler system: NFPA 13 design, hydraulic calculations, head spacing",
            "status": "needs_info",
            "severity": "critical",
            "finding": "Sprinkler drawings must show head spacing, hazard classification, hydraulic design area, and water supply data.",
        })
    else:
        items.append({
            "code_standard": "NFPA",
            "code_section": "NFPA 13",
            "requirement": "Confirm sprinkler system is not required or provide justification for omission",
            "status": "needs_info",
            "severity": "major",
            "finding": "Plans do not indicate a sprinkler system. Verify exemption criteria are met for occupancy and area.",
        })

    # NFPA 101 7.1.10 - Emergency lighting
    items.append({
        "code_standard": "NFPA",
        "code_section": "NFPA 101 7.9",
        "requirement": "Emergency lighting required: 1.0 ft-candle minimum at floor level along egress paths for 90 minutes",
        "status": "needs_info",
        "severity": "major",
        "finding": "Electrical plans must show emergency lighting fixtures along all egress paths, exit stairways, and discharge areas.",
    })

    # NFPA 101 7.10 - Exit signs
    items.append({
        "code_standard": "NFPA",
        "code_section": "NFPA 101 7.10",
        "requirement": "Illuminated exit signs required at all exits and along egress paths where direction to exit is not obvious",
        "status": "needs_info",
        "severity": "major",
        "finding": "Plans must show LED/self-luminous exit sign locations. Verify no point is more than 100 ft from an exit sign.",
    })

    # NFPA 80 - Fire doors
    items.append({
        "code_standard": "NFPA",
        "code_section": "NFPA 80",
        "requirement": "Fire-rated doors required at fire barriers, smoke compartment boundaries, and exit enclosures",
        "status": "needs_info",
        "severity": "major",
        "finding": "Door schedule must list fire rating labels for rated assembly doors. Hardware must be listed for fire door use.",
    })

    return items


def run_ashrae_checks(project: "BuildingProject") -> list[dict]:
    items = []

    if project.building_type not in ["commercial", "industrial", "institutional", "mixed_use", "assembly"]:
        items.append({
            "code_standard": "ASHRAE",
            "code_section": "ASHRAE 90.1",
            "requirement": "ASHRAE 90.1 applies to commercial and institutional buildings; residential covered by IECC",
            "status": "not_applicable",
            "severity": "advisory",
            "finding": f"Building type '{project.building_type}' is primarily residential; energy compliance governed by IECC rather than ASHRAE 90.1.",
        })
        return items

    # ASHRAE 90.1 - Building envelope
    items.append({
        "code_standard": "ASHRAE",
        "code_section": "ASHRAE 90.1 5.4",
        "requirement": "Building envelope thermal requirements: wall/roof insulation R-values must meet climate zone requirements",
        "status": "needs_info",
        "severity": "major",
        "finding": "Wall sections and roof plan must show insulation type and R-value. Verify compliance with Table 5.5 for applicable climate zone.",
    })

    # ASHRAE 90.1 - Glazing/fenestration
    glazing_limit = 40  # percent, simplified; climate dependent
    items.append({
        "code_standard": "ASHRAE",
        "code_section": "ASHRAE 90.1 5.4.2",
        "requirement": f"Maximum vertical fenestration: {glazing_limit}% of gross wall area; SHGC and U-factor compliance required",
        "status": "needs_info",
        "severity": "major",
        "finding": "Exterior elevations must calculate window-to-wall ratio. Window schedule must list U-factor and SHGC per NFRC ratings.",
    })

    # ASHRAE 90.1 6.4 - HVAC efficiency
    items.append({
        "code_standard": "ASHRAE",
        "code_section": "ASHRAE 90.1 6.4",
        "requirement": "HVAC system efficiency: equipment schedules must show minimum COP/EER/SEER compliance",
        "status": "needs_info",
        "severity": "major",
        "finding": "Mechanical schedule must list equipment efficiencies. Verify against ASHRAE 90.1 Tables 6.8.1A-K for equipment type and capacity.",
    })

    # ASHRAE 90.1 6.4.3 - Economizers (commercial buildings over threshold)
    if project.total_area_sqft > 10000:
        items.append({
            "code_standard": "ASHRAE",
            "code_section": "ASHRAE 90.1 6.5.1",
            "requirement": "Air-side or water-side economizer required for systems over 54,000 BTU/hr cooling capacity",
            "status": "needs_info",
            "severity": "major",
            "finding": f"Building area {project.total_area_sqft:,.0f} sqft likely requires economizer provisions. Mechanical plans must indicate economizer controls.",
        })

    # ASHRAE 90.1 9 - Lighting power density
    items.append({
        "code_standard": "ASHRAE",
        "code_section": "ASHRAE 90.1 9.4",
        "requirement": "Lighting Power Density (LPD) must not exceed Table 9.5.1 allowed values by space type",
        "status": "needs_info",
        "severity": "major",
        "finding": "Electrical/lighting plans must include LPD calculations by space. Automated lighting controls required per Section 9.4.1.",
    })

    # ASHRAE 90.1 7 - Water heating
    items.append({
        "code_standard": "ASHRAE",
        "code_section": "ASHRAE 90.1 7.4",
        "requirement": "Service water heating efficiency: equipment must meet minimum Energy Factor or thermal efficiency",
        "status": "needs_info",
        "severity": "minor",
        "finding": "Plumbing plans must show water heater type, capacity, and efficiency rating per ASHRAE 90.1 Table 7.8.",
    })

    return items


def run_all_checks(project: "BuildingProject") -> list[dict]:
    """Run all applicable compliance checks and return combined list."""
    items = []
    items.extend(run_ibc_checks(project))
    items.extend(run_ada_checks(project))
    items.extend(run_nfpa_checks(project))
    items.extend(run_ashrae_checks(project))
    return items
