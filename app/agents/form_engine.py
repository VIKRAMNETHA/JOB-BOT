"""Form Engine — detects form fields, maps them to profile data, and fills them automatically.

Platform-agnostic: works on any HTML form (LinkedIn, Greenhouse, Lever, Workday, etc.).
Uses label matching, placeholder heuristics, and aria-labels to map fields.
"""

from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
from app.utils.logger import log


# ── Field mapping heuristics ────────────────────────────────────────────────

FIELD_KEYWORDS: Dict[str, List[str]] = {
    "first_name": [
        "first name", "firstname", "fname", "given name", "given-name",
        "first_name", "first-name",
    ],
    "last_name": [
        "last name", "lastname", "lname", "surname", "family name", "family-name",
        "last_name", "last-name",
    ],
    "full_name": [
        "name", "full name", "fullname", "your name", "candidate name",
    ],
    "email": [
        "email", "e-mail", "email address", "e-mail address", "contact email",
    ],
    "phone": [
        "phone", "mobile", "cell", "telephone", "contact number", "phone number",
        "mobile number", "cell phone",
    ],
    "location": [
        "location", "city", "address", "current location", "residence",
        "current city", "home address", "based in",
    ],
    "linkedin": [
        "linkedin", "linkedin url", "linkedin profile", "linkedin url",
    ],
    "github": [
        "github", "github url", "github profile", "portfolio",
    ],
    "website": [
        "website", "personal website", "portfolio url", "portfolio website",
    ],
    "experience": [
        "experience", "years of experience", "total experience", "work experience",
        "yoe", "years exp", "total exp", "relevant experience",
    ],
    "current_ctc": [
        "current ctc", "current salary", "present ctc", "current compensation",
        "current annual salary", "current pay",
    ],
    "expected_ctc": [
        "expected ctc", "expected salary", "desired salary", "salary expectation",
        "expected compensation", "expected pay",
    ],
    "notice_period": [
        "notice period", "notice", "np", "availability", "available from",
        "joining time", "how soon",
    ],
    "work_authorization": [
        "work authorization", "work permit", "visa status", "authorized to work",
        "sponsorship", "require sponsorship", "legally authorized",
    ],
    "relocation": [
        "relocation", "willing to relocate", "open to relocation", "relocate",
    ],
    "gender": [
        "gender", "sex",
    ],
    "disability": [
        "disability", "disabilities", "accommodation",
    ],
    "veteran": [
        "veteran", "military", "armed forces",
    ],
    "ethnicity": [
        "ethnicity", "race", "demographic",
    ],
    "cover_letter": [
        "cover letter", "message to hiring manager", "additional information",
        "why do you want", "tell us about yourself",
    ],
    "resume": [
        "resume", "cv", "upload resume", "attach resume", "upload cv",
    ],
}


def _normalize(text: str) -> str:
    """Lowercase and strip for comparison."""
    return text.lower().strip().replace("_", " ")


def _score_match(field_text: str, keywords: List[str]) -> int:
    """Score how well field_text matches a set of keywords."""
    norm = _normalize(field_text)
    best = 0
    for kw in keywords:
        kw_norm = _normalize(kw)
        if kw_norm in norm:
            # Exact match or substring
            if kw_norm == norm:
                best = max(best, 100)
            else:
                best = max(best, 80)
        # Check individual words
        kw_words = set(kw_norm.split())
        text_words = set(norm.split())
        if kw_words and kw_words.issubset(text_words):
            best = max(best, 60)
    return best


def _guess_field_type(field_info: Dict[str, Any]) -> str:
    """Guess canonical field name from detected HTML attributes."""
    sources = []
    if field_info.get("label"):
        sources.append(field_info["label"])
    if field_info.get("placeholder"):
        sources.append(field_info["placeholder"])
    if field_info.get("aria_label"):
        sources.append(field_info["aria_label"])
    if field_info.get("name"):
        sources.append(field_info["name"])
    if field_info.get("id"):
        sources.append(field_info["id"])

    combined = " ".join(sources)
    best_field = "unknown"
    best_score = 0

    for field_name, keywords in FIELD_KEYWORDS.items():
        score = _score_match(combined, keywords)
        if score > best_score:
            best_score = score
            best_field = field_name

    return best_field if best_score >= 40 else "unknown"


# ── Field detection ─────────────────────────────────────────────────────────

def detect_fields(page) -> List[Dict[str, Any]]:
    """Scan the current page for all interactive form fields.

    Returns a list of dicts with:
        - tag: input, select, textarea
        - type: text, email, tel, file, etc.
        - selector: CSS selector to locate the element
        - label: associated label text
        - placeholder, aria_label, name, id
        - required: bool
        - options: list of option texts (for selects)
        - guessed_field: canonical field name (e.g. "first_name", "email")
    """
    fields = page.evaluate("""
        () => {
            const results = [];
            const inputs = document.querySelectorAll('input, select, textarea');
            for (const el of inputs) {
                // Skip hidden / submit / button / image inputs
                const type = (el.type || 'text').toLowerCase();
                if (['hidden', 'submit', 'button', 'image', 'reset'].includes(type)) continue;
                if (el.offsetParent === null && type !== 'file') continue; // invisible

                // Find label
                let labelText = '';
                if (el.id) {
                    const lbl = document.querySelector(`label[for="${el.id}"]`);
                    if (lbl) labelText = lbl.innerText.trim();
                }
                if (!labelText) {
                    const parentLbl = el.closest('label');
                    if (parentLbl) labelText = parentLbl.innerText.trim();
                }
                // Fallback: previous sibling text
                if (!labelText) {
                    const prev = el.previousElementSibling;
                    if (prev && prev.tagName.toLowerCase() !== 'script') {
                        labelText = prev.innerText?.trim() || '';
                    }
                }

                const info = {
                    tag: el.tagName.toLowerCase(),
                    type: type,
                    selector: el.id ? `#${el.id}` : (el.name ? `[name="${el.name}"]` : el.tagName.toLowerCase()),
                    label: labelText,
                    placeholder: el.placeholder || '',
                    aria_label: el.getAttribute('aria-label') || '',
                    name: el.name || '',
                    id: el.id || '',
                    required: el.required || false,
                    options: [],
                };

                if (el.tagName.toLowerCase() === 'select') {
                    for (const opt of el.options) {
                        info.options.push(opt.text.trim());
                    }
                }
                results.push(info);
            }
            return results;
        }
    """)

    # Post-process: guess field types
    for f in fields:
        f["guessed_field"] = _guess_field_type(f)

    log.info(f"[FORM ENGINE] Detected {len(fields)} fields on page")
    return fields


# ── Profile mapping ──────────────────────────────────────────────────────────

def get_profile_value(field_name: str, profile: Dict[str, Any]) -> Optional[str]:
    """Get the best profile value for a canonical field name."""
    mapping = {
        "first_name": profile.get("first_name", ""),
        "last_name": profile.get("last_name", ""),
        "full_name": profile.get("full_name", "") or f"{profile.get('first_name', '')} {profile.get('last_name', '')}".strip(),
        "email": profile.get("email", ""),
        "phone": profile.get("phone", ""),
        "location": profile.get("location", ""),
        "linkedin": profile.get("linkedin_url", ""),
        "github": profile.get("github_url", ""),
        "website": profile.get("website", ""),
        "experience": profile.get("total_experience", ""),
        "current_ctc": profile.get("current_ctc", ""),
        "expected_ctc": profile.get("expected_ctc", ""),
        "notice_period": profile.get("notice_period", ""),
        "work_authorization": profile.get("work_authorization", ""),
        "relocation": profile.get("relocation", ""),
        "gender": profile.get("gender", ""),
        "disability": profile.get("disability", ""),
        "veteran": profile.get("veteran", ""),
        "ethnicity": profile.get("ethnicity", ""),
        "cover_letter": profile.get("cover_letter", ""),
    }
    return mapping.get(field_name, "") or None


# ── Field filling ────────────────────────────────────────────────────────────

def fill_field(page, field_info: Dict[str, Any], value: str) -> bool:
    """Fill a single detected field."""
    if not value:
        return False

    selector = field_info.get("selector", "")
    tag = field_info.get("tag", "")
    field_type = field_info.get("type", "")

    try:
        if tag == "select":
            return handle_dropdown(page, selector, value)
        elif field_type in ("checkbox", "radio"):
            return handle_checkbox(page, selector, value)
        elif field_type == "file":
            return handle_file_upload(page, selector, value)
        else:
            # Text / email / tel / textarea / etc.
            loc = page.locator(selector).first
            if loc.count():
                loc.fill(str(value))
                return True
    except Exception as exc:
        log.warning(f"[FORM ENGINE] Could not fill {field_info.get('guessed_field')}: {exc}")
    return False


def handle_dropdown(page, selector: str, value: str) -> bool:
    """Select an option from a <select> dropdown."""
    try:
        loc = page.locator(selector).first
        if not loc.count():
            return False
        # Try exact match first
        options = loc.evaluate("el => Array.from(el.options).map(o => o.text.trim())")
        best_option = None
        best_score = 0
        for opt in options:
            if not opt:
                continue
            opt_norm = _normalize(opt)
            val_norm = _normalize(value)
            if val_norm in opt_norm or opt_norm in val_norm:
                score = len(set(val_norm.split()) & set(opt_norm.split()))
                if score > best_score:
                    best_score = score
                    best_option = opt
        if best_option:
            loc.select_option(label=best_option)
            log.info(f"[FORM ENGINE] Selected dropdown: {best_option}")
            return True
    except Exception as exc:
        log.warning(f"[FORM ENGINE] Dropdown error: {exc}")
    return False


def handle_checkbox(page, selector: str, value: str) -> bool:
    """Check or uncheck a checkbox / radio button."""
    try:
        loc = page.locator(selector).first
        if not loc.count():
            return False
        val_norm = _normalize(value)
        should_check = val_norm in ("yes", "true", "1", "check", "agree", "accept")
        is_checked = loc.is_checked()
        if should_check and not is_checked:
            loc.check()
            return True
        if not should_check and is_checked:
            loc.uncheck()
            return True
        return True  # already in correct state
    except Exception as exc:
        log.warning(f"[FORM ENGINE] Checkbox error: {exc}")
    return False


def handle_file_upload(page, selector: str, file_path: str) -> bool:
    """Upload a file via file input."""
    if not Path(file_path).exists():
        log.warning(f"[FORM ENGINE] File not found: {file_path}")
        return False
    try:
        loc = page.locator(selector).first
        if not loc.count():
            return False
        loc.set_input_files(file_path)
        log.info(f"[FORM ENGINE] Uploaded file: {file_path}")
        return True
    except Exception as exc:
        log.warning(f"[FORM ENGINE] File upload error: {exc}")
    return False


# ── High-level helpers ───────────────────────────────────────────────────────

def fill_form(page, profile: Dict[str, Any], skip_unknown: bool = True) -> List[str]:
    """Detect all fields on the page and fill them from profile data.

    Returns list of field names that were successfully filled.
    """
    fields = detect_fields(page)
    filled: List[str] = []

    for field_info in fields:
        guessed = field_info.get("guessed_field", "unknown")
        if guessed == "unknown" and skip_unknown:
            continue

        value = get_profile_value(guessed, profile)
        if value:
            if fill_field(page, field_info, value):
                filled.append(guessed)
                log.info(f"[FORM ENGINE] Filled '{guessed}' → {str(value)[:30]}")

    log.info(f"[FORM ENGINE] Filled {len(filled)} / {len(fields)} fields")
    return filled


def upload_resume(page, resume_path: str) -> bool:
    """Find and fill the resume file input."""
    fields = detect_fields(page)
    for field_info in fields:
        if field_info.get("guessed_field") == "resume":
            return handle_file_upload(page, field_info.get("selector", ""), resume_path)
    # Fallback: try any visible file input
    try:
        file_inputs = page.locator('input[type="file"]')
        if file_inputs.count():
            file_inputs.first.set_input_files(resume_path)
            log.info(f"[FORM ENGINE] Uploaded resume (fallback): {resume_path}")
            return True
    except Exception as exc:
        log.warning(f"[FORM ENGINE] Resume upload fallback failed: {exc}")
    return False


def find_submit_button(page) -> Optional[str]:
    """Find the most likely submit/apply/continue button on the page.

    Returns a CSS selector string, or None.
    """
    try:
        for selector in [
            "button[type='submit']",
            "input[type='submit']",
            "button:has-text('Submit')",
            "button:has-text('Apply')",
            "button:has-text('Continue')",
            "button:has-text('Next')",
            "button:has-text('Save')",
            "button:has-text('Send Application')",
            "button[aria-label*='Submit' i]",
            "button[aria-label*='Apply' i]",
        ]:
            loc = page.locator(selector).first
            if loc.count() and loc.is_visible():
                return selector
    except Exception:
        pass
    return None
