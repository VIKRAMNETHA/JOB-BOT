from pathlib import Path
import os

try:
	from dotenv import load_dotenv
	BASE_DIR = Path(__file__).resolve().parent.parent.parent
	env_path = BASE_DIR / ".env"
	load_dotenv(dotenv_path=env_path)
except Exception:
	# python-dotenv not installed or .env not present — skip loading .env
	pass


class Settings:

	LINKEDIN_EMAIL = os.getenv("LINKEDIN_EMAIL")
	LINKEDIN_PASSWORD = os.getenv("LINKEDIN_PASSWORD")

	NAUKRI_EMAIL = os.getenv("NAUKRI_EMAIL")
	NAUKRI_PASSWORD = os.getenv("NAUKRI_PASSWORD")

	HEADLESS = os.getenv("HEADLESS", "false").lower() == "true"

	# ── Profile fields for form engine ─────────────────────────────────────
	FIRST_NAME = os.getenv("FIRST_NAME", "")
	LAST_NAME = os.getenv("LAST_NAME", "")
	EMAIL = os.getenv("EMAIL", os.getenv("LINKEDIN_EMAIL", ""))
	PHONE = os.getenv("PHONE", "")
	LOCATION = os.getenv("LOCATION", "")
	LINKEDIN_URL = os.getenv("LINKEDIN_URL", "")
	GITHUB_URL = os.getenv("GITHUB_URL", "")
	WEBSITE = os.getenv("WEBSITE", "")
	COVER_LETTER = os.getenv("COVER_LETTER", "")

	USER_NAME = os.getenv("USER_NAME", "Unknown")

	TARGET_ROLES = [
		x.strip()
		for x in os.getenv(
			"TARGET_ROLES",
			""
		).split(",")
		if x.strip()
	]

	TARGET_LOCATION = [
		x.strip()
		for x in os.getenv(
			"TARGET_LOCATION",
			""
		).split(",")
		if x.strip()
	]

	EXPERIENCE=os.getenv(
		"EXPERIENCE",
		"0"
	)

	RESUME_PATH = os.getenv(
		"RESUME_PATH",
		"resumes/VIKRAM_GUNTUKA_RESUME.pdf"
	)

	NOTICE_PERIOD = os.getenv(
		"NOTICE_PERIOD",
		"30"
	)

	CURRENT_CTC = os.getenv(
		"CURRENT_CTC",
		""
	)

	EXPECTED_CTC = os.getenv(
		"EXPECTED_CTC",
		""
	)

	TOTAL_EXPERIENCE = os.getenv(
		"TOTAL_EXPERIENCE",
		""
	)

	WORK_AUTHORIZATION = os.getenv(
		"WORK_AUTHORIZATION",
		""
	)

	RELOCATION = os.getenv(
		"RELOCATION",
		"yes"
	)

	SPONSORSHIP = os.getenv(
		"SPONSORSHIP",
		"no"
	)

	OLLAMA_URL = os.getenv(
		"OLLAMA_URL",
		"http://localhost:11434"
	)

	OLLAMA_MODEL = os.getenv(
		"OLLAMA_MODEL",
		"qwen3:8b"
	)

	# Toggle to enable/disable the deterministic, rule-based resolver
	# When True the QuestionResolver will be used to autofill form fields before any LLM fallback
	USE_DETERMINISTIC_RESOLVER = os.getenv("USE_DETERMINISTIC_RESOLVER", "true").lower() == "true"

	# Toggle to allow LLM fallbacks inside the resolver when deterministic rules fail
	# Set to false to prevent any LLM queries during automated runs
	ALLOW_LLM_FALLBACK = os.getenv("ALLOW_LLM_FALLBACK", "true").lower() == "true"


settings=Settings()