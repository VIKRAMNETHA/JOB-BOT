"""Resume parser to extract text from PDF files."""

from pathlib import Path
from typing import Dict, Any
from app.utils.logger import log

def parse_resume(pdf_path: str) -> Dict[str, Any]:
	"""Extract text from a PDF resume."""
	result = {"text": "", "pages": 0, "error": None}
	path = Path(pdf_path)
	if not path.exists():
		result["error"] = f"File not found: {pdf_path}"
		log.error(result["error"])
		return result

	try:
		from PyPDF2 import PdfReader
		reader = PdfReader(str(path))
		result["pages"] = len(reader.pages)
		result["text"] = "\n".join([page.extract_text() or "" for page in reader.pages])
		log.info(f"Parsed resume: {pdf_path} ({result['pages']} pages)")
	except Exception as exc:
		result["error"] = str(exc)
		log.error(f"Failed to parse resume: {exc}")

	return result