# Internship Bot

A small Python tool for preparing personalized undergraduate research-internship emails.

## Security first

- **Never commit your Gmail App Password.** Store it only in a local `.env` file.
- If an App Password was ever committed or exposed, revoke it in Google Account settings. Removing it from the latest file does not remove it from Git history.
- Keep your CV PDF local; it is ignored by Git.
- Review every generated email and recipient before sending. The tool does not send automatically.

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

Put your CV PDF in the project root as `Ayush_researh_cv.pdf`, or pass its location with `--cv`. Do not commit the PDF.

## Preview emails (default; no messages are sent)

```powershell
python send_internship_emails.py
```

The preview validates the CSV, checks for duplicate/previously sent addresses, requires a CV attachment, and blocks incomplete paper references.

## Generate .eml drafts

```powershell
python generate_eml_files.py
```

Drafts are written to the ignored `eml_output/` directory. Review each one manually.

## Send only after reviewing

```powershell
python send_internship_emails.py --send --confirm-send
```

Both flags are required for SMTP delivery. The sender uses Gmail SMTP over SSL (port 465) and reads credentials from the local `.env`. A CSV log records sent and failed attempts. Addresses already logged as sent are skipped on subsequent runs.

By default, Ryotaro Arita and Naoki Kawashima remain excluded because the previous script marked them as already contacted. Use `--include-previously-contacted` only if you have verified they should be contacted again.

## CSV requirements

The CSV is read with `utf-8-sig` to handle Excel's UTF-8 BOM. Required columns:

- `Professor Name`
- `Email`
- `research_focus`
- `paper_to_reference`
- `lab_or_group_name`
- `why_this_professor`

Replace placeholder paper instructions (for example, “choose a recent paper”) with an exact, verified title before sending.

## Important

The first send should be a small, manually reviewed test to an address you control. Do not bulk-send unsolicited messages. Follow each institution's contact guidance and respect any request not to be contacted.
