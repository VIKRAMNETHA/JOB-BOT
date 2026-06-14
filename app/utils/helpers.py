"""General helper utilities."""

import re
from typing import Dict, Any

def sanitize_filename(name: str) -> str:
	"""Remove characters unsafe for filenames."""
	return re.sub(r"[^\w\-_.]", "_", name)

def truncate_text(text: str, max_length: int = 200) -> str:
	"""Truncate text with ellipsis."""
	if not text or len(text) <= max_length:
		return text or ""
	return text[:max_length].rsplit(" ", 1)[0] + "..."

def deduplicate_dicts(items: list, key: str) -> list:
	"""Deduplicate a list of dicts by a given key."""
	seen = set()
	result = []
	for item in items:
		val = item.get(key)
		if val and val not in seen:
			seen.add(val)
			result.append(item)
	return result