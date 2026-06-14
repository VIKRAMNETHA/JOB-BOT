"""Job reasoner to evaluate job fit using an LLM."""

from typing import Dict, Any
from app.llm.local_llm import generate
from app.llm.prompts import JOB_REASONING_PROMPT
from app.utils.logger import log

def reason_job_fit(job: Dict[str, Any], profile: Dict[str, Any]) -> str:
	"""Generate a reasoning string for why a job is or isn't a good fit."""
	try:
		prompt = JOB_REASONING_PROMPT.format(
			title=job.get("title", ""),
			company=job.get("company", ""),
			location=job.get("location", ""),
			profile=str(profile),
		)
		response = generate(prompt, max_tokens=128)
		return response.strip()
	except Exception as exc:
		log.error(f"Job reasoning failed: {exc}")
		return "Unable to generate reasoning."