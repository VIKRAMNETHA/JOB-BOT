"""Tests for matching service."""

import unittest
from app.services.matching_service import compute_match_score, filter_matching_jobs

class TestMatchingService(unittest.TestCase):
    def test_compute_match_score_role_match(self):
        job = {"title": "Senior Python Developer", "location": "Remote"}
        profile = {"target_roles": ["Python"], "target_locations": ["Remote"], "experience": "5"}
        score = compute_match_score(job, profile)
        self.assertGreater(score, 0.0)

    def test_filter_matching_jobs(self):
        jobs = [
            {"title": "Python Developer", "location": "Remote", "source": "linkedin"},
            {"title": "Java Developer", "location": "Onsite", "source": "naukri"},
        ]
        profile = {"target_roles": ["Python"], "target_locations": ["Remote"], "experience": "3"}
        matched = filter_matching_jobs(jobs, profile, threshold=0.1)
        self.assertEqual(len(matched), 1)
        self.assertEqual(matched[0]["title"], "Python Developer")

if __name__ == "__main__":
    unittest.main()