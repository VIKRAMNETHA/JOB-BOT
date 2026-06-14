"""Keyword extractor for job description and resume text."""

import re
from typing import List

def extract_keywords(text: str, top_n: int = 20) -> List[str]:
	"""Extract frequent meaningful keywords from text."""
	if not text:
		return []

	# Lowercase and tokenize
	words = re.findall(r"\b[a-zA-Z]{3,}\b", text.lower())

	# Common stopwords
	stopwords = {
		"the", "and", "for", "are", "but", "not", "you", "all", "can", "had",
		"her", "was", "one", "our", "out", "day", "get", "has", "him", "his",
		"how", "its", "may", "new", "now", "old", "see", "two", "way", "who",
		"boy", "did", "she", "use", "her", "now", "him", "than", "like", "time",
		"very", "when", "come", "here", "just", "like", "long", "make", "many",
		"over", "such", "take", "than", "them", "well", "were", "with", "have",
		"this", "will", "your", "from", "they", "know", "want", "been", "good",
		"much", "some", "would", "there", "could", "other", "after", "first",
		"never", "these", "think", "where", "being", "every", "great", "might",
		"shall", "still", "those", "while", "what", "said", "each", "which",
		"their", "said", "each", "which", "work", "also", "only", "most", "about",
	}

	filtered = [w for w in words if w not in stopwords]
	freq = {}
	for w in filtered:
		freq[w] = freq.get(w, 0) + 1

	# Return top N by frequency
	sorted_words = sorted(freq.items(), key=lambda x: x[1], reverse=True)
	return [w for w, _ in sorted_words[:top_n]]