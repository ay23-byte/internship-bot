# Internship Bot

A small Python tool for preparing individually tailored undergraduate research-internship emails.

## Safety and recipient approval

- **No recipient is eligible for a draft or send unless its CSV row explicitly says `outreach_status=approved`.**
- The committed contact list is deliberately marked `review_required` because the repository cannot prove from stored data alone that each professor is currently the right recipient or that each address is still the correct official contact.
- Before approving a row, manually verify the professor's current position, research group, research fit for your actual projects, and email address on the institution's official website. Do not approve a row based only on a matching keyword or a plausible-looking address.
- Use `do_not_contact` for recipients who are irrelevant, have asked not to be contacted, or should otherwise be excluded.
- Review each generated email and CV attachment. The sender never sends a batch.

## Setup (Windows PowerShell)

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env` locally:

```env
EMAIL_ADDRESS=your_gmail_address@gmail.com
EMAIL_APP_PASSWORD=your_google_app_password
```

Put your CV PDF in the project root as `Ayush_researh_cv.pdf`, or pass its location with `--cv`. Never commit the PDF or app password.

## Approve a recipient

Open `professor_contacts_enriched_verified.csv`. Change exactly one row's `outreach_status` from `review_required` to `approved` only after completing the manual official-source checks above. The allowed values are:

- `review_required`: blocked; default for all current contacts.
- `approved`: eligible for preview/draft and, after a separate explicit send command, one email.
- `do_not_contact`: permanently blocked unless deliberately changed after review.

The bot does not infer approval from research keywords. An unapproved row cannot be used to build an email.

## Preview (no messages are sent)

```powershell
python send_internship_emails.py --recipient professor@example.edu
```

Preview one exact recipient at a time. Unapproved contacts are reported as blocked. The preview path does not open an SMTP connection.

## Generate drafts

```powershell
python generate_eml_files.py
```

Only approved, eligible contacts can produce drafts. Generated `.eml` files are local artifacts and are ignored by Git. Do not share or send them without reviewing the address, research match, paper citation, wording and attachment.

## Send only after reviewing

```powershell
python send_internship_emails.py --recipient professor@example.edu --send --confirm-send
```

Both flags and one exact approved recipient from the CSV are required. Each run sends at most one email. The sender uses Gmail SMTP over SSL (port 465) and reads credentials from the local `.env`.

The local CSV log records a pending attempt before sending. All previously attempted addresses (including failed attempts and uncertain deliveries) are blocked from automatic retry. If delivery is uncertain, check Gmail Sent Mail before manually reconciling the log. Keep and back up the same log across runs. A lock next to the log prevents simultaneous senders using that log.

The historical exclusions for Ryotaro Arita and Naoki Kawashima remain in place. Do not use `--include-previously-contacted` unless you have personally verified that a new contact is appropriate.

## How personalization works

The message references the selected paper and lab/group from the contact row and includes only one project selected from the stored research-focus category:
- quantum magnetism, spin systems, many-body methods, Monte Carlo or tensor networks → transverse-field Ising exact-diagonalization project;
- first-principles, DFT, electronic structure or computational materials → JARVIS-DFT materials project;
- atomic-scale or quantum-mechanics focus → numerical quantum-mechanics project.

If a research focus cannot be matched conservatively, the contact is blocked and remains subject to manual review. This is a drafting aid, not an independent verification of a professor's identity, current role, publication or email address.

## Tests

```powershell
python -m unittest discover -s tests -v
```

All SMTP behavior in tests is mocked. Tests must never contact a real mail server or deliver real email.
