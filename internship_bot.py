"""Shared, safety-first helpers for the internship email bot."""
from __future__ import annotations

import csv
import os
import re
from datetime import datetime, timezone
from email.message import EmailMessage
from pathlib import Path
from typing import Iterable

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

ROOT = Path(__file__).resolve().parent
DEFAULT_CSV = ROOT / "professor_contacts_enriched_verified.csv"
DEFAULT_CV = ROOT / "Ayush_researh_cv.pdf"
DEFAULT_LOG = ROOT / "email_send_log.csv"
DEFAULT_OUTPUT = ROOT / "eml_output"
REQUIRED_COLUMNS = {
    "Professor Name", "Email", "research_focus", "paper_to_reference",
    "lab_or_group_name", "why_this_professor",
}
PLACEHOLDER_PATTERNS = (
    r"\bchoose\b", r"\bselect\b", r"\bconfirm\b", r"\bverify\b",
    r"\bto be added\b", r"\bTODO\b", r"\bTBD\b",
)
LOG_FIELDS = ["timestamp_utc", "professor_name", "email", "status", "details"]


class ContactValidationError(ValueError):
    pass


def load_contacts(csv_path: Path) -> list[dict[str, str]]:
    if not csv_path.is_file():
        raise FileNotFoundError(f"Contacts CSV not found: {csv_path}")
    with csv_path.open("r", newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        headers = set(reader.fieldnames or [])
        missing = REQUIRED_COLUMNS - headers
        if missing:
            raise ContactValidationError(
                "CSV is missing required columns: " + ", ".join(sorted(missing))
            )
        rows = []
        seen = set()
        for line_number, raw in enumerate(reader, start=2):
            row = {key: (value or "").strip() for key, value in raw.items() if key}
            name, address = row.get("Professor Name", ""), row.get("Email", "")
            if not name or not address:
                raise ContactValidationError(
                    f"Row {line_number}: professor name and email are required."
                )
            if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", address):
                raise ContactValidationError(
                    f"Row {line_number}: invalid email address for {name}: {address}"
                )
            normalized = address.casefold()
            if normalized in seen:
                raise ContactValidationError(
                    f"Row {line_number}: duplicate recipient address: {address}"
                )
            seen.add(normalized)
            rows.append(row)
    if not rows:
        raise ContactValidationError("The contacts CSV contains no data rows.")
    return rows


def has_placeholder(text: str) -> bool:
    return any(re.search(pattern, text, flags=re.IGNORECASE) for pattern in PLACEHOLDER_PATTERNS)


def validate_contact_for_sending(row: dict[str, str]) -> None:
    paper = row.get("paper_to_reference", "")
    if not paper or has_placeholder(paper):
        raise ContactValidationError(
            f"{row.get('Professor Name', 'Unknown')}: paper_to_reference is incomplete. "
            "Add a verified paper title or remove the paper-specific claim before sending."
        )
    if not row.get("why_this_professor", "").strip():
        raise ContactValidationError(
            f"{row.get('Professor Name', 'Unknown')}: why_this_professor is empty."
        )


def build_email(row: dict[str, str], sender: str, cv_path: Path) -> EmailMessage:
    validate_contact_for_sending(row)
    name = row["Professor Name"]
    email = row["Email"]
    # Keep the salutation conservative for multi-part names and avoid guessing a title.
    last_name = name.split()[-1]
    focus = row["research_focus"].strip().rstrip(".")
    paper = row["paper_to_reference"].strip()
    why = row["why_this_professor"].strip()
    subject = "Summer 2027 Undergraduate Research Internship – Computational Physics"

    body = f"""Dear Professor {last_name},

My name is Ayush Kumar Prajapati, and I am a B.Tech. student in Engineering Physics at the National Institute of Technology Hamirpur, India. I am writing to ask whether you might consider an undergraduate research intern in your group for Summer 2027.

My interests include computational condensed-matter physics, quantum many-body systems, quantum materials, and numerical methods. I was interested to read about your work on {paper}. {why}

My recent independent projects include:
- Machine learning for quantum materials: analyzed 93,902 entries from the JARVIS-DFT dataset and trained a Random Forest band-gap model (R² = 0.73).
- Transverse-field Ising model: implemented exact diagonalization to study energy spectra, gaps, magnetization, and spin correlations.
- Numerical quantum mechanics: developed finite-difference Schrödinger-equation solvers and performed grid-convergence analysis, including simulations of tunneling in double-well potentials.

I would appreciate the opportunity to contribute to a suitable project and learn from your group's research. I have attached my CV for context and would be glad to provide any further information.

Thank you for your time and consideration.

Best regards,
Ayush Kumar Prajapati
B.Tech. Engineering Physics
National Institute of Technology Hamirpur, India
Email: {sender}
GitHub: https://github.com/ay23-byte
LinkedIn: https://linkedin.com/in/ayush-prajapati-63a993314/
"""
    message = EmailMessage()
    message["From"] = sender
    message["To"] = email
    message["Subject"] = subject
    message.set_content(body)

    if not cv_path.is_file():
        raise FileNotFoundError(
            f"CV attachment not found: {cv_path}. Place your PDF there or pass --cv."
        )
    with cv_path.open("rb") as handle:
        message.add_attachment(
            handle.read(), maintype="application", subtype="pdf",
            filename="Ayush_Kumar_Prajapati_CV.pdf"
        )
    return message


def read_sent_addresses(log_path: Path) -> set[str]:
    if not log_path.is_file():
        return set()
    with log_path.open("r", newline="", encoding="utf-8-sig") as handle:
        return {
            (row.get("email") or "").strip().casefold()
            for row in csv.DictReader(handle)
            if (row.get("status") or "").strip().casefold() == "sent"
        }


def append_log(log_path: Path, name: str, email: str, status: str, details: str = "") -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    new_file = not log_path.exists()
    with log_path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=LOG_FIELDS)
        if new_file:
            writer.writeheader()
        writer.writerow({
            "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "professor_name": name, "email": email, "status": status, "details": details,
        })


def sender_address() -> str:
    address = os.getenv("EMAIL_ADDRESS", "").strip()
    if not address:
        raise RuntimeError("EMAIL_ADDRESS is not set. Copy .env.example to .env and configure it.")
    return address


def app_password() -> str:
    password = os.getenv("EMAIL_APP_PASSWORD", "").replace(" ", "").strip()
    if not password:
        raise RuntimeError("EMAIL_APP_PASSWORD is not set in your local .env file.")
    return password
