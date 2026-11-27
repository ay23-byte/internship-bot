#!/usr/bin/env python3
"""
Send personalized summer internship emails to professors via Gmail SMTP.
"""

import csv
import smtplib
import ssl
import time
from email.message import EmailMessage
from pathlib import Path

# ================== CONFIG ==================
GMAIL_USER = "ayush9838502403@gmail.com"
GMAIL_PASS = "lgqn rdzv kidp arir"  # 16-char App Password
CSV_PATH = Path(r"C:\Users\AYUSH\AppData\Local\hermes\attachments\professor_contacts_enriched_verified.csv")
CV_PATH = Path(r"C:\Users\AYUSH\AppData\Local\hermes\attachments\Ayush_researh_cv.pdf")
LOG_PATH = Path(r"C:\Users\AYUSH\AppData\Local\hermes\attachments\email_send_log.csv")
SKIP_NAMES = {"Ryotaro Arita", "Naoki Kawashima"}  # Already emailed
DELAY_SECONDS = 5  # Be polite to SMTP server
# ============================================
SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 587  # STARTTLS
SMTP_TIMEOUT = 30

def build_email(row: dict) -> EmailMessage:
    """Construct personalized email for one professor."""
    name = row["Professor Name"]
    email = row["Email"]
    paper = row["paper_to_reference"]
    lab = row["lab_or_group_name"]
    why = row["why_this_professor"]
    focus = row["research_focus"]

    # Extract last name
    last_name = name.split()[-1]

    subject = f"Summer 2027 Research Internship Inquiry – {focus}"

    body = f"""Dear Professor {last_name},

My name is Ayush Kumar Prajapati, and I am currently a third-year B.Tech. student in Engineering Physics at the National Institute of Technology Hamirpur, India. I am writing to express my interest in joining your research group as a summer research intern in 2027.

My research interests lie in computational condensed matter physics, quantum many-body systems, quantum materials, and numerical methods. I have been particularly interested in your group's research on {paper}, which closely connects with my academic interests.

Through my independent computational projects, I have gained experience in Python, NumPy, SciPy, and scientific computing. Some of my recent work includes:

- **Machine Learning for Quantum Materials:** Analyzed 93,902 materials from the JARVIS-DFT dataset and developed Random Forest models for band-gap prediction, achieving an R² of 0.73.
- **Transverse-Field Ising Model:** Implemented exact diagonalization of the many-body Hamiltonian to investigate energy spectra, energy gaps, magnetization, and spin-spin correlations.
- **Quantum Mechanics Solver:** Developed finite-difference numerical solvers for the Schrödinger equation and performed systematic grid-convergence analysis.
- **Quantum Tunneling:** Simulated symmetric double-well potentials and investigated tunneling behavior and energy splitting.

{why}

I would be grateful for the opportunity to contribute to your group's ongoing research and further develop my computational and theoretical physics skills under your guidance.

May I ask whether you are considering undergraduate research interns for Summer 2027? I would be happy to share further information or discuss potential research directions.

I have attached my CV for your consideration.

Thank you for your time and consideration. I look forward to hearing from you.

Best regards,

Ayush Kumar Prajapati
B.Tech. Engineering Physics (Third Year)
National Institute of Technology Hamirpur, India
Email: ayush9838502403@gmail.com
GitHub: https://github.com/ay23-byte
LinkedIn: https://linkedin.com/in/ayush-prajapati-63a993314/
"""

    msg = EmailMessage()
    msg["From"] = GMAIL_USER
    msg["To"] = email
    msg["Subject"] = subject
    msg.set_content(body)

    # Attach CV
    if CV_PATH.exists():
        with open(CV_PATH, "rb") as f:
            msg.add_attachment(
                f.read(),
                maintype="application",
                subtype="pdf",
                filename="Ayush_Kumar_Prajapati_CV.pdf"
            )
    return msg


def send_emails():
    # Read CSV
    with open(CSV_PATH, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    # Prepare log
    log_exists = LOG_PATH.exists()
    with open(LOG_PATH, "a", newline="", encoding="utf-8") as logf:
        log_writer = csv.writer(logf)
        if not log_exists:
            log_writer.writerow(["timestamp", "professor_name", "email", "status", "error"])

        # SMTP connection
        context = ssl.create_default_context()
        try:
            with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=SMTP_TIMEOUT) as server:
                server.starttls(context=context)
                server.login(GMAIL_USER, GMAIL_PASS)
                print("✓ Logged into Gmail SMTP")

                for row in rows:
                    name = row["Professor Name"]
                    email = row["Email"]

                    if name in SKIP_NAMES:
                        print(f"⏭ Skipping {name} (already emailed)")
                        log_writer.writerow([time.strftime("%Y-%m-%d %H:%M:%S"), name, email, "skipped", "already emailed"])
                        continue

                    try:
                        msg = build_email(row)
                        server.send_message(msg)
                        print(f"✓ Sent to {name} ({email})")
                        log_writer.writerow([time.strftime("%Y-%m-%d %H:%M:%S"), name, email, "sent", ""])
                    except Exception as e:
                        print(f"✗ Failed to send to {name} ({email}): {e}")
                        log_writer.writerow([time.strftime("%Y-%m-%d %H:%M:%S"), name, email, "failed", str(e)])

                    logf.flush()
                    time.sleep(DELAY_SECONDS)

        except smtplib.SMTPAuthenticationError as e:
            print("✗ SMTP Authentication failed.")
            print("  → This usually means you need a 16-char Gmail App Password (not your login password).")
            print("  → Enable 2FA → Google Account → Security → App passwords → Mail → Other → 'Internship Bot'")
            raise
        except Exception as e:
            print(f"✗ SMTP connection error: {e}")
            raise


if __name__ == "__main__":
    send_emails()
    print(f"\nDone. Log saved to {LOG_PATH}")