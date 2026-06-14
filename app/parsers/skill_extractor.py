"""Skill extractor to identify technical skills in resume text."""

from typing import List

COMMON_SKILLS = {
	"python", "java", "javascript", "typescript", "c++", "c#", "go", "rust",
	"ruby", "php", "swift", "kotlin", "scala", "r", "matlab",
	"react", "angular", "vue", "svelte", "nextjs", "django", "flask", "fastapi",
	"spring", "express", "rails", "laravel",
	"sql", "postgresql", "mysql", "mongodb", "redis", "elasticsearch",
	"aws", "azure", "gcp", "docker", "kubernetes", "terraform", "ansible",
	"linux", "bash", "git", "ci/cd", "jenkins", "github actions",
	"machine learning", "deep learning", "nlp", "computer vision",
	"pandas", "numpy", "scikit-learn", "tensorflow", "pytorch",
	"data engineering", "etl", "spark", "hadoop", "kafka",
	"rest api", "graphql", "microservices", "serverless",
	"agile", "scrum", "jira", "confluence",
	"html", "css", "sass", "tailwind", "bootstrap",
	"nodejs", "react native", "flutter", "android", "ios",
	"playwright", "selenium", "cypress", "jest", "pytest",
	"tableau", "powerbi", "looker", "airflow", "dbt",
}

def extract_skills(text: str) -> List[str]:
	"""Extract known skills from text."""
	if not text:
		return []
	lower_text = text.lower()
	found = [skill for skill in COMMON_SKILLS if skill in lower_text]
	return found