"""Question Answerer — intelligent Q&A for job application forms.

Flow:
    1. Classify question into known category
    2. Known → deterministic answer from config
    3. Unknown → ask Ollama with rich context
    4. Ollama unavailable/failed → fallback to deterministic rules

Usage:
    from app.llm.question_answerer import QuestionAnswerer
    qa = QuestionAnswerer()
    result = qa.answer(question_text, field_type="dropdown", options=["Yes", "No"])
    # result = {"answer": "Yes", "source": "ollama", "model": "qwen3:8b"}
"""

from typing import Dict, Any, List, Optional
from app.utils.logger import log
from app.services.application_profile import get_answer, classify_question, get_profile
from app.llm.ollama_client import OllamaClient


class QuestionAnswerer:
    """Intelligent question answerer with deterministic + LLM hybrid approach."""

    def __init__(self, resume_text: str = "", job_description: str = ""):
        self.profile = get_profile()
        self.resume_text = resume_text
        self.job_description = job_description
        self.ollama = OllamaClient()
        self._ollama_available = None

    # -- Main Entry Point ----------------------------------------------

    def answer(self, question_text: str, field_type: str = "text",
               options: Optional[List[str]] = None,
               qtext_full: str = "") -> Dict[str, Any]:
        """Generate an answer for a job application question.

        Returns dict with keys: answer, source, model, confidence, error
        """
        log.info(f"[QA] ===== Question: '{question_text[:100]}...' =====")

        # STEP 1: Try deterministic answer first
        classification = classify_question(question_text)
        category = classification["category"]

        if category != "UNKNOWN":
            det_result = get_answer(question_text, category=category)
            if det_result.get("resolved") and det_result.get("answer"):
                log.info(f"[QA] DETERMINISTIC [{category}] -> '{det_result['answer']}'")
                return {
                    "answer": det_result["answer"],
                    "source": "deterministic",
                    "category": category,
                    "model": "",
                    "confidence": "high",
                    "error": "",
                }

        # STEP 2: Try generic field matching (phone, email, name, etc.)
        generic = self._generic_answer(question_text)
        if generic:
            log.info(f"[QA] GENERIC -> '{generic}'")
            return {
                "answer": generic,
                "source": "generic",
                "category": "GENERIC",
                "model": "",
                "confidence": "high",
                "error": "",
            }

        # STEP 3: Try Ollama for unknown / custom questions
        if options:
            ollama_result = self._ask_ollama_with_options(question_text, options)
        else:
            ollama_result = self._ask_ollama(question_text, field_type)

        if ollama_result.get("answer") and not ollama_result.get("error"):
            log.info(f"[QA] OLLAMA [{ollama_result.get('model')}] -> '{ollama_result['answer']}' ({ollama_result.get('response_time_ms', 0):.0f}ms)")
            return {
                "answer": ollama_result["answer"],
                "source": "ollama",
                "category": "UNKNOWN",
                "model": ollama_result.get("model", ""),
                "confidence": "medium",
                "error": "",
            }

        # STEP 4: Ultimate fallback — never block
        fallback = self._ultimate_fallback(question_text, field_type, options)
        log.info(f"[QA] FALLBACK -> '{fallback}'")
        return {
            "answer": fallback,
            "source": "fallback",
            "category": "UNKNOWN",
            "model": "",
            "confidence": "low",
            "error": ollama_result.get("error", "No answer available"),
        }

    # -- Ollama Integration --------------------------------------------

    def _ask_ollama(self, question: str, field_type: str) -> Dict[str, Any]:
        """Send question to Ollama with rich context."""
        if not self._check_ollama():
            return {"answer": "", "error": "Ollama not available"}

        system_prompt = self._build_system_prompt()
        user_prompt = self._build_user_prompt(question, field_type)

        return self.ollama.ask(user_prompt, system=system_prompt, temperature=0.3)

    def _ask_ollama_with_options(self, question: str, options: List[str]) -> Dict[str, Any]:
        """Ask Ollama to pick from dropdown options."""
        if not self._check_ollama():
            return {"answer": "", "error": "Ollama not available"}

        system_prompt = self._build_system_prompt()
        user_prompt = self._build_user_prompt(question, "dropdown")

        return self.ollama.ask_with_options(user_prompt, options, system=system_prompt)

    def _check_ollama(self) -> bool:
        """Lazy check Ollama availability."""
        if self._ollama_available is None:
            self._ollama_available = self.ollama.is_available()
        return self._ollama_available

    def _build_system_prompt(self) -> str:
        """Build system prompt with profile context."""
        skills = ", ".join(self.profile.get("skills", [])[:15])
        exp = self.profile.get("total_experience_years", 1.0)
        name = self.profile.get("full_name", "")
        location = self.profile.get("location", "")
        current_ctc = self.profile.get("current_ctc", "")
        expected_ctc = self.profile.get("expected_ctc", "")
        notice = self.profile.get("notice_period_days", 30)
        joining = self.profile.get("joining_preference", "Immediate")

        prompt = (
            "You are a job application assistant. Answer questions concisely and honestly. "
            "Use the applicant's profile information to generate accurate answers. "
            "Keep answers brief (1-2 sentences max for text, single word/number for forms). "
            "Never invent experience the applicant doesn't have.\n\n"
            f"Applicant Profile:\n"
            f"- Name: {name}\n"
            f"- Location: {location}\n"
            f"- Total Experience: {exp} years\n"
            f"- Skills: {skills}\n"
            f"- Current CTC: {current_ctc}\n"
            f"- Expected CTC: {expected_ctc}\n"
            f"- Notice Period: {notice} days\n"
            f"- Joining Preference: {joining}\n"
        )
        if self.resume_text:
            prompt += f"\nResume Summary:\n{self.resume_text[:2000]}\n"
        if self.job_description:
            prompt += f"\nJob Description:\n{self.job_description[:1000]}\n"
        return prompt

    def _build_user_prompt(self, question: str, field_type: str) -> str:
        """Build user prompt for a specific question."""
        type_hint = {
            "text": "Answer briefly (1-2 sentences).",
            "textarea": "Provide a concise 2-3 sentence answer.",
            "number": "Answer with a number only.",
            "dropdown": "Select the most appropriate option.",
            "radio": "Choose Yes or No as appropriate.",
            "checkbox": "Answer Yes if the applicant has this, No otherwise.",
        }.get(field_type, "Answer briefly.")

        return f"Question: {question}\n\n{type_hint}"

    # -- Fallbacks -----------------------------------------------------

    def _generic_answer(self, question_text: str) -> str:
        """Generic fallback for common field types."""
        text = question_text.lower()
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
        if "date of birth" in text or "dob" in text:
            return profile.get("date_of_birth", "")
        if "gender" in text:
            return profile.get("gender", "")
        return ""

    def _ultimate_fallback(self, question_text: str, field_type: str, options: Optional[List[str]]) -> str:
        """Never-fail fallback that returns a safe default."""
        text = question_text.lower()

        # If options provided, pick the safest one
        if options:
            safe_options = [o for o in options if o.lower() in ("yes", "no", "n/a", "not applicable", "immediate", "0", "1")]
            if safe_options:
                return safe_options[0]
            return options[0]  # Just pick first

        # Text field fallbacks
        if "experience" in text or "years" in text:
            return str(self.profile.get("total_experience_years", 1.0))
        if any(k in text for k in ["salary", "ctc", "compensation", "pay"]):
            return self.profile.get("expected_ctc", "")
        if any(k in text for k in ["notice", "joining", "availability", "start date"]):
            return self.profile.get("joining_preference", "Immediate")
        if any(k in text for k in ["authorized", "work authorization", "eligible", "visa"]):
            return self.profile.get("work_authorization", "Yes")
        if any(k in text for k in ["relocate", "relocation", "willing to move"]):
            return self.profile.get("relocation", "Yes")
        if any(k in text for k in ["remote", "work from home", "wfh"]):
            return self.profile.get("remote_work", "Yes")
        if any(k in text for k in ["sponsor", "visa sponsorship"]):
            return self.profile.get("sponsorship_required", "No")
        if any(k in text for k in ["interview", "available for interview"]):
            return self.profile.get("available_for_interview", "Yes")

        # Generic safe defaults
        if field_type == "radio":
            return "Yes"
        if field_type == "checkbox":
            return "No"  # Don't auto-check unknown checkboxes
        if field_type == "number":
            return "1"

        return "N/A"
