import csv
import tempfile
import unittest
from pathlib import Path

from internship_bot import (
    ContactValidationError,
    build_email,
    load_contacts,
    matched_project,
    validate_contact_for_sending,
)
from send_internship_emails import get_plain_text_body, is_previously_contacted

VALID_ROW = {
    "Professor Name": "Test Professor",
    "Email": "professor@example.edu",
    "research_focus": "computational condensed matter physics; quantum magnetism; spin systems",
    "paper_to_reference": "A verified example paper title (2024).",
    "lab_or_group_name": "Theory Group",
    "why_this_professor": "The professor's research is relevant to my exact-diagonalization project.",
    "outreach_status": "approved",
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

    def test_rejects_address_with_multiple_header_recipients(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "contacts.csv"
            self.write_csv(path, [dict(VALID_ROW, Email="one@example.edu,other")])
            with self.assertRaisesRegex(ContactValidationError, "invalid email"):
                load_contacts(path)

    def test_blocks_placeholder_paper_reference(self):
        row = dict(VALID_ROW, paper_to_reference="Choose a recent paper and verify exact title")
        with self.assertRaisesRegex(ContactValidationError, "incomplete"):
            validate_contact_for_sending(row)

    def test_blocks_recipient_without_explicit_approval(self):
        for status in ("review_required", "do_not_contact", ""):
            with self.subTest(status=status):
                row = dict(VALID_ROW, outreach_status=status)
                with self.assertRaisesRegex(ContactValidationError, "not approved"):
                    validate_contact_for_sending(row)

    def test_rejects_unknown_outreach_status_in_csv(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "contacts.csv"
            self.write_csv(path, [dict(VALID_ROW, outreach_status="maybe")])
            with self.assertRaisesRegex(ContactValidationError, "invalid outreach_status"):
                load_contacts(path)

    def test_research_focus_selects_only_a_relevant_project(self):
        spin = matched_project(VALID_ROW)
        self.assertEqual(spin[0], "Transverse-field Ising model")
        materials = dict(VALID_ROW, research_focus="first-principles electronic structure and quantum materials")
        self.assertEqual(matched_project(materials)[0], "Machine learning for quantum materials")
        atomic = dict(VALID_ROW, research_focus="atomic-scale quantum mechanics")
        self.assertEqual(matched_project(atomic)[0], "Numerical quantum mechanics")

    def test_rejects_unmatched_research_focus(self):
        row = dict(VALID_ROW, research_focus="experimental photonics and optics")
        with self.assertRaisesRegex(ContactValidationError, "does not match"):
            matched_project(row)

    def test_previously_contacted_matches_email_local_part(self):
        self.assertTrue(is_previously_contacted("ryotaro.arita@phys.s.u-tokyo.ac.jp"))
        self.assertTrue(is_previously_contacted("kawashima@issp.u-tokyo.ac.jp"))
        self.assertFalse(is_previously_contacted("other.person@example.edu"))

    def test_email_is_personalized_to_group_paper_and_project(self):
        with tempfile.TemporaryDirectory() as directory:
            cv = Path(directory) / "cv.pdf"
            cv.write_bytes(b"%PDF-1.4 test")
            row = dict(VALID_ROW, lab_or_group_name="Quantum Theory Group")
            message = build_email(row, "student@gmail.com", cv)
            body = get_plain_text_body(message)
            self.assertIn("Dear Professor Professor", body)
            self.assertIn("Quantum Theory Group", body)
            self.assertIn("A verified example paper title (2024)", body)
            self.assertIn("Transverse-field Ising model", body)
            self.assertNotIn("Machine learning for quantum materials", body)
            self.assertTrue(message.is_multipart())

    def test_builds_message_with_cv_attachment(self):
        with tempfile.TemporaryDirectory() as directory:
            cv = Path(directory) / "cv.pdf"
            cv.write_bytes(b"%PDF-1.4 test")
            message = build_email(VALID_ROW, "student@gmail.com", cv)
            self.assertEqual(message["To"], VALID_ROW["Email"])
            self.assertIn("Summer 2027", message["Subject"])
            self.assertTrue(message.is_multipart())


class SendingSafetyTests(unittest.TestCase):
    def setUp(self):
        from unittest.mock import patch
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.csv = self.root / "contacts.csv"
        self.cv = self.root / "cv.pdf"
        self.log = self.root / "log.csv"
        self.cv.write_bytes(b"%PDF-1.4 test")
        with self.csv.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(VALID_ROW))
            writer.writeheader()
            writer.writerows([VALID_ROW, dict(VALID_ROW, **{
                "Professor Name": "Other Professor", "Email": "other@example.edu",
                "outreach_status": "review_required"
            })])
        self.environment = patch.dict("os.environ", {
            "EMAIL_ADDRESS": "student@gmail.com", "EMAIL_APP_PASSWORD": "test-password"
        })
        self.environment.start()
        self.addCleanup(self.environment.stop)

    def run_sender(self, *args):
        import send_internship_emails
        from unittest.mock import patch
        argv = ["sender", "--csv", str(self.csv), "--cv", str(self.cv), "--log", str(self.log), *args]
        with patch("sys.argv", argv):
            return send_internship_emails.main()

    def test_preview_never_connects(self):
        from unittest.mock import patch
        with patch("send_internship_emails.smtplib.SMTP_SSL") as smtp:
            self.assertEqual(self.run_sender(), 0)
            smtp.assert_not_called()

    def test_preview_blocks_unapproved_recipients(self):
        from unittest.mock import patch
        with patch("send_internship_emails.smtplib.SMTP_SSL") as smtp:
            self.assertEqual(self.run_sender("--recipient", "other@example.edu"), 0)
            smtp.assert_not_called()

    def test_send_flags_cannot_bypass_recipient_approval(self):
        from unittest.mock import patch
        with patch("send_internship_emails.smtplib.SMTP_SSL") as smtp:
            result = self.run_sender(
                "--send", "--confirm-send", "--recipient", "other@example.edu"
            )
            self.assertEqual(result, 1)
            smtp.assert_not_called()

    def test_requires_confirm_and_explicit_recipient(self):
        from unittest.mock import patch
        with patch("send_internship_emails.smtplib.SMTP_SSL") as smtp:
            for args in [("--send",), ("--send", "--confirm-send"),
                         ("--send", "--recipient", VALID_ROW["Email"])]:
                with self.subTest(args=args), self.assertRaises(SystemExit):
                    self.run_sender(*args)
            smtp.assert_not_called()

    def test_send_one_then_block_duplicate_with_mock_smtp_only(self):
        from unittest.mock import MagicMock, patch
        server = MagicMock()
        server.send_message.return_value = {}
        with patch("send_internship_emails.smtplib.SMTP_SSL") as smtp:
            smtp.return_value.__enter__.return_value = server
            args = ("--send", "--confirm-send", "--recipient", VALID_ROW["Email"])
            self.assertEqual(self.run_sender(*args), 0)
            self.assertEqual(self.run_sender(*args), 1)
            self.assertEqual(server.send_message.call_count, 1)
            self.assertEqual(str(server.send_message.call_args.args[0]["To"]), VALID_ROW["Email"])
            self.assertEqual(smtp.call_count, 1)
        with self.log.open() as handle:
            self.assertEqual([r["status"] for r in csv.DictReader(handle)], ["pending", "sent"])

    def test_uncertain_delivery_cannot_be_retried_with_mock_smtp_only(self):
        from unittest.mock import MagicMock, patch
        server = MagicMock()
        server.send_message.side_effect = OSError("connection lost")
        with patch("send_internship_emails.smtplib.SMTP_SSL") as smtp:
            smtp.return_value.__enter__.return_value = server
            args = ("--send", "--confirm-send", "--recipient", VALID_ROW["Email"])
            self.assertEqual(self.run_sender(*args), 1)
            self.assertEqual(self.run_sender(*args), 1)
            self.assertEqual(server.send_message.call_count, 1)
        with self.log.open() as handle:
            self.assertEqual([r["status"] for r in csv.DictReader(handle)], ["pending", "uncertain"])

    def test_pending_and_old_failures_block_retry(self):
        from internship_bot import append_log, read_sent_addresses
        append_log(self.log, "One", "one@example.edu", "pending")
        append_log(self.log, "Two", "two@example.edu", "failed")
        self.assertEqual(read_sent_addresses(self.log), {"one@example.edu", "two@example.edu"})

    def test_malformed_log_fails_closed(self):
        from internship_bot import read_sent_addresses
        self.log.write_text("email,status\nprofessor@example.edu,sent\n")
        with self.assertRaises(ContactValidationError):
            read_sent_addresses(self.log)

    def test_drafts_skip_unapproved_previously_contacted_and_attempted(self):
        import generate_eml_files
        from internship_bot import append_log
        from unittest.mock import patch
        with self.csv.open("a", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(VALID_ROW))
            writer.writerow(dict(VALID_ROW, **{
                "Professor Name": "Naoki Kawashima", "Email": "kawashima@issp.u-tokyo.ac.jp"
            }))
        append_log(self.log, "Test Professor", VALID_ROW["Email"], "sent")
        output = self.root / "drafts"
        with patch("sys.argv", ["drafts", "--csv", str(self.csv), "--cv", str(self.cv),
                                "--log", str(self.log), "--output", str(output)]):
            self.assertEqual(generate_eml_files.main(), 0)
        self.assertEqual(list(output.iterdir()), [])

    def test_lock_refuses_parallel_send(self):
        from internship_bot import sending_lock
        from unittest.mock import patch
        with sending_lock(self.log), patch("send_internship_emails.smtplib.SMTP_SSL") as smtp:
            with self.assertRaisesRegex(RuntimeError, "locked"):
                self.run_sender("--send", "--confirm-send", "--recipient", VALID_ROW["Email"])
            smtp.assert_not_called()


if __name__ == "__main__":
    unittest.main()
