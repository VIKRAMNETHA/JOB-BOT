"""Prompt templates for LLM tasks."""

JOB_REASONING_PROMPT = """
You are a career advisor. Given the job details and candidate profile below,
provide a short reasoning (1-2 sentences) on whether this job is a good fit.

Job Title: {title}
Company: {company}
Location: {location}

Candidate Profile:
{profile}

Reasoning:
"""

RESUME_SUMMARY_PROMPT = """
Summarize the following resume in 3 bullet points highlighting key skills and experience.

Resume:
{text}

Summary:
"""