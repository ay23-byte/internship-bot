#!/usr/bin/env python3
"""
Generate .eml files for each professor — open in Gmail and click Send.
"""

import csv
from email.message import EmailMessage
from email.generator import BytesGenerator
from pathlib import Path
import time

# ================== CONFIG ==================
CSV_PATH = Path(r"professor_contacts_enriched_verified.csv")
CV_PATH = Path(r"Ayush_researh_cv.pdf")
OUTPUT_DIR = Path(r"eml_output")
SKIP_NAMES = {"Ryotaro Arita", "Naoki Kawashima"}
# ============================================

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

def build_email(row: dict) -> EmailMessage:
    name = row["Professor Name"]
    email = row["Email"]
    paper = row["paper_to_reference"]
    lab = row["lab_or_group_name"]
    why = row["why_this_professor"]
    focus = row["research_focus"]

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
    msg["From"] = "ayush9838502403@gmail.com"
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


def generate_eml():
    with open(CSV_PATH, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    for row in rows:
        name = row["Professor Name"]
        email = row["Email"]

        if name in SKIP_NAMES:
            print(f"⏭ Skipping {name} (already emailed)")
            continue

        msg = build_email(row)
        safe_name = name.replace(" ", "_").replace(".", "").replace(",", "")
        filename = OUTPUT_DIR / f"{safe_name}.eml"

        with open(filename, "wb") as f:
            gen = BytesGenerator(f)
            gen.flatten(msg)

        print(f"✓ Generated {filename.name}")

    print(f"\nAll .eml files in: {OUTPUT_DIR}")
    print("Open each .eml in Gmail (drag into compose or double-click) → click Send.")


if __name__ == "__main__":
    generate_eml()