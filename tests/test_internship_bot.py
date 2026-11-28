import csv
import tempfile
import unittest
from pathlib import Path

from internship_bot import (
    ContactValidationError,
    build_email,
    load_contacts,
    validate_contact_for_sending,
)
from send_internship_emails import get_plain_text_body, is_previously_contacted

VALID_ROW = {
    "Professor Name": "Test Professor",
    "Email": "professor@example.edu",
    "research_focus": "computational condensed matter physics",
    "paper_to_reference": "A verified example paper title (2024).",
    "lab_or_group_name": "Theory Group",
    "why_this_professor": "Your work connects with my exact-diagonalization project.",
}


class InternshipBotTests(unittest.TestCase):
    def write_csv(self, path: Path, rows, bom=True):
        encoding = "utf-8-sig" if bom else "utf-8"
        with path.open("w", newline="", encoding=encoding) as handle:
            writer = csv.DictWriter(handle, fieldnames=list(VALID_ROW))
            writer.writeheader()
            writer.writerows(rows)

    def test_loads_excel_utf8_bom_csv(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "contacts.csv"
            self.write_csv(path, [VALID_ROW])
            rows = load_contacts(path)
            self.assertEqual(rows[0]["Professor Name"], "Test Professor")

    def test_rejects_duplicate_email_addresses(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "contacts.csv"
            second = dict(VALID_ROW, **{"Professor Name": "Another Professor"})
            self.write_csv(path, [VALID_ROW, second])
            with self.assertRaisesRegex(ContactValidationError, "duplicate recipient"):
                load_contacts(path)

    def test_blocks_placeholder_paper_reference(self):
        row = dict(VALID_ROW, paper_to_reference="Choose a recent paper and verify exact title")
        with self.assertRaisesRegex(ContactValidationError, "incomplete"):
            validate_contact_for_sending(row)

    def test_previously_contacted_matches_email_local_part(self):
        self.assertTrue(is_previously_contacted("ryotaro.arita@phys.s.u-tokyo.ac.jp"))
        self.assertTrue(is_previously_contacted("kawashima@issp.u-tokyo.ac.jp"))
        self.assertFalse(is_previously_contacted("other.person@example.edu"))

    def test_multipart_preview_extracts_plain_text_body(self):
        with tempfile.TemporaryDirectory() as directory:
            cv = Path(directory) / "cv.pdf"
            cv.write_bytes(b"%PDF-1.4 test")
            message = build_email(VALID_ROW, "student@gmail.com", cv)
            preview = get_plain_text_body(message)
            self.assertIn("Dear Professor Professor", preview)
            self.assertIn("Best regards", preview)

    def test_builds_message_with_cv_attachment(self):
        with tempfile.TemporaryDirectory() as directory:
            cv = Path(directory) / "cv.pdf"
            cv.write_bytes(b"%PDF-1.4 test")
            message = build_email(VALID_ROW, "student@gmail.com", cv)
            self.assertEqual(message["To"], VALID_ROW["Email"])
            self.assertIn("Summer 2027", message["Subject"])
            self.assertTrue(message.is_multipart())
            self.assertNotIn("2024)..", get_plain_text_body(message))


if __name__ == "__main__":
    unittest.main()
