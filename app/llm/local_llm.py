"""Local LLM client stub (replace with actual LLM integration)."""

from typing import Dict, Any
from app.utils.logger import log

def generate(prompt: str, max_tokens: int = 256) -> str:
	"""Generate text from a prompt. Fallback stub when no LLM is configured."""
	log.debug(f"LLM prompt: {prompt[:100]}...")
	return "LLM not configured. Returning placeholder response."