"""Deterministic Question Resolver for job application forms.

Uses rule-based categorization (A-E) from application_profile.json to answer
all common form questions without LLM.

Usage:
    from app.services.question_resolver import QuestionResolver
    resolver = QuestionResolver(page)
    stats = resolver.fill_form()
    if stats["unresolved"] == 0:
        # Safe to submit
"""

import re
import time
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
from app.utils.logger import log
from app.services.application_profile import get_answer, get_profile, classify_question
from app.config.settings import settings as _settings


class QuestionResolver:
    """Deterministic form filler using predefined rules."""

    def __init__(self, page):
        self.page = page
        self.profile = get_profile()
        self.stats = {
            "total": 0,
            "filled": 0,
            "unresolved": 0,
            "by_category": {},
        }
        self.screenshots: List[str] = []

    # -- Main Entry Point ----------------------------------------------

    def fill_form(self) -> Dict[str, Any]:
        """Scan the page, classify every question, fill answers, validate.

        Returns stats dict with total, filled, unresolved counts.
        """
        log.info("[RESOLVER] === Starting form fill ===")
        self._screenshot("before_fill")

        fields = self._discover_fields()
        self.stats["total"] = len(fields)
        log.info(f"[RESOLVER] Discovered {len(fields)} form fields")

        for field in fields:
            self._process_field(field)

        self._screenshot("after_fill")

        # Try to auto-fill any remaining empty required fields
        auto = self._auto_fill_remaining()
        self.stats["filled"] += auto

        log.info(f"[RESOLVER] Results: {self.stats}")
        return self.stats

    def verify_ready(self) -> Tuple[bool, List[str]]:
        """Check if all required fields are filled. No unresolved questions.

        Returns (is_ready, list_of_remaining_issues).
        """
        issues = []

        # Check required fields
        empty_required = self._find_empty_required()
        if empty_required:
            issues.append(f"Empty required fields: {empty_required}")

        # Check unresolved questions
        if self.stats.get("unresolved", 0) > 0:
            issues.append(f"Unresolved questions: {self.stats['unresolved']}")

        ready = len(issues) == 0
        if ready:
            log.info("[RESOLVER] Form verified ready for submit")
        else:
            log.warning(f"[RESOLVER] Form NOT ready: {issues}")
        return ready, issues

    # -- Field Discovery -----------------------------------------------

    def _discover_fields(self) -> List[Dict[str, Any]]:
        """Find ALL interactive form fields on the page."""
        fields = []
        seen = set()

        selectors = [
            "[role=\'dialog\'] input:not([type=\'hidden\']):not([type=\'file\']):not([type=\'submit\']):not([type=\'button\'])",
            "[role=\'dialog\'] select", "[role=\'dialog\'] textarea",
            ".artdeco-modal input:not([type=\'hidden\']):not([type=\'file\'])", ".artdeco-modal select", ".artdeco-modal textarea",
            ".jobs-easy-apply-modal input:not([type=\'hidden\']):not([type=\'file\'])", ".jobs-easy-apply-modal select", ".jobs-easy-apply-modal textarea",
            "input:not([type=\'hidden\']):not([type=\'file\']):not([type=\'submit\']):not([type=\'button\'])",
            "select", "textarea",
        ]

        for sel in selectors:
            try:
                for el in self.page.locator(sel).all():
                    try:
                        if not el.is_visible():
                            continue
                        fid = el.get_attribute("id") or ""
                        key = fid or str(id(el))
                        if key in seen:
                            continue
                        seen.add(key)

                        qtext = self._extract_question_text(el)
                        # Skip clearly non-question fields (search boxes, decorative inputs)
                        if self._is_non_question_field(el, qtext):
                            continue
                        ftype = self._detect_field_type(el)
                        fields.append({
                            "element": el,
                            "id": fid,
                            "type": ftype,
                            "question": qtext,
                            "tag": el.evaluate("el => el.tagName.toLowerCase()"),
                        })
                    except Exception:
                        continue
            except Exception:
                continue

        return fields

    def _detect_field_type(self, el) -> str:
        """Detect the input type of a form element."""
        try:
            tag = el.evaluate("el => el.tagName.toLowerCase()")
            if tag == "select":
                return "dropdown"
            if tag == "textarea":
                return "textarea"
            inp_type = (el.get_attribute("type") or "").lower()
            if inp_type == "radio":
                return "radio"
            if inp_type == "checkbox":
                return "checkbox"
            if inp_type == "number":
                return "number"
            if inp_type == "date":
                return "date"
            if inp_type in ("text", "email", "tel", "url", ""):
                return "text"
            return inp_type
        except Exception:
            return "unknown"

    def _is_non_question_field(self, el, qtext: str) -> bool:
        """Filter out search boxes, decorative inputs, and non-question fields."""
        text = qtext.lower()
        # Skip search/autocomplete fields
        if text in ("search", "search...", "", " "):
            return True
        if text.startswith("search ") and len(text) < 30:
            return True
        # Skip placeholder-only fields with no real question
        placeholder = (el.get_attribute("placeholder") or "").lower()
        if placeholder in ("search", "search...", "search jobs", "search companies"):
            return True
        # Skip if no label/aria and just placeholder
        if not qtext.strip():
            return True
        # Skip file upload UI elements (deselect resume, etc.)
        if any(k in text for k in ["deselect", "remove file", "uploaded file", "change file"]):
            return True
        # Skip decorative inputs inside toolbars
        parent_classes = el.evaluate("el => { const p = el.closest('div, nav, header'); return p ? p.className : ''; }") or ""
        if any(c in parent_classes.lower() for c in ["search", "toolbar", "nav", "header", "filter"]):
            if len(qtext.strip()) < 15:
                return True
        return False

    def _extract_question_text(self, el) -> str:
        """Extract the question text for a field."""
        parts = []
        try:
            fid = el.get_attribute("id") or ""
            if fid:
                lbl = self.page.locator(f"label[for='{fid}']")
                if lbl.count():
                    parts.append(lbl.first.inner_text() or "")

            aria = el.get_attribute("aria-label") or ""
            if aria:
                parts.append(aria)

            lb_id = el.get_attribute("aria-labelledby") or ""
            if lb_id:
                lb = self.page.locator(f"#{lb_id}")
                if lb.count():
                    parts.append(lb.first.inner_text() or "")

            ph = el.get_attribute("placeholder") or ""
            if ph:
                parts.append(ph)

            parent = el.evaluate("el => { const p = el.closest('div, fieldset, li, tr'); return p ? p.innerText.substring(0, 500) : ''; }") or ""
            if parent:
                parts.append(parent)

        except Exception:
            pass

        combined = " ".join(p for p in parts if p)
        combined = re.sub(r"\s+", " ", combined).strip()
        return combined[:500]

    # -- Field Processing ----------------------------------------------

    def _process_field(self, field: Dict[str, Any]) -> bool:
        """Classify, answer, and fill a single field."""
        qtext = field["question"]
        el = field["element"]
        ftype = field["type"]

        if not qtext:
            return False

        if self._is_filled(el, ftype):
            return False

        classification = classify_question(qtext)
        category = classification["category"]

        if category == "UNKNOWN":
            # Try generic first
            answer = self._generic_field_answer(qtext, ftype)
            if answer:
                category = "GENERIC"
            else:
                # Determine whether LLM fallback is allowed
                if not getattr(_settings, "ALLOW_LLM_FALLBACK", True):
                    # LLM disallowed — mark unresolved and continue
                    self.stats["unresolved"] += 1
                    log.warning(f"[RESOLVER] LLM fallback disabled; UNRESOLVED: '{qtext[:80]}...'")
                    return False

                # Use Ollama for truly unknown questions
                answer, source, model = self._ask_llm(qtext, ftype)
                if answer:
                    category = f"LLM({source})"
                    log.info(f"[RESOLVER] LLM [{model}] '{qtext[:60]}...' -> '{answer}' ({ftype})")
                else:
                    self.stats["unresolved"] += 1
                    log.warning(f"[RESOLVER] UNRESOLVED: '{qtext[:80]}...'")
                    return False
        else:
            result = get_answer(qtext, category=category)
            answer = result["answer"]

        if not answer:
            self.stats["unresolved"] += 1
            return False

        filled = self._fill_field(el, ftype, answer, category)
        if filled:
            self.stats["filled"] += 1
            cat = category or "GENERIC"
            self.stats["by_category"][cat] = self.stats["by_category"].get(cat, 0) + 1
            log.info(f"[RESOLVER] FILLED [{cat}] '{qtext[:60]}...' -> '{answer}' ({ftype})")
        else:
            log.warning(f"[RESOLVER] FILL FAILED [{category}] '{qtext[:60]}...' -> '{answer}' ({ftype})")

        return filled

    def _is_filled(self, el, ftype: str) -> bool:
        """Check if a field already has a value."""
        try:
            if ftype == "checkbox":
                return el.is_checked()
            if ftype == "radio":
                return False
            val = el.input_value()
            return val is not None and str(val).strip() != ""
        except Exception:
            return False

    def _generic_field_answer(self, qtext: str, ftype: str) -> str:
        """Generic fallback for fields that do not match category rules."""
        text = qtext.lower()
        profile = self.profile

        if any(k in text for k in ["phone", "mobile", "contact number"]):
            return profile.get("phone", "")
        if "email" in text:
            return profile.get("email", "")
        if "first name" in text:
            return profile.get("full_name", "").split()[0] if profile.get("full_name") else ""
        if "last name" in text:
            parts = profile.get("full_name", "").split()
            return " ".join(parts[1:]) if len(parts) > 1 else ""
        if "full name" in text or ("name" in text and "first" not in text and "last" not in text):
            return profile.get("full_name", "")
        if any(k in text for k in ["location", "city", "address", "current location"]):
            return profile.get("location", "")
        if "linkedin" in text:
            return profile.get("linkedin_url", "")
        if "github" in text:
            return profile.get("github_url", "")
        if any(k in text for k in ["portfolio", "website", "personal site"]):
            return profile.get("portfolio_url", "") or profile.get("website", "")
        if "experience" in text:
            return str(profile.get("total_experience_years", 1.0))
        if "date of birth" in text or "dob" in text:
            return profile.get("date_of_birth", "")
        if "gender" in text:
            return profile.get("gender", "")

        return ""

    def _ask_llm(self, qtext: str, ftype: str) -> tuple:
        """Ask Ollama for an answer to an unknown question.

        Returns (answer, source, model) — empty strings on failure.
        """
        try:
            from app.llm.question_answerer import QuestionAnswerer
            qa = QuestionAnswerer()
            result = qa.answer(qtext, field_type=ftype)
            answer = result.get("answer", "")
            source = result.get("source", "")
            model = result.get("model", "")
            if answer:
                return (answer, source, model)
        except Exception as exc:
            log.debug(f"[RESOLVER] LLM query failed: {exc}")
        return ("", "", "")

    # -- Field Filling -------------------------------------------------

    def _fill_field(self, el, ftype: str, answer: str, category: str) -> bool:
        """Fill a single field with the given answer."""
        if ftype in ("text", "textarea"):
            return self._fill_text(el, answer)
        if ftype == "number":
            return self._fill_number(el, answer)
        if ftype == "dropdown":
            return self._fill_dropdown(el, answer, category)
        if ftype == "radio":
            return self._fill_radio(el, answer)
        if ftype == "checkbox":
            return self._fill_checkbox(el, answer, category)
        if ftype == "date":
            return self._fill_date(el, answer)
        return self._fill_text(el, answer)

    def _fill_text(self, el, answer: str) -> bool:
        try:
            el.fill(str(answer))
            return True
        except Exception as exc:
            log.debug(f"[RESOLVER] Text fill error: {exc}")
            return False

    def _fill_number(self, el, answer: str) -> bool:
        try:
            num = re.sub(r"[^0-9.]", "", str(answer))
            el.fill(num or "0")
            return True
        except Exception as exc:
            log.debug(f"[RESOLVER] Number fill error: {exc}")
            return False

    def _fill_dropdown(self, el, answer: str, category: str) -> bool:
        """Fill a dropdown using the human-like DropdownHandler."""
        from app.services.dropdown_handler import DropdownHandler
        handler = DropdownHandler(self.page)
        return handler.fill_dropdown(el, desired_answer=answer)

    def _fill_radio(self, el, answer: str) -> bool:
        try:
            name = el.get_attribute("name") or ""
            if not name:
                radios = el.evaluate('el => { const g = el.closest("fieldset, [role=\\"radiogroup\\"], div"); return g ? Array.from(g.querySelectorAll("input[type=\\\'radio\\\']")).map(r => r.name) : []; }')
                if radios:
                    name = radios[0]
            if not name:
                return False

            ans_lower = str(answer).lower().strip()
            group = self.page.locator(f"input[type='radio'][name='{name}']").all()

            for radio in group:
                try:
                    val = (radio.get_attribute("value") or "").strip().lower()
                    parent = radio.evaluate("el => { const lbl = el.closest('label'); return lbl ? lbl.innerText : ''; }") or ""
                    parent_lower = parent.lower()

                    if ans_lower == val or ans_lower in parent_lower:
                        radio.check()
                        return True

                    if ans_lower in ("yes", "y", "true", "1"):
                        if val in ("yes", "y", "true", "1") or "yes" in parent_lower:
                            radio.check()
                            return True
                    if ans_lower in ("no", "n", "false", "0"):
                        if val in ("no", "n", "false", "0") or "no" in parent_lower:
                            radio.check()
                            return True
                except Exception:
                    continue
        except Exception as exc:
            log.debug(f"[RESOLVER] Radio fill error: {exc}")
        return False

    def _fill_checkbox(self, el, answer: str, category: str) -> bool:
        try:
            qtext = (el.evaluate("el => { const lbl = el.closest('label'); return lbl ? lbl.innerText : el.getAttribute('aria-label') || ''; }") or "").lower()
            safe_keywords = ["terms", "consent", "agree", "privacy", "policy", "acknowledge", "confirm"]
            is_safe = any(kw in qtext for kw in safe_keywords)
            if not is_safe:
                return False

            ans_lower = str(answer).lower().strip()
            should_check = ans_lower in ("yes", "y", "true", "1", "accept", "agree", "checked")

            if should_check and not el.is_checked():
                el.check()
                return True
            if not should_check and el.is_checked():
                el.uncheck()
                return True
        except Exception as exc:
            log.debug(f"[RESOLVER] Checkbox error: {exc}")
        return False

    def _fill_date(self, el, answer: str) -> bool:
        try:
            if answer.lower() == "immediate":
                opts = self.page.locator("text=Immediate, text=Now, text=ASAP").all()
                for o in opts:
                    if o.is_visible():
                        o.click(force=True)
                        return True
            el.fill(str(answer))
            return True
        except Exception as exc:
            log.debug(f"[RESOLVER] Date fill error: {exc}")
            return False

    # -- Remaining Field Helpers ---------------------------------------

    def _auto_fill_remaining(self) -> int:
        """Find any remaining empty required fields and try to fill them."""
        filled = 0
        try:
            all_inputs = self.page.locator("input, select, textarea").all()
            for inp in all_inputs:
                try:
                    if not inp.is_visible():
                        continue
                    ftype = self._detect_field_type(inp)
                    if self._is_filled(inp, ftype):
                        continue

                    is_req = inp.get_attribute("required") is not None
                    aria_req = inp.get_attribute("aria-required") == "true"
                    parent_req = inp.evaluate("el => !!el.closest('[data-test-form-element-required=true]')")
                    if not (is_req or aria_req or parent_req):
                        continue

                    qtext = self._extract_question_text(inp)
                    ans = self._generic_field_answer(qtext, ftype)
                    if ans:
                        if self._fill_field(inp, ftype, ans, "GENERIC"):
                            filled += 1
                except Exception:
                    continue
        except Exception:
            pass

        if filled:
            log.info(f"[RESOLVER] Auto-filled {filled} remaining required fields")
        return filled

    def _find_empty_required(self) -> List[str]:
        """Find all empty required fields and return their labels.

        Aggressively scans for empty visible inputs in the modal, not just
        those with HTML5 required attributes.
        """
        empty = []
        seen = set()

        # Strategy 1: Standard required attributes
        selectors = [
            "input[required], select[required], textarea[required]",
            "[aria-required='true']",
            "[data-test-form-element-required='true']",
            "[data-test-form-element-required='true'] input",
            "[data-test-form-element-required='true'] select",
            "[data-test-form-element-required='true'] textarea",
            ".fb-form-element--required input",
            ".fb-form-element--required select",
            ".fb-form-element--required textarea",
        ]

        for sel in selectors:
            try:
                for el in self.page.locator(sel).all():
                    try:
                        if not el.is_visible():
                            continue
                        fid = el.get_attribute("id") or str(id(el))
                        if fid in seen:
                            continue
                        seen.add(fid)
                        ftype = self._detect_field_type(el)
                        if not self._is_filled(el, ftype):
                            label = self._extract_question_text(el)[:60]
                            empty.append(label or "Unnamed field")
                    except Exception:
                        pass
            except Exception:
                pass

        # Strategy 2: Aggressive — any visible empty input in the modal
        try:
            modal_inputs = self.page.locator(
                '[role="dialog"] input:not([type="hidden"]):not([type="file"]):not([type="submit"]):not([type="button"]),'
                '[role="dialog"] select, [role="dialog"] textarea,'
                '.artdeco-modal input:not([type="hidden"]):not([type="file"]),'
                '.artdeco-modal select, .artdeco-modal textarea'
            ).all()
            for el in modal_inputs:
                try:
                    if not el.is_visible():
                        continue
                    fid = el.get_attribute("id") or str(id(el))
                    if fid in seen:
                        continue
                    seen.add(fid)
                    ftype = self._detect_field_type(el)
                    if not self._is_filled(el, ftype):
                        # Only report if it looks like a real question (has label/aria/placeholder)
                        qtext = self._extract_question_text(el)
                        if qtext.strip() and not self._is_non_question_field(el, qtext):
                            empty.append(qtext[:60])
                except Exception:
                    pass
        except Exception:
            pass

        if empty:
            log.warning(f"[RESOLVER] Empty fields found: {empty}")
        return empty

    def detect_validation_errors(self) -> List[str]:
        """Detect visible validation error messages on the page."""
        errors = []
        try:
            # LinkedIn specific error selectors
            error_selectors = [
                "[data-test-form-element-error='true']",
                ".artdeco-inline-feedback--error",
                ".fb-form-element__error-text",
                "[class*='error-message']",
                "[class*='validation']",
                "[aria-invalid='true']",
            ]
            for sel in error_selectors:
                try:
                    for el in self.page.locator(sel).all():
                        try:
                            text = el.inner_text().strip()
                            if text and len(text) < 200 and text not in errors:
                                errors.append(text)
                        except Exception:
                            pass
                except Exception:
                    pass
        except Exception:
            pass

        # Also check for red/error colored text near form fields
        try:
            all_text = self.page.locator("[role='dialog'] span, [role='dialog'] div").all()
            for el in all_text:
                try:
                    color = el.evaluate("el => getComputedStyle(el).color") or ""
                    if "rgb(181, 15, 15)" in color or "rgb(255, 0, 0)" in color or "red" in color.lower():
                        text = el.inner_text().strip()
                        if text and len(text) < 200 and text not in errors:
                            errors.append(text)
                except Exception:
                    pass
        except Exception:
            pass

        if errors:
            log.warning(f"[RESOLVER] Validation errors detected: {errors}")
        return errors

    # -- Screenshots ---------------------------------------------------

    def _screenshot(self, suffix: str):
        try:
            Path("screenshots/applications").mkdir(parents=True, exist_ok=True)
            ts = int(time.time() * 1000)
            path = f"screenshots/applications/resolver_{suffix}_{ts}.png"
            self.page.screenshot(path=path, full_page=False)
            self.screenshots.append(path)
        except Exception:
            pass
