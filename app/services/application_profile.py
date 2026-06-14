"""Application Profile Loader — loads deterministic form answers from JSON.

Usage:
    from app.services.application_profile import get_profile, get_answer
    profile = get_profile()
    answer = get_answer("notice period", category="C_notice_period")
"""

import json
import re
from pathlib import Path
from typing import Dict, Any, Optional, List
from app.utils.logger import log

_PROFILE: Optional[Dict[str, Any]] = None
_PROFILE_PATH = Path(__file__).resolve().parent.parent.parent / "config" / "application_profile.json"


def _load_profile() -> Dict[str, Any]:
    """Load application_profile.json from disk."""
    global _PROFILE
    if _PROFILE is not None:
        return _PROFILE

    if not _PROFILE_PATH.exists():
        log.warning(f"[PROFILE] Profile not found at {_PROFILE_PATH}, using defaults")
        _PROFILE = _default_profile()
        return _PROFILE

    try:
        text = _PROFILE_PATH.read_text(encoding="utf-8")
        # Strip comments (lines starting with // or /* */ blocks for JSON5-like support)
        lines = []
        in_block = False
        for line in text.split("\n"):
            stripped = line.strip()
            if stripped.startswith("/*"):
                in_block = True
            if in_block:
                if "*/" in stripped:
                    in_block = False
                continue
            if stripped.startswith("//"):
                continue
            lines.append(line)
        clean_text = "\n".join(lines)
        _PROFILE = json.loads(clean_text)
        log.info(f"[PROFILE] Loaded profile from {_PROFILE_PATH}")
    except Exception as exc:
        log.error(f"[PROFILE] Failed to load profile: {exc}")
        _PROFILE = _default_profile()

    return _PROFILE


def _default_profile() -> Dict[str, Any]:
    """Return minimal defaults if JSON is missing."""
    return {
        "total_experience_years": 1.0,
        "notice_period_days": 30,
        "joining_preference": "Immediate",
        "work_authorization": "Yes",
        "relocation": "Yes",
        "remote_work": "Yes",
        "sponsorship_required": "No",
        "available_for_interview": "Yes",
        "willing_to_travel": "Yes",
        "skills": [],
        "skill_experience": {},
        "_category_rules": {},
    }


def get_profile() -> Dict[str, Any]:
    """Return the full profile dict."""
    return _load_profile()


def get_value(key: str, default: Any = "") -> Any:
    """Get a top-level value from the profile."""
    return _load_profile().get(key, default)


def get_skill_experience(skill: str) -> Optional[float]:
    """Look up years for a specific skill (case-insensitive)."""
    profile = _load_profile()
    mapping = profile.get("skill_experience", {})
    skill_lower = skill.lower().strip()
    return mapping.get(skill_lower, profile.get("total_experience_years", 1.0))


def get_category_rules() -> Dict[str, Any]:
    """Return the category rules dict."""
    return _load_profile().get("_category_rules", {})


def _normalize(text: str) -> str:
    """Lowercase and clean text for matching."""
    return re.sub(r"[^a-z0-9\s]", "", text.lower())


def classify_question(question_text: str) -> Dict[str, Any]:
    """Classify a question into category A-E.

    Returns {"category": str, "matched_keyword": str, "confidence": str}
    """
    rules = get_category_rules()
    normalized = _normalize(question_text)

    # Check each category in order
    for cat_key in ["A_experience", "B_yes_no", "C_notice_period", "D_salary", "E_links"]:
        rule = rules.get(cat_key, {})
        patterns = rule.get("patterns", [])
        for pattern in patterns:
            pattern_norm = _normalize(pattern)
            if pattern_norm in normalized:
                return {
                    "category": cat_key,
                    "matched_keyword": pattern,
                    "confidence": "high" if len(pattern_norm.split()) >= 2 else "medium",
                }

    # Fallback: check for any skill keyword in the question
    skills = get_profile().get("skills", [])
    for skill in skills:
        skill_norm = _normalize(skill)
        if skill_norm in normalized:
            return {
                "category": "A_experience",
                "matched_keyword": skill,
                "confidence": "medium",
            }

    return {"category": "UNKNOWN", "matched_keyword": "", "confidence": "none"}


def get_answer(question_text: str, category: Optional[str] = None) -> Dict[str, Any]:
    """Generate a deterministic answer for a question.

    Returns {"answer": str, "category": str, "source": str, "resolved": bool}
    """
    profile = _load_profile()
    rules = get_category_rules()

    # Auto-classify if category not provided
    if not category:
        classification = classify_question(question_text)
        category = classification["category"]

    result = {
        "answer": "",
        "category": category,
        "source": "",
        "resolved": False,
    }

    if category == "A_experience":
        # Try to extract specific skill from question
        rule = rules.get("A_experience", {})
        skill_patterns = rule.get("skill_patterns", [])
        normalized = _normalize(question_text)

        matched_skill = None
        for sp in skill_patterns:
            sp_norm = _normalize(sp)
            if sp_norm in normalized:
                matched_skill = sp
                break

        if matched_skill:
            years = get_skill_experience(matched_skill)
            result["answer"] = str(years)
            result["source"] = f"skill_experience[{matched_skill}]"
        else:
            years = profile.get("total_experience_years", 1.0)
            result["answer"] = str(years)
            result["source"] = "total_experience_years (fallback)"
        result["resolved"] = True

    elif category == "B_yes_no":
        rule = rules.get("B_yes_no", {})
        mapping = rule.get("map", {})
        normalized = _normalize(question_text)

        matched = False
        for keyword, profile_key in mapping.items():
            if _normalize(keyword) in normalized:
                value = profile.get(profile_key, rule.get("default", "Yes"))
                result["answer"] = value
                result["source"] = f"profile[{profile_key}]"
                matched = True
                break

        if not matched:
            result["answer"] = rule.get("default", "Yes")
            result["source"] = "default (Yes)"
        result["resolved"] = True

    elif category == "C_notice_period":
        days = profile.get("notice_period_days", 30)
        joining = profile.get("joining_preference", "Immediate")
        # Some forms ask for days, some ask for text like "Immediate"
        if "day" in _normalize(question_text):
            result["answer"] = str(days)
            result["source"] = "notice_period_days"
        else:
            result["answer"] = joining
            result["source"] = "joining_preference"
        result["resolved"] = True

    elif category == "D_salary":
        rule = rules.get("D_salary", {})
        mapping = rule.get("map", {})
        normalized = _normalize(question_text)

        matched = False
        for keyword, profile_key in mapping.items():
            if _normalize(keyword) in normalized:
                value = profile.get(profile_key, "")
                result["answer"] = str(value) if value else ""
                result["source"] = f"profile[{profile_key}]"
                matched = True
                break

        if not matched:
            # Default to expected CTC
            value = profile.get("expected_ctc", "")
            result["answer"] = str(value) if value else ""
            result["source"] = "profile[expected_ctc] (fallback)"
        result["resolved"] = bool(result["answer"])

    elif category == "E_links":
        rule = rules.get("E_links", {})
        mapping = rule.get("map", {})
        normalized = _normalize(question_text)

        for keyword, profile_key in mapping.items():
            if _normalize(keyword) in normalized:
                value = profile.get(profile_key, "")
                result["answer"] = value
                result["source"] = f"profile[{profile_key}]"
                result["resolved"] = bool(value)
                break

    return result
