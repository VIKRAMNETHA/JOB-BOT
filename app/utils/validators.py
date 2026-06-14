"""Input validation utilities."""

import re
from typing import Optional

def is_valid_email(email: str) -> bool:
	"""Basic email validation."""
	if not email:
		return False
	pattern = r"^[\w\.-]+@[\w\.-]+\.\w+$"
	return re.match(pattern, email) is not None

def is_valid_url(url: str) -> bool:
	"""Basic URL validation."""
	if not url:
		return False
	return url.startswith("http://") or url.startswith("https://")

def is_non_empty_string(value: Optional[str]) -> bool:
	"""Check if a string is non-empty after stripping whitespace."""
	return isinstance(value, str) and bool(value.strip())