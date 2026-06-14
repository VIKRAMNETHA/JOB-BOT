"""Dropdown Handler — human-like interaction for all dropdown types.

Workflow:
    1. Detect dropdown component
    2. Find and click dropdown arrow
    3. Wait for options to appear
    4. Read all visible options
    5. Match best option against expected answer
    6. Click the matched option
    7. Verify selection changed

Supports:
    - Native HTML <select>
    - LinkedIn custom dropdowns (artdeco-typeahead, artdeco-dropdown)
    - React dropdowns / comboboxes
    - Searchable dropdowns
    - Naukri custom dropdowns

Usage:
    from app.services.dropdown_handler import DropdownHandler
    handler = DropdownHandler(page)
    result = handler.fill_dropdown(element, desired_answer="Yes")
"""

import re
import time
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
from app.utils.logger import log


class DropdownHandler:
    """Handles all dropdown types with human-like interaction."""

    def __init__(self, page):
        self.page = page

    # -- Main Entry Point ----------------------------------------------

    def fill_dropdown(self, el, desired_answer: str) -> bool:
        """Fill a dropdown using human-like interaction.

        Returns True if selection was successful.
        """
        log.info("[DROPDOWN] === Starting dropdown fill ===")

        # STEP 1: Detect dropdown type
        dd_info = self._detect_dropdown(el)
        dd_type = dd_info["type"]
        log.info(f"[DROPDOWN] DROPDOWN FOUND — Type: {dd_type}")
        log.info(f"[DROPDOWN] Details: tag={dd_info['tag']}, role={dd_info['role']}, "
                 f"aria-expanded={dd_info['aria_expanded']}, class={dd_info['class'][:80]}")

        # Screenshot before any interaction
        self._screenshot(f"dropdown_before_{dd_type}")

        # STEP 2: Handle native <select> differently
        if dd_type == "native_select":
            log.info("[DROPDOWN] Native <select> detected — using direct option selection")
            result = self._fill_native_select(el, desired_answer)
            self._screenshot(f"dropdown_after_{dd_type}")
            return result

        # STEP 3: Find and click dropdown arrow/trigger
        arrow = self._find_dropdown_arrow(el, dd_info)
        if not arrow:
            log.warning("[DROPDOWN] Could not find dropdown arrow/trigger")
            self._screenshot(f"dropdown_no_arrow_{dd_type}")
            return False

        log.info("[DROPDOWN] ARROW FOUND — clicking to open dropdown")
        try:
            arrow.click(force=True)
            log.info("[DROPDOWN] ARROW CLICKED")
        except Exception as exc:
            log.warning(f"[DROPDOWN] Arrow click failed: {exc}")
            # Fallback: click the element itself
            try:
                el.click(force=True)
                log.info("[DROPDOWN] Clicked element itself as fallback")
            except Exception:
                return False

        # Screenshot after clicking arrow
        self._screenshot(f"dropdown_arrow_clicked_{dd_type}")

        # STEP 4: Wait for options to appear
        options = self._wait_for_options(dd_type)
        if not options:
            log.warning("[DROPDOWN] No options appeared after clicking arrow")
            self._try_close_dropdown()
            return False

        # STEP 5: Read and log all options
        option_texts = self._read_options(options)
        log.info(f"[DROPDOWN] OPTIONS FOUND — {len(option_texts)} options:")
        for i, txt in enumerate(option_texts[:20], 1):
            log.info(f"  Option {i}: '{txt}'")

        # STEP 6: Match best option
        best_match = self._match_option(option_texts, desired_answer)
        if best_match is None:
            log.warning(f"[DROPDOWN] No matching option found for '{desired_answer}'")
            self._try_close_dropdown()
            return False

        best_index, best_text = best_match
        log.info(f"[DROPDOWN] Best match: '{best_text}' (index {best_index})")

        # STEP 7: Click the matched option
        try:
            matched_el = options[best_index]
            matched_el.click(force=True)
            log.info(f"[DROPDOWN] OPTION SELECTED: '{best_text}'")
        except Exception as exc:
            log.warning(f"[DROPDOWN] Option click failed: {exc}")
            self._try_close_dropdown()
            return False

        # Wait for selection to register
        self.page.wait_for_timeout(800)

        # STEP 8: Verify selection
        verified = self._verify_selection(el, best_text, desired_answer)
        if verified:
            log.info("[DROPDOWN] SELECTION VERIFIED ✓")
        else:
            log.warning("[DROPDOWN] SELECTION NOT VERIFIED — may need retry")

        # Final screenshot
        self._screenshot(f"dropdown_after_{dd_type}")
        return verified

    # -- Detection -----------------------------------------------------

    def _detect_dropdown(self, el) -> Dict[str, Any]:
        """Inspect element and determine dropdown type."""
        info = {
            "type": "unknown",
            "tag": "",
            "role": "",
            "class": "",
            "aria_label": "",
            "aria_expanded": "",
            "aria_controls": "",
            "aria_haspopup": "",
            "id": "",
            "outerHTML": "",
        }
        try:
            info["tag"] = el.evaluate("el => el.tagName.toLowerCase()") or ""
            info["role"] = el.get_attribute("role") or ""
            info["class"] = el.get_attribute("class") or ""
            info["aria_label"] = el.get_attribute("aria-label") or ""
            info["aria_expanded"] = el.get_attribute("aria-expanded") or ""
            info["aria_controls"] = el.get_attribute("aria-controls") or ""
            info["aria_haspopup"] = el.get_attribute("aria-haspopup") or ""
            info["id"] = el.get_attribute("id") or ""
            info["outerHTML"] = el.evaluate("el => el.outerHTML.substring(0, 1500)") or ""
        except Exception:
            pass

        tag = info["tag"]
        role = info["role"]
        classes = info["class"].lower()

        # Categorize
        if tag == "select":
            info["type"] = "native_select"
        elif role == "combobox":
            info["type"] = "combobox"
        elif any(c in classes for c in ["artdeco-typeahead", "artdeco-dropdown"]):
            info["type"] = "linkedin_custom"
        elif "jobs-easy-apply-dropdown" in classes:
            info["type"] = "linkedin_jobs_dropdown"
        elif "fb-dropdown" in classes or "naukri" in classes:
            info["type"] = "naukri_custom"
        elif role in ("listbox", "menu"):
            info["type"] = "react_listbox"
        elif tag == "input" and ("search" in classes or "autocomplete" in classes):
            info["type"] = "searchable_input"
        elif tag == "div" and ("dropdown" in classes or "select" in classes):
            info["type"] = "generic_custom"
        else:
            info["type"] = "generic_custom"

        return info

    # -- Arrow / Trigger Finder ----------------------------------------

    def _find_dropdown_arrow(self, el, dd_info: Dict[str, Any]) -> Optional[Any]:
        """Find the clickable dropdown arrow or trigger element."""
        # Strategy 1: The element itself if it's clickable
        try:
            if el.is_enabled():
                return el
        except Exception:
            pass

        # Strategy 2: Look for arrow icons inside the element's container
        try:
            parent = el.evaluate("el => el.closest('div, li, fieldset')")
            if parent:
                # SVG arrows / chevrons
                arrow_selectors = [
                    "svg",
                    "[class*='arrow']",
                    "[class*='chevron']",
                    "[class*='caret']",
                    "[class*='icon']",
                    "button[class*='dropdown']",
                    "button[aria-expanded]",
                ]
                for sel in arrow_selectors:
                    try:
                        arrows = self.page.locator(sel).all()
                        for arrow in arrows:
                            try:
                                if arrow.is_visible():
                                    # Check if arrow is near our dropdown
                                    arrow_parent = arrow.evaluate("el => el.closest('div, li, fieldset')")
                                    if arrow_parent == parent:
                                        return arrow
                            except Exception:
                                continue
                    except Exception:
                        continue
        except Exception:
            pass

        # Strategy 3: Look for aria-expanded toggle within same container
        try:
            container = el.evaluate("el => el.closest('[class*=dropdown], [class*=select], div')")
            if container:
                toggles = self.page.locator("[aria-expanded]").all()
                for t in toggles:
                    try:
                        if t.is_visible():
                            t_parent = t.evaluate("el => el.closest('div, li, fieldset')")
                            if t_parent == container:
                                return t
                    except Exception:
                        continue
        except Exception:
            pass

        # Strategy 4: LinkedIn-specific — the artdeco-typeahead__toggle-artdeco-typeahead__trigger
        try:
            linkedin_toggle = el.locator(".artdeco-typeahead__toggle-artdeco-typeahead__trigger, .artdeco-typeahead__toggle").first
            if linkedin_toggle.count() and linkedin_toggle.is_visible():
                return linkedin_toggle
        except Exception:
            pass

        # Strategy 5: Fallback — return the element itself
        return el

    # -- Option Discovery ----------------------------------------------

    def _wait_for_options(self, dd_type: str) -> List[Any]:
        """Wait for dropdown options to appear and return them."""
        self.page.wait_for_timeout(600)

        option_selectors = [
            "[role='option']",
            "[role='listbox'] [role='option']",
            "[data-test-select-menu-option]",
            ".artdeco-dropdown__item",
            ".jobs-easy-apply-dropdown-option",
            ".artdeco-typeahead__option",
            "[class*='dropdown-option']",
            "[class*='dropdown-item']",
            "[class*='select-option']",
            "li[role='option']",
            "ul li",
        ]

        for attempt in range(3):
            for sel in option_selectors:
                try:
                    options = self.page.locator(sel).all()
                    visible_options = [o for o in options if o.is_visible()]
                    if len(visible_options) >= 2:
                        log.info(f"[DROPDOWN] Found {len(visible_options)} options via '{sel}'")
                        return visible_options
                except Exception:
                    continue
            self.page.wait_for_timeout(400)

        # For searchable inputs, options might be inside the input's dropdown
        log.warning("[DROPDOWN] No options found via standard selectors")
        return []

    def _read_options(self, options: List[Any]) -> List[str]:
        """Read text from all option elements."""
        texts = []
        for opt in options:
            try:
                txt = (opt.inner_text() or "").strip()
                if txt:
                    texts.append(txt)
            except Exception:
                pass
        return texts

    # -- Option Matching -----------------------------------------------

    def _match_option(self, option_texts: List[str], desired: str) -> Optional[Tuple[int, str]]:
        """Find the best matching option for the desired answer.

        Returns (index, matched_text) or None.
        """
        desired_lower = desired.lower().strip()

        # Strategy 1: Exact match
        for i, txt in enumerate(option_texts):
            if txt.lower().strip() == desired_lower:
                return (i, txt)

        # Strategy 2: Contains match
        for i, txt in enumerate(option_texts):
            if desired_lower in txt.lower():
                return (i, txt)

        # Strategy 3: Numeric range matching
        try:
            v = float(desired_lower)
            for i, txt in enumerate(option_texts):
                txt_lower = txt.lower()
                # Match "1-2 years", "1 to 2", "1 – 2"
                m = re.search(r"(\d+(?:\.\d+)?)\s*[-–to]+\s*(\d+(?:\.\d+)?)", txt_lower)
                if m:
                    low, high = float(m.group(1)), float(m.group(2))
                    if low <= v <= high:
                        return (i, txt)
                # Match "2+" or "2+ years"
                m2 = re.search(r"(\d+(?:\.\d+)?)\+", txt_lower)
                if m2:
                    threshold = float(m2.group(1))
                    if v >= threshold:
                        return (i, txt)
                # Match exact number
                m3 = re.search(r"(\d+(?:\.\d+)?)", txt_lower)
                if m3:
                    num = float(m3.group(1))
                    if abs(v - num) < 0.5:
                        return (i, txt)
        except ValueError:
            pass

        # Strategy 4: Yes/No matching
        if desired_lower in ("yes", "y", "true", "1"):
            for i, txt in enumerate(option_texts):
                if txt.lower().strip() in ("yes", "y", "true", "1"):
                    return (i, txt)
        if desired_lower in ("no", "n", "false", "0"):
            for i, txt in enumerate(option_texts):
                if txt.lower().strip() in ("no", "n", "false", "0"):
                    return (i, txt)

        # Strategy 5: Notice period / joining date
        if "immediate" in desired_lower:
            for i, txt in enumerate(option_texts):
                if "immediate" in txt.lower():
                    return (i, txt)
        if "day" in desired_lower or any(c.isdigit() for c in desired_lower):
            for i, txt in enumerate(option_texts):
                if desired_lower in txt.lower():
                    return (i, txt)

        # Strategy 6: Ask Ollama to pick from available options
        if option_texts:
            try:
                from app.llm.question_answerer import QuestionAnswerer
                qa = QuestionAnswerer()
                result = qa.answer(desired, field_type="dropdown", options=option_texts)
                llm_answer = result.get("answer", "").strip()
                if llm_answer:
                    log.info(f"[DROPDOWN] LLM selected: '{llm_answer}' from {option_texts}")
                    # Find the matching option
                    for i, txt in enumerate(option_texts):
                        if txt.lower() == llm_answer.lower() or llm_answer.lower() in txt.lower():
                            return (i, txt)
                    # If LLM gave an exact answer not in options, we can't use it
            except Exception as exc:
                log.debug(f"[DROPDOWN] LLM option matching failed: {exc}")

        return None

    # -- Verification --------------------------------------------------

    def _verify_selection(self, el, selected_text: str, desired: str) -> bool:
        """Verify that the dropdown now shows the selected value."""
        try:
            # Method 1: Check element's value or text
            current = ""
            try:
                current = el.input_value() or ""
            except Exception:
                pass
            if not current:
                try:
                    current = el.inner_text() or ""
                except Exception:
                    pass
            if not current:
                try:
                    current = el.get_attribute("value") or ""
                except Exception:
                    pass

            current_lower = current.lower().strip()
            desired_lower = desired.lower().strip()

            if current_lower == desired_lower or desired_lower in current_lower:
                return True
            if selected_text.lower() in current_lower:
                return True

            # Method 2: For LinkedIn typeahead, check the displayed text
            try:
                display = el.evaluate("el => el.closest('div')?.querySelector('[class*=selected], [class*=value]')?.innerText || ''")
                if display and (desired_lower in display.lower() or selected_text.lower() in display.lower()):
                    return True
            except Exception:
                pass

            # Method 3: Check aria-label
            try:
                aria = el.get_attribute("aria-label") or ""
                if desired_lower in aria.lower():
                    return True
            except Exception:
                pass

        except Exception:
            pass

        return False

    # -- Native Select -------------------------------------------------

    def _fill_native_select(self, el, answer: str) -> bool:
        """Fill a native HTML <select> element."""
        try:
            options = el.locator("option").all()
            option_texts = [(opt.inner_text() or "").strip() for opt in options]

            log.info(f"[DROPDOWN] Native select options: {option_texts}")

            best = self._match_option(option_texts, answer)
            if best:
                idx, txt = best
                options[idx].evaluate("opt => opt.selected = true")
                el.evaluate("sel => sel.dispatchEvent(new Event('change', {bubbles: true}))")
                log.info(f"[DROPDOWN] Native select: selected '{txt}'")
                return True

            # Direct fallback
            ans_lower = answer.lower().strip()
            for opt in options:
                txt = (opt.inner_text() or "").strip().lower()
                val = (opt.get_attribute("value") or "").strip().lower()
                if ans_lower == txt or ans_lower == val:
                    opt.evaluate("opt => opt.selected = true")
                    el.evaluate("sel => sel.dispatchEvent(new Event('change', {bubbles: true}))")
                    return True

        except Exception as exc:
            log.warning(f"[DROPDOWN] Native select fill error: {exc}")
        return False

    # -- Helpers ---------------------------------------------------------

    def _try_close_dropdown(self):
        """Press Escape to close any open dropdown."""
        try:
            self.page.keyboard.press("Escape")
        except Exception:
            pass

    def _screenshot(self, suffix: str):
        try:
            Path("screenshots/applications").mkdir(parents=True, exist_ok=True)
            ts = int(time.time() * 1000)
            path = f"screenshots/applications/dropdown_{suffix}_{ts}.png"
            self.page.screenshot(path=path, full_page=False)
        except Exception:
            pass
