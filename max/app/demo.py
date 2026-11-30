"""Sample output for demo mode (MAX_DEMO_MODE=1). Clearly labelled; never used when Claude is configured."""

DEMO_BANNER = "DEMO MODE - sample review, not an assessment of the uploaded file."


def sample_review(meta: dict, files: list[dict]) -> dict:
    return {
        "in_scope": True,
        "scope_note": DEMO_BANNER,
        "document_title": "SWMS - Replace damaged roof sheets, single-storey warehouse",
        "document_type_detected": "Safe Work Method Statement (SWMS)",
        "work_activity": "Removing and replacing corrugated roof sheets on a single-storey warehouse (roof height approx. 4.5 m) using an EWP for access.",
        "jurisdiction_applied": meta.get("jurisdiction", "SA"),
        "overall_rating": "significant_gaps",
        "executive_summary": (
            "The SWMS identifies the work as high risk construction work and covers basic PPE and housekeeping, "
            "but relies on harnesses and 'take care near edges' as the main fall controls. Edge protection, "
            "brittle/fragile roofing (skylights), EWP rescue and the interface with forklift traffic below are not "
            "addressed. Three critical gaps should be closed before work starts."
        ),
        "high_risk_activities": [
            "Work where there is a risk of a person falling more than 2 m (r 291)",
            "Work in an area where there is movement of powered mobile plant (r 291)",
        ],
        "applicable_requirements": [
            {"instrument": "Work Health and Safety Regulations 2012 (SA)", "provision": "rr 299-303", "why_applicable": "SWMS required for high risk construction work."},
            {"instrument": "Work Health and Safety Regulations 2012 (SA)", "provision": "Part 4.4 (rr 78-80)", "why_applicable": "Managing risk of falls, including emergency and rescue procedures."},
            {"instrument": "Code of Practice: Managing the risk of falls at workplaces (SA approved)", "provision": "Whole code", "why_applicable": "Practical guidance on edge protection, fragile roofs and fall arrest."},
            {"instrument": "Model Code of Practice: Elevating work platforms (January 2026)", "provision": "Whole code", "why_applicable": "New guidance on EWP entrapment and rescue - check SA adoption status."},
        ],
        "strengths": [
            "High risk construction work categories are named at the top of the SWMS.",
            "Crew sign-on sheet is included and dated.",
            "EWP operator licence requirement is stated.",
        ],
        "recommendations": [
            {
                "ref": "R1",
                "title": "Install edge protection and cover or guard skylights before roof access",
                "priority": "critical",
                "gap_category": "control_hierarchy",
                "finding": "Fall controls rely on harnesses and instruction only. Skylights and fragile sheeting are not identified.",
                "evidence": "Step 4: 'Workers to wear harness and take care near roof edges.'",
                "current_control_level": "ppe",
                "recommended_control_level": "isolation",
                "recommendation": "Before anyone accesses the roof, install compliant temporary edge protection on all open edges in the work area, and fit mesh or covers to every skylight and fragile sheet within the work zone. Use harnesses only as a supplementary control where edge protection cannot be installed.",
                "hierarchy_options": [
                    {"level": "elimination", "option": "Replace sheets from below using the EWP without stepping onto the roof.", "practicability_note": "Partly practicable - possible for sheets near the edge; not for central sheets."},
                    {"level": "isolation", "option": "Temporary edge protection on open edges; skylight mesh/covers.", "practicability_note": "Reasonably practicable - single-storey, standard hire equipment."},
                    {"level": "engineering", "option": "Install a static line or anchor system rated for fall arrest.", "practicability_note": "Practicable as a back-up where edge protection gaps exist."},
                    {"level": "administrative", "option": "Mark out and brief on fragile areas; permit to access roof.", "practicability_note": "Supports higher controls; not sufficient alone."},
                    {"level": "ppe", "option": "Full-body harness and lanyard attached to rated anchor.", "practicability_note": "Supplementary only; requires rescue plan (see R2)."},
                ],
                "worker_explanation": "Falls through skylights and off roof edges kill workers in Australia every year. A rail or cover stops the fall happening at all, which is far safer than relying on a harness to catch you.",
                "references": [
                    {"instrument": "Work Health and Safety Regulations 2012 (SA)", "provision": "r 78, r 79", "jurisdiction": "SA", "verify": False},
                    {"instrument": "Work Health and Safety Regulations 2012 (SA)", "provision": "r 36", "jurisdiction": "SA", "verify": False},
                ],
            },
            {
                "ref": "R2",
                "title": "Add an EWP and fall-arrest rescue plan",
                "priority": "critical",
                "gap_category": "emergency_preparedness",
                "finding": "No emergency or rescue procedure for a worker suspended in a harness or trapped in the EWP basket.",
                "evidence": "Not addressed in the document.",
                "current_control_level": "none",
                "recommended_control_level": "administrative",
                "recommendation": "Add a written rescue procedure covering suspended-worker rescue and EWP ground-control lowering, nominate a trained ground person who stays at the base controls during EWP use, and run a rescue drill before work starts.",
                "hierarchy_options": [
                    {"level": "engineering", "option": "Use an EWP fitted with secondary guarding / anti-entrapment device.", "practicability_note": "Reasonably practicable - available from most hire companies."},
                    {"level": "administrative", "option": "Rescue procedure, trained ground person, drill.", "practicability_note": "Required under r 80 where fall arrest is used."},
                ],
                "worker_explanation": "If someone falls into a harness or gets pinned in the basket, every minute matters. Knowing exactly who brings them down, and how, has to be sorted before you go up.",
                "references": [
                    {"instrument": "Work Health and Safety Regulations 2012 (SA)", "provision": "r 80", "jurisdiction": "SA", "verify": False},
                    {"instrument": "Model Code of Practice: Elevating work platforms", "provision": "Emergency and rescue", "jurisdiction": "Model", "verify": True},
                ],
            },
            {
                "ref": "R3",
                "title": "Exclusion zone below the roof work and separation from forklift traffic",
                "priority": "critical",
                "gap_category": "hazard_not_identified",
                "finding": "Falling objects and the warehouse forklift route under the work area are not identified.",
                "evidence": "Site description mentions 'warehouse operating as normal'; no controls listed.",
                "current_control_level": "none",
                "recommended_control_level": "isolation",
                "recommendation": "Agree with the warehouse PCBU to close the aisle below the work area, set up a barricaded exclusion zone with signage, and document the consultation and coordination arrangements in the SWMS.",
                "hierarchy_options": [
                    {"level": "elimination", "option": "Schedule the work outside warehouse operating hours.", "practicability_note": "Check with client - may be practicable on a weekend."},
                    {"level": "isolation", "option": "Physical barricades and closed aisle under the work zone.", "practicability_note": "Reasonably practicable."},
                    {"level": "administrative", "option": "Spotter and radio contact with warehouse supervisor.", "practicability_note": "Supplementary."},
                ],
                "worker_explanation": "Dropped tools or sheets can kill someone below, and a forklift can hit the EWP. Closing off the area keeps people and plant away from the job.",
                "references": [
                    {"instrument": "Work Health and Safety Act 2012 (SA)", "provision": "s 46", "jurisdiction": "SA", "verify": False},
                    {"instrument": "Work Health and Safety Regulations 2012 (SA)", "provision": "rr 54-55", "jurisdiction": "SA", "verify": False},
                ],
            },
            {
                "ref": "R4",
                "title": "Heat and UV exposure controls for roof work",
                "priority": "medium",
                "gap_category": "hazard_not_identified",
                "finding": "Work is planned for summer on a metal roof; heat stress is not addressed.",
                "evidence": "Not addressed in the document.",
                "current_control_level": "none",
                "recommended_control_level": "administrative",
                "recommendation": "Schedule roof work for early morning, set a forecast temperature trigger to stop roof work, provide shade and cool water at ground level, and include heat-illness signs in the pre-start.",
                "hierarchy_options": [
                    {"level": "administrative", "option": "Work scheduling, rest breaks, temperature trigger.", "practicability_note": "Reasonably practicable."},
                    {"level": "ppe", "option": "Sun-protective clothing, broad-brim hard hat attachment, sunscreen.", "practicability_note": "Supplementary."},
                ],
                "worker_explanation": "Metal roofs get extremely hot, and heat stress makes you dizzy and slow - dangerous at height.",
                "references": [
                    {"instrument": "Code of Practice: Managing the work environment and facilities", "provision": "Heat", "jurisdiction": "SA", "verify": True},
                ],
            },
            {
                "ref": "R5",
                "title": "Document control and review triggers",
                "priority": "low",
                "gap_category": "review_and_records",
                "finding": "No version number, review date or statement that work stops if the SWMS is not followed.",
                "evidence": "Header and footer of the SWMS.",
                "current_control_level": "administrative",
                "recommended_control_level": "administrative",
                "recommendation": "Add version control, a review date, review triggers (change of method, incident, new hazard) and a statement that work must stop if it cannot be done as described.",
                "hierarchy_options": [
                    {"level": "administrative", "option": "Update the SWMS template.", "practicability_note": "Simple to implement."},
                ],
                "worker_explanation": "Everyone needs to know they are using the latest version, and that it is OK to stop if the job changes.",
                "references": [
                    {"instrument": "Work Health and Safety Regulations 2012 (SA)", "provision": "rr 300, 302", "jurisdiction": "SA", "verify": False},
                ],
            },
        ],
        "photo_observations": [f"{f['original_name']}: (demo) photo received - in live mode Max describes visible hazards here." for f in files if f["kind"] == "photo"],
        "questions_for_the_crew": [
            "Which sheets can be reached from the EWP without stepping onto the roof?",
            "Has the warehouse agreed to close the aisle during the work?",
        ],
        "legislative_updates_flagged": [
            "Model Code of Practice: Elevating work platforms published January 2026 - check SA adoption.",
            "Safe Work Australia updated 15 model Codes on 12 November 2026 ahead of workplace exposure limits starting 1 December 2026.",
        ],
        "limitations": [DEMO_BANNER, "Max has not inspected the site. Verify all references against the authorised legislation."],
    }


def sample_chat(question: str, attachment: dict | None) -> str:
    extra = f" I can see you attached {attachment['original_name']}; in live mode I would review it against this job." if attachment else ""
    return (
        "(Demo mode) Good question. In short: always start at the top of the hierarchy - can the hazard be removed "
        "altogether? If not, look for something that physically separates people from it (like edge protection) "
        "before relying on procedures or PPE. Your supervisor makes the final call on each recommendation, so raise "
        "anything that doesn't suit the job with them." + extra
    )
