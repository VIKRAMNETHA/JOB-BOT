"""Dynamic Question Answering Engine for job application forms.

Automatically detects experience-related questions on job application forms
and fills them using the candidate's profile data (parsed from resume + .env).

Usage:
    from app.services.question_answer_engine import QuestionAnswerEngine
    qa = QuestionAnswerEngine(profile, resume_text="...")
    qa.fill_all_form_fields(page)  # Fills every experience question it finds
    if qa.validate_required_fields(page):
        # Safe to submit
"""

import re
from typing import Dict, Any, List, Optional, Tuple
from pathlib import Path
from app.utils.logger import log
from app.parsers.skill_extractor import extract_skills
from app.config.settings import settings


# ── Question Detection Patterns ──────────────────────────────────────────

EXPERIENCE_QUESTION_PATTERNS = [
    # How many years of experience do you have in {skill}?
    r"how\s+many\s+years\s+of\s+experience\s+(?:do\s+you\s+have\s+)?(?:in|with|using)?\s*([a-zA-Z0-9\s+#\-/]+)",
    # Years of experience with {skill}
    r"years?\s+of\s+experience\s+(?:in|with|using)?\s*([a-zA-Z0-9\s+#\-/]+)",
    # Experience (in years) with {skill}
    r"experience\s*(?:\(in\s+years\))?\s*(?:in|with|using)?\s*([a-zA-Z0-9\s+#\-/]+)",
    # {skill} experience
    r"([a-zA-Z0-9\s+#\-/]+)\s+experience\s*(?:\(in\s+years\))?",
    # How many years have you worked with {skill}
    r"how\s+many\s+years\s+have\s+you\s+worked\s+(?:with|in|on)\s*([a-zA-Z0-9\s+#\-/]+)",
]

# Non-skill noise words that should not be treated as skills
NOISE_WORDS = {
    "this", "role", "position", "job", "company", "industry", "field",
    "area", "domain", "related", "relevant", "similar", "following",
    "the", "a", "an", "any", "please", "specify", "describe",
    "total", "overall", "combined", "aggregate", "professional",
    "work", "working", "career", "employment", "relevant",
}

# Question types that are NOT experience-based (should not be auto-answered)
SKIP_PATTERNS = [
    r"salary", r"compensation", r"pay", r"expected", r"current.*ctc",
    r"notice\s+period", r"availability", r"start\s+date",
    r"referral", r"refer\s+someone", r"how\s+did\s+you\s+hear",
    r"diversity", r"gender", r"race", r"ethnicity", r"veteran",
    r"disability", r"lgbt", r"pronouns", r"date\s+of\s+birth",
]


class QuestionAnswerEngine:
    """Automatically answer experience questions on job application forms."""

    def __init__(self, profile: Dict[str, Any], resume_text: str = ""):
        """
        Args:
            profile: Profile dict from get_profile() (skills, total_experience, etc.)
            resume_text: Raw text from parsed resume for skill extraction
        """
        self.profile = profile
        self.resume_text = resume_text

        # Parse total experience as float (handles "1.6", "0-2", "2+", etc.)
        raw_exp = str(profile.get("total_experience") or profile.get("experience") or settings.TOTAL_EXPERIENCE or "1.0")
        self.total_experience = self._parse_experience(raw_exp)

        # Extract skills from resume text + profile
        self.skills = set()
        if resume_text:
            found = extract_skills(resume_text)
            self.skills.update(found)
            log.info(f"[QA] Extracted {len(found)} skills from resume")

        # Add skills from profile if present
        profile_skills = profile.get("skills", [])
        if isinstance(profile_skills, list):
            self.skills.update([s.lower().strip() for s in profile_skills])

        # Build experience map: every known skill -> total_experience (fallback)
        self.experience_map: Dict[str, float] = {}
        for skill in self.skills:
            self.experience_map[skill.lower().strip()] = self.total_experience

        # Also map common aliases
        self._build_skill_aliases()

        log.info(f"[QA] Engine initialized — total_exp={self.total_experience}, skills={len(self.skills)}")

    def _parse_experience(self, raw: str) -> float:
        """Parse experience string into a float. Handles ranges, plus signs, etc."""
        raw = raw.strip().lower()
        if not raw or raw == "none":
            return 1.0
        # Handle ranges like "0-2", "1-3", "0 - 2 years"
        range_match = re.search(r"(\d+(?:\.\d+)?)\s*[-–to]+\s*(\d+(?:\.\d+)?)", raw)
        if range_match:
            low, high = float(range_match.group(1)), float(range_match.group(2))
            avg = round((low + high) / 2, 1)
            log.info(f"[QA] Parsed experience range '{raw}' -> average: {avg}")
            return avg
        # Handle "2+", "2+ years"
        plus_match = re.search(r"(\d+(?:\.\d+)?)\+", raw)
        if plus_match:
            val = float(plus_match.group(1))
            log.info(f"[QA] Parsed experience '{raw}' -> {val}")
            return val
        # Simple number
        try:
            num_match = re.search(r"(\d+(?:\.\d+)?)", raw)
            if num_match:
                val = float(num_match.group(1))
                log.info(f"[QA] Parsed experience '{raw}' -> {val}")
                return val
        except ValueError:
            pass
        log.warning(f"[QA] Could not parse experience '{raw}', using default 1.0")
        return 1.0

    def _build_skill_aliases(self):
        """Map common skill aliases to the same experience value."""
        aliases = {
            "python": ["py", "python3"],
            "machine learning": ["ml", "machine-learning", "machine_learning"],
            "deep learning": ["dl", "deep-learning", "deep_learning"],
            "artificial intelligence": ["ai", "artificial-intelligence"],
            "natural language processing": ["nlp", "natural-language-processing"],
            "computer vision": ["cv", "computer-vision"],
            "sql": ["mysql", "postgresql", "postgres", "sqlite", "pl/sql", "t-sql"],
            "aws": ["amazon web services", "amazon-web-services", "amazon web service"],
            "azure": ["microsoft azure", "microsoft-azure"],
            "gcp": ["google cloud", "google-cloud", "google cloud platform"],
            "docker": ["containerization", "containers"],
            "kubernetes": ["k8s", "kube"],
            "react": ["reactjs", "react.js"],
            "node.js": ["nodejs", "node"],
            "tensorflow": ["tf", "tensor flow"],
            "pytorch": ["torch"],
            "ci/cd": ["cicd", "continuous integration", "continuous deployment"],
            "rest api": ["restful", "rest apis", "restful api"],
            "html": ["html5"],
            "css": ["css3"],
            "git": ["github", "gitlab", "bitbucket", "version control"],
            "linux": ["unix", "ubuntu", "centos", "debian"],
            "flask": ["flask app"],
            "django": ["django framework"],
            "fastapi": ["fast api", "fast-api"],
        }
        for main_skill, alias_list in aliases.items():
            main_lower = main_skill.lower().strip()
            exp = self.experience_map.get(main_lower, self.total_experience)
            for alias in alias_list:
                self.experience_map[alias.lower().strip()] = exp

    # ── Question Detection ───────────────────────────────────────────────

    def detect_question(self, label_text: str, placeholder: str = "", nearby_text: str = "") -> Optional[Dict[str, Any]]:
        """Detect if a form field is an experience question.

        Returns:
            {"type": "experience", "skill": str} or None
        """
        full_text = f"{label_text} {placeholder} {nearby_text}".lower().strip()

        # Skip non-experience questions
        for skip_re in SKIP_PATTERNS:
            if re.search(skip_re, full_text, re.IGNORECASE):
                return None

        # Try to match experience patterns
        for pattern in EXPERIENCE_QUESTION_PATTERNS:
            match = re.search(pattern, full_text, re.IGNORECASE)
            if match:
                skill_raw = match.group(1).strip(" ?.,;:()[]{}\"")
                skill = self._clean_skill(skill_raw)
                if skill and skill not in NOISE_WORDS:
                    return {"type": "experience", "skill": skill, "raw": full_text}

        # Broad fallback: "experience" + any known skill in the text
        if "experience" in full_text:
            for skill in sorted(self.skills, key=len, reverse=True):
                if skill in full_text:
                    return {"type": "experience", "skill": skill, "raw": full_text}

        return None

    def _clean_skill(self, raw: str) -> str:
        """Clean extracted skill text."""
        cleaned = raw.strip().lower()
        # Remove trailing noise
        cleaned = re.sub(r"\s*(?:\?|\.|,|;|:|\(\)|\[\]|\{\})$", "", cleaned)
        # Remove common prefixes
        cleaned = re.sub(r"^(?:with|in|using|of|on)\s+", "", cleaned)
        return cleaned.strip()

    # ── Answer Generation ──────────────────────────────────────────────

    def get_answer(self, question: Dict[str, Any]) -> str:
        """Generate an answer string for a detected question.

        Args:
            question: Output from detect_question()
        Returns:
            String value to fill into the form field
        """
        if question["type"] != "experience":
            return ""

        skill = question["skill"].lower().strip()

        # Direct match
        if skill in self.experience_map:
            answer = str(self.experience_map[skill])
            log.info(f"[QA] Question: '{question['raw'][:60]}...' -> Skill: '{skill}' -> Answer: {answer}")
            return answer

        # Partial match (e.g., "python programming" -> "python")
        for known_skill, exp in self.experience_map.items():
            if known_skill in skill or skill in known_skill:
                answer = str(exp)
                log.info(f"[QA] Question: '{question['raw'][:60]}...' -> Partial match: '{known_skill}' -> Answer: {answer}")
                return answer

        # Fallback: total experience
        answer = str(self.total_experience)
        log.info(f"[QA] Question: '{question['raw'][:60]}...' -> Unknown skill '{skill}' -> Fallback: {answer}")
        return answer

    # ── Form Field Filling (Playwright) ──────────────────────────────────

    def fill_all_form_fields(self, page) -> int:
        """Scan the current page and fill all detected experience questions.

        Returns:
            Number of fields filled
        """
        filled_count = 0

        # Strategy 1: Find all visible input/select/textarea elements
        fields = page.locator("input, select, textarea").all()
        log.info(f"[QA] Scanning {len(fields)} form fields on page...")

        for field in fields:
            try:
                if not field.is_visible():
                    continue
                if self._fill_field(field, page):
                    filled_count += 1
            except Exception as exc:
                log.debug(f"[QA] Field scan error: {exc}")
                continue

        log.info(f"[QA] Filled {filled_count} experience fields")
        return filled_count

    def _fill_field(self, field, page) -> bool:
        """Try to fill a single form field. Returns True if filled."""
        tag = field.evaluate("el => el.tagName.toLowerCase()")
        field_type = field.get_attribute("type") or ""

        # Get associated label text
        label_text, placeholder, nearby_text = self._get_field_context(field, page)
        full_context = f"{label_text} {placeholder} {nearby_text}"

        # Detect if this is an experience question
        question = self.detect_question(label_text, placeholder, nearby_text)
        if not question:
            return False

        answer = self.get_answer(question)
        if not answer:
            return False

        # Fill based on input type
        if tag == "select":
            return self._fill_select(field, answer)
        elif tag == "input":
            if field_type in ("number", "range"):
                return self._fill_number(field, answer)
            elif field_type == "radio":
                return self._fill_radio(field, page, answer)
            elif field_type == "checkbox":
                return False  # Don't auto-check boxes
            else:
                return self._fill_text(field, answer)
        elif tag == "textarea":
            return self._fill_text(field, answer)

        return False

    def _get_field_context(self, field, page) -> Tuple[str, str, str]:
        """Extract label, placeholder, and nearby text for a field."""
        label_text = ""
        placeholder = ""
        nearby_text = ""

        try:
            # Try to find associated label
            field_id = field.get_attribute("id") or ""
            if field_id:
                label = page.locator(f"label[for='{field_id}']")
                if label.count():
                    label_text = label.first.inner_text() or ""

            # Also check aria-label and aria-labelledby
            aria_label = field.get_attribute("aria-label") or ""
            if aria_label:
                label_text = f"{label_text} {aria_label}"

            # Check placeholder
            placeholder = field.get_attribute("placeholder") or ""

            # Check parent container text for context
            parent_text = field.evaluate("""
                el => {
                    let parent = el.closest('[class*="question"], [class*="field"], [class*="form-group"], div, li');
                    return parent ? parent.innerText.substring(0, 300) : '';
                }
            """) or ""
            nearby_text = parent_text

        except Exception:
            pass

        return label_text, placeholder, nearby_text

    def _fill_text(self, field, value: str) -> bool:
        """Fill a text input or textarea."""
        try:
            field.fill(str(value))
            log.info(f"[QA] Filled text field with: {value}")
            return True
        except Exception as exc:
            log.warning(f"[QA] Text fill failed: {exc}")
            return False

    def _fill_number(self, field, value: str) -> bool:
        """Fill a number input."""
        try:
            # Strip non-numeric parts (e.g., "1.6 years" -> "1.6")
            numeric = re.sub(r"[^0-9.]", "", str(value))
            if numeric:
                field.fill(numeric)
                log.info(f"[QA] Filled number field with: {numeric}")
                return True
        except Exception as exc:
            log.warning(f"[QA] Number fill failed: {exc}")
        return False

    def _fill_select(self, field, value: str) -> bool:
        """Fill a dropdown/select."""
        try:
            # Try exact match first
            options = field.locator("option").all()
            value_str = str(value)

            for opt in options:
                opt_text = (opt.inner_text() or "").strip().lower()
                opt_val = (opt.get_attribute("value") or "").strip().lower()

                # Exact match
                if value_str.lower() == opt_text or value_str.lower() == opt_val:
                    opt.select_option()
                    log.info(f"[QA] Selected dropdown option: {opt_text}")
                    return True

                # Numeric proximity (e.g., value=1.6 matches "1-2 years")
                try:
                    v = float(value_str)
                    # Match patterns like "1-2", "1 to 2", "1+ years", "Less than 1"
                    range_match = re.search(r"(\d+(?:\.\d+)?)\s*[-–to]+\s*(\d+(?:\.\d+)?)", opt_text)
                    if range_match:
                        low, high = float(range_match.group(1)), float(range_match.group(2))
                        if low <= v <= high:
                            opt.select_option()
                            log.info(f"[QA] Selected range option: {opt_text}")
                            return True
                    # "1+ years" or "1+"
                    if re.search(rf"{int(v)}\+", opt_text):
                        opt.select_option()
                        log.info(f"[QA] Selected 'plus' option: {opt_text}")
                        return True
                except ValueError:
                    pass

            # Fallback: select "Yes" if experience > 0 and option exists
            if float(str(value)) > 0:
                for opt in options:
                    opt_text = (opt.inner_text() or "").strip().lower()
                    if opt_text in ("yes", "y"):
                        opt.select_option()
                        log.info(f"[QA] Selected 'Yes' as fallback")
                        return True

            log.warning(f"[QA] No matching dropdown option for value: {value}")
        except Exception as exc:
            log.warning(f"[QA] Dropdown fill failed: {exc}")
        return False

    def _fill_radio(self, field, page, value: str) -> bool:
        """Fill a radio button group."""
        try:
            name = field.get_attribute("name") or ""
            if not name:
                return False

            radios = page.locator(f"input[type='radio'][name='{name}']").all()
            value_num = float(re.sub(r"[^0-9.]", "", str(value)))

            for radio in radios:
                radio_val = (radio.get_attribute("value") or "").strip().lower()
                parent_text = radio.evaluate("""
                    el => { const lbl = el.closest('label'); return lbl ? lbl.innerText : ''; }
                """) or ""
                parent_lower = parent_text.lower()

                # Direct number match
                if radio_val == str(int(value_num)) or radio_val == str(value_num):
                    radio.check()
                    log.info(f"[QA] Selected radio: {radio_val}")
                    return True

                # Range match (e.g., "1-2 years")
                range_match = re.search(r"(\d+(?:\.\d+)?)\s*[-–to]+\s*(\d+(?:\.\d+)?)", parent_lower)
                if range_match:
                    low, high = float(range_match.group(1)), float(range_match.group(2))
                    if low <= value_num <= high:
                        radio.check()
                        log.info(f"[QA] Selected radio range: {parent_text.strip()}")
                        return True

                # "Yes" for positive experience
                if value_num > 0 and (radio_val in ("yes", "y") or parent_lower in ("yes", "y")):
                    radio.check()
                    log.info(f"[QA] Selected radio 'Yes'")
                    return True

        except Exception as exc:
            log.warning(f"[QA] Radio fill failed: {exc}")
        return False

    # ── Pre-Submission Validation ────────────────────────────────────────

    def validate_required_fields(self, page) -> Tuple[bool, List[str]]:
        """Check if all required fields on the page are filled.

        Returns:
            (is_valid, list_of_unfilled_field_labels)
        """
        unfilled = []

        # Find all required inputs
        required_inputs = page.locator(
            "input[required], select[required], textarea[required], "
            "[aria-required='true'] input, [aria-required='true'] select, [aria-required='true'] textarea"
        ).all()

        # Also check for visual indicators (red asterisk, etc.)
        all_inputs = page.locator("input, select, textarea").all()

        for inp in all_inputs:
            try:
                if not inp.is_visible():
                    continue

                # Check if marked as required
                is_required = inp.get_attribute("required") is not None
                aria_required = inp.get_attribute("aria-required") == "true"

                # Check for required via parent label/class
                parent_required = inp.evaluate("""
                    el => {
                        const parent = el.closest('[class*="required"], [class*="mandatory"], [aria-required="true"]');
                        return !!parent;
                    }
                """)

                if not (is_required or aria_required or parent_required):
                    continue

                # Check if filled
                tag = inp.evaluate("el => el.tagName.toLowerCase()")
                if tag == "select":
                    val = inp.input_value()
                    if not val or val == "":
                        label = self._get_field_label(inp, page)
                        unfilled.append(label or "Required dropdown")
                elif tag == "input":
                    field_type = inp.get_attribute("type") or ""
                    if field_type == "radio":
                        name = inp.get_attribute("name") or ""
                        checked = page.locator(f"input[type='radio'][name='{name}']:checked").count()
                        if not checked:
                            label = self._get_field_label(inp, page)
                            unfilled.append(label or "Required radio group")
                    elif field_type == "checkbox":
                        # Skip checkboxes unless explicitly unchecked
                        pass
                    else:
                        val = inp.input_value()
                        if val is None or str(val).strip() == "":
                            label = self._get_field_label(inp, page)
                            unfilled.append(label or "Required text field")
                elif tag == "textarea":
                    val = inp.input_value()
                    if val is None or str(val).strip() == "":
                        label = self._get_field_label(inp, page)
                        unfilled.append(label or "Required text area")

            except Exception as exc:
                log.debug(f"[QA] Validation field error: {exc}")
                continue

        is_valid = len(unfilled) == 0
        if not is_valid:
            log.warning(f"[QA] Validation failed — {len(unfilled)} required fields empty: {unfilled}")
        else:
            log.info("[QA] All required fields are filled ✓")

        return is_valid, unfilled

    def _get_field_label(self, field, page) -> str:
        """Get human-readable label for a field."""
        try:
            fid = field.get_attribute("id") or ""
            if fid:
                lbl = page.locator(f"label[for='{fid}']")
                if lbl.count():
                    return (lbl.first.inner_text() or "").strip()[:60]
            aria = field.get_attribute("aria-label") or ""
            if aria:
                return aria.strip()[:60]
            placeholder = field.get_attribute("placeholder") or ""
            if placeholder:
                return placeholder.strip()[:60]
        except Exception:
            pass
        return ""

    def attempt_fill_empty_required(self, page) -> int:
        """Find empty required fields and try to auto-fill them.

        Returns:
            Number of fields successfully filled
        """
        filled = 0
        all_inputs = page.locator("input, select, textarea").all()

        for inp in all_inputs:
            try:
                if not inp.is_visible():
                    continue

                val = inp.input_value()
                if val and str(val).strip():
                    continue  # Already filled

                # Check if required
                is_required = inp.get_attribute("required") is not None
                aria_req = inp.get_attribute("aria-required") == "true"
                if not (is_required or aria_req):
                    continue

                label_text, placeholder, nearby = self._get_field_context(inp, page)
                question = self.detect_question(label_text, placeholder, nearby)

                if question:
                    answer = self.get_answer(question)
                    if self._fill_field(inp, page):
                        filled += 1
                else:
                    # Try generic fallbacks
                    tag = inp.evaluate("el => el.tagName.toLowerCase()")
                    field_type = inp.get_attribute("type") or ""
                    full_ctx = f"{label_text} {placeholder}".lower()

                    # Phone field
                    if "phone" in full_ctx or "mobile" in full_ctx or "contact" in full_ctx:
                        phone = self.profile.get("phone") or settings.PHONE
                        if phone:
                            inp.fill(str(phone))
                            filled += 1
                            log.info(f"[QA] Auto-filled phone: {phone}")

                    # Name field
                    elif "name" in full_ctx and "first" not in full_ctx and "last" not in full_ctx:
                        name = self.profile.get("full_name") or settings.USER_NAME
                        if name:
                            inp.fill(str(name))
                            filled += 1
                            log.info(f"[QA] Auto-filled name: {name}")

                    # Email field
                    elif "email" in full_ctx:
                        email = self.profile.get("email") or settings.EMAIL or settings.LINKEDIN_EMAIL
                        if email:
                            inp.fill(str(email))
                            filled += 1
                            log.info(f"[QA] Auto-filled email: {email}")

                    # Location
                    elif "location" in full_ctx or "city" in full_ctx:
                        loc = self.profile.get("location") or settings.LOCATION
                        if loc:
                            inp.fill(str(loc))
                            filled += 1
                            log.info(f"[QA] Auto-filled location: {loc}")

                    # Notice period
                    elif "notice" in full_ctx or "availability" in full_ctx:
                        np = self.profile.get("notice_period") or settings.NOTICE_PERIOD
                        if np:
                            inp.fill(str(np))
                            filled += 1
                            log.info(f"[QA] Auto-filled notice period: {np}")

                    # CTC / Salary
                    elif "current ctc" in full_ctx or "current salary" in full_ctx:
                        ctc = self.profile.get("current_ctc") or settings.CURRENT_CTC
                        if ctc:
                            inp.fill(str(ctc))
                            filled += 1
                            log.info(f"[QA] Auto-filled current CTC: {ctc}")
                    elif "expected ctc" in full_ctx or "expected salary" in full_ctx:
                        ctc = self.profile.get("expected_ctc") or settings.EXPECTED_CTC
                        if ctc:
                            inp.fill(str(ctc))
                            filled += 1
                            log.info(f"[QA] Auto-filled expected CTC: {ctc}")

                    # LinkedIn URL
                    elif "linkedin" in full_ctx:
                        url = self.profile.get("linkedin_url") or settings.LINKEDIN_URL
                        if url:
                            inp.fill(str(url))
                            filled += 1
                            log.info(f"[QA] Auto-filled LinkedIn URL")

                    # GitHub / Website
                    elif "github" in full_ctx:
                        url = self.profile.get("github_url") or settings.GITHUB_URL
                        if url:
                            inp.fill(str(url))
                            filled += 1
                            log.info(f"[QA] Auto-filled GitHub URL")
                    elif "website" in full_ctx or "portfolio" in full_ctx:
                        url = self.profile.get("website") or settings.WEBSITE
                        if url:
                            inp.fill(str(url))
                            filled += 1
                            log.info(f"[QA] Auto-filled website")

            except Exception as exc:
                log.debug(f"[QA] Attempt fill error: {exc}")
                continue

        log.info(f"[QA] Auto-filled {filled} empty required fields")
        return filled
