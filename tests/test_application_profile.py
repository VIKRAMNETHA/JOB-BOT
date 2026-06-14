import sys
import unittest
from pathlib import Path

# Ensure project root is on sys.path for test discovery (same approach as other tests)
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.services.application_profile import (
    get_profile,
    classify_question,
    get_answer,
)


class TestApplicationProfile(unittest.TestCase):
    def test_profile_loaded(self):
        profile = get_profile()
        self.assertIn("skills", profile)
        self.assertIn("skill_experience", profile)

    def test_classify_experience(self):
        cat = classify_question("How many years of experience do you have in Python?")
        self.assertEqual(cat["category"], "A_experience")

    def test_get_answer_experience(self):
        res = get_answer("How many years of experience do you have in Python?")
        self.assertEqual(res["category"], "A_experience")
        self.assertTrue(res["resolved"])
        self.assertIn("python", res["source"].lower())

    def test_yes_no_relocation(self):
        res = get_answer("Are you willing to relocate?")
        self.assertEqual(res["category"], "B_yes_no")
        self.assertTrue(res["resolved"])
        self.assertIn(res["answer"], ["Yes", "No"])  # profile uses "Yes"

    def test_notice_period(self):
        res = get_answer("What is your notice period in days?")
        self.assertEqual(res["category"], "C_notice_period")
        self.assertEqual(res["answer"], str(get_profile().get("notice_period_days")))

    def test_links(self):
        res = get_answer("Please provide your GitHub link")
        self.assertEqual(res["category"], "E_links")
        self.assertTrue(res["resolved"])


if __name__ == "__main__":
    unittest.main()
