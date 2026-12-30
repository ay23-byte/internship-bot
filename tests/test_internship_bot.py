import csv
import tempfile
import unittest
from pathlib import Path

from internship_bot import (
    DEFAULT_CSV,
    PERMANENTLY_BLOCKED_EMAILS,
    ContactValidationError,
    build_email,
    is_permanently_blocked,
    is_previously_contacted,
    load_contacts,
    matched_project,
    validate_contact_for_sending,
)
from send_internship_emails import get_plain_text_body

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

    def test_permanently_blocked_stays_blocked_when_approved(self):
        for address in sorted(PERMANENTLY_BLOCKED_EMAILS):
            with self.subTest(address=address):
                row = dict(VALID_ROW, Email=address, outreach_status="approved")
                self.assertTrue(is_permanently_blocked(address))
                with self.assertRaisesRegex(ContactValidationError, "permanently blocked"):
                    validate_contact_for_sending(row)
        # An alias address for an already-contacted person is blocked too.
        self.assertTrue(is_permanently_blocked("kawashima@somewhere-else.example"))

    def test_shipped_csv_is_loadable_and_fully_blocked(self):
        rows = load_contacts(DEFAULT_CSV)
        self.assertEqual(len(rows), 8)
        for row in rows:
            with self.subTest(email=row["Email"]):
                self.assertEqual(row["outreach_status"], "do_not_contact")
                self.assertTrue(is_permanently_blocked(row["Email"]))
                with self.assertRaisesRegex(ContactValidationError, "permanently blocked"):
                    validate_contact_for_sending(dict(row, outreach_status="approved"))

    def test_rejects_row_with_extra_unquoted_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "contacts.csv"
            header = ",".join(VALID_ROW)
            values = ",".join(VALID_ROW.values())
            path.write_text(f"{header}\n{values},unexpected\n", encoding="utf-8")
            with self.assertRaisesRegex(ContactValidationError, "wrong number of fields"):
                load_contacts(path)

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

    def run_sender(self, *args):
        import send_internship_emails
        from unittest.mock import patch
        argv = ["sender", "--csv", str(self.csv), "--cv", str(self.cv), "--log", str(self.log), *args]
        with patch("sys.argv", argv):
            return send_internship_emails.main()

    def write_log(self, entries):
        with self.log.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=[
                "timestamp_utc", "professor_name", "email", "status", "details",
            ])
            writer.writeheader()
            for name, email, status in entries:
                writer.writerow({
                    "timestamp_utc": "2026-01-01T00:00:00+00:00",
                    "professor_name": name, "email": email, "status": status, "details": "",
                })

    def write_only_blocked_approved_csv(self):
        blocked = dict(VALID_ROW, **{
            "Professor Name": "Synge Todo",
            "Email": "wistaria@phys.s.u-tokyo.ac.jp",
            "outreach_status": "approved",
        })
        with self.csv.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(VALID_ROW))
            writer.writeheader()
            writer.writerow(blocked)
        return blocked["Email"]

    def test_preview_never_connects_or_sends(self):
        self.assertEqual(self.run_sender(), 0)
        self.assertFalse(self.log.exists())

    def test_preview_blocks_unapproved_recipients(self):
        self.assertEqual(self.run_sender("--recipient", "other@example.edu"), 0)
        self.assertFalse(self.log.exists())

    def test_send_flag_is_rejected(self):
        with self.assertRaises(SystemExit):
            self.run_sender("--send")

    def test_confirm_send_flag_is_rejected(self):
        with self.assertRaises(SystemExit):
            self.run_sender("--confirm-send")

    def test_send_with_confirm_and_recipient_is_rejected(self):
        with self.assertRaises(SystemExit):
            self.run_sender(
                "--send", "--confirm-send", "--recipient", VALID_ROW["Email"]
            )

    def test_send_flags_cannot_bypass_recipient_approval(self):
        with self.assertRaises(SystemExit):
            self.run_sender(
                "--send", "--confirm-send", "--recipient", "other@example.edu"
            )

    def test_no_send_leaves_no_log_write(self):
        self.run_sender("--recipient", VALID_ROW["Email"])
        self.assertFalse(self.log.exists())

    def test_pending_and_old_failures_block_retry(self):
        from internship_bot import read_sent_addresses
        self.write_log([
            ("One", "one@example.edu", "pending"),
            ("Two", "two@example.edu", "failed"),
        ])
        self.assertEqual(read_sent_addresses(self.log), {"one@example.edu", "two@example.edu"})

    def test_malformed_log_fails_closed(self):
        from internship_bot import read_sent_addresses
        self.log.write_text("email,status\nprofessor@example.edu,sent\n")
        with self.assertRaises(ContactValidationError):
            read_sent_addresses(self.log)

    def test_no_draft_file_generation_exists(self):
        # Draft (.eml) generation was removed entirely: no script in the
        # repository can write a sendable message file for anyone.
        root = Path(__file__).resolve().parent.parent
        self.assertFalse((root / "generate_eml_files.py").exists())
        for filename in ("internship_bot.py", "send_internship_emails.py"):
            source = (root / filename).read_text(encoding="utf-8")
            self.assertNotIn("BytesGenerator", source, filename)
            self.assertNotIn(".eml", source, filename)

    def test_include_previously_contacted_flag_no_longer_exists(self):
        with self.assertRaises(SystemExit):
            self.run_sender("--include-previously-contacted")

    def test_preview_reports_permanently_blocked_even_if_approved(self):
        import contextlib
        import io
        blocked_email = self.write_only_blocked_approved_csv()
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(self.run_sender("--recipient", blocked_email), 0)
        self.assertIn("PERMANENTLY BLOCKED", output.getvalue())
        self.assertFalse(self.log.exists())

    def test_no_sending_scaffolding_remains(self):
        import internship_bot
        for name in ("app_password", "sending_lock", "append_log", "sender_address"):
            self.assertFalse(hasattr(internship_bot, name), name)
        root = Path(__file__).resolve().parent.parent
        for filename in ("internship_bot.py", "send_internship_emails.py"):
            source = (root / filename).read_text(encoding="utf-8")
            self.assertNotIn("smtplib", source, filename)
            self.assertNotIn("EMAIL_APP_PASSWORD", source, filename)


if __name__ == "__main__":
    unittest.main()
