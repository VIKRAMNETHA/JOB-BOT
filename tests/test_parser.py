"""Tests for resume parser and profile builder."""

import sys
import types
import unittest
from unittest.mock import patch, MagicMock
from app.parsers.resume_parser import parse_resume
from app.parsers.profile_builder import build_profile

# Inject a fake PyPDF2 module so patches resolve when PyPDF2 is not installed.
if "PyPDF2" not in sys.modules:
    fake_pypdf2 = types.ModuleType("PyPDF2")
    fake_pypdf2.PdfReader = MagicMock
    sys.modules["PyPDF2"] = fake_pypdf2

class TestResumeParser(unittest.TestCase):
    @patch("app.parsers.resume_parser.Path.exists")
    @patch("PyPDF2.PdfReader")
    def test_parse_resume(self, mock_reader_class, mock_exists):
        mock_exists.return_value = True
        mock_reader = MagicMock()
        mock_reader.pages = [MagicMock(extract_text=lambda: "Python JavaScript AWS")]
        mock_reader_class.return_value = mock_reader

        result = parse_resume("fake_resume.pdf")
        self.assertIn("Python", result["text"])
        self.assertEqual(result["pages"], 1)
        self.assertIsNone(result["error"])

    def test_parse_resume_missing_file(self):
        result = parse_resume("nonexistent.pdf")
        self.assertIsNotNone(result["error"])

class TestProfileBuilder(unittest.TestCase):
    def test_build_profile(self):
        with patch("app.parsers.profile_builder.settings.USER_NAME", "Test User"):
            profile = build_profile("Python Django SQL")
            self.assertEqual(profile["name"], "Test User")
            self.assertIn("python", profile["skills"])

if __name__ == "__main__":
    unittest.main()