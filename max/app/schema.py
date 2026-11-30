"""JSON schema for a Max review. Enforced with structured outputs so the approval workflow can rely on it."""

CONTROL_LEVELS = ["none", "elimination", "substitution", "isolation", "engineering", "administrative", "ppe"]
PRIORITIES = ["critical", "high", "medium", "low"]
GAP_CATEGORIES = [
    "legislative_compliance", "hazard_not_identified", "inadequate_control", "control_hierarchy",
    "missing_information", "consultation", "competency_training", "supervision_monitoring",
    "emergency_preparedness", "review_and_records", "psychosocial", "document_quality",
]
RATINGS = ["adequate", "needs_improvement", "significant_gaps", "critical_gaps", "not_assessed"]


def _obj(props: dict) -> dict:
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


_str = {"type": "string"}
_strs = {"type": "array", "items": _str}

REFERENCE = _obj({
    "instrument": _str,
    "provision": _str,
    "jurisdiction": _str,
    "verify": {"type": "boolean"},
})

RECOMMENDATION = _obj({
    "ref": _str,
    "title": _str,
    "priority": {"type": "string", "enum": PRIORITIES},
    "gap_category": {"type": "string", "enum": GAP_CATEGORIES},
    "finding": _str,
    "evidence": _str,
    "current_control_level": {"type": "string", "enum": CONTROL_LEVELS},
    "recommended_control_level": {"type": "string", "enum": CONTROL_LEVELS},
    "recommendation": _str,
    "hierarchy_options": {"type": "array", "items": _obj({
        "level": {"type": "string", "enum": CONTROL_LEVELS[1:]},
        "option": _str,
        "practicability_note": _str,
    })},
    "worker_explanation": _str,
    "references": {"type": "array", "items": REFERENCE},
})

REVIEW_SCHEMA = _obj({
    "in_scope": {"type": "boolean"},
    "scope_note": _str,
    "document_title": _str,
    "document_type_detected": _str,
    "work_activity": _str,
    "jurisdiction_applied": _str,
    "overall_rating": {"type": "string", "enum": RATINGS},
    "executive_summary": _str,
    "high_risk_activities": _strs,
    "applicable_requirements": {"type": "array", "items": _obj({
        "instrument": _str, "provision": _str, "why_applicable": _str,
    })},
    "strengths": _strs,
    "recommendations": {"type": "array", "items": RECOMMENDATION},
    "photo_observations": _strs,
    "questions_for_the_crew": _strs,
    "legislative_updates_flagged": _strs,
    "limitations": _strs,
})
