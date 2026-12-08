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

The preview validates the CSV, checks for duplicate/previously attempted addresses, requires a CV attachment, and blocks incomplete paper references. To preview just one recipient, add `--recipient professor@example.edu`.

## Generate .eml drafts

```powershell
python generate_eml_files.py
```

Drafts are written to `eml_output/`, which is ignored for new files. Existing tracked drafts may be old: review their recipients and content before opening or sending them. Draft generation skips addresses in the sending log and the configured previously contacted addresses.

## Send only after reviewing

```powershell
python send_internship_emails.py --recipient professor@example.edu --send --confirm-send
```

Both flags and an exact `--recipient` from the CSV are required. Each run sends **at most one** email. Preview that recipient and review the message, address and attachment before sending. The sender uses Gmail SMTP over SSL (port 465) and reads credentials from the local `.env`.

The local CSV log records a pending attempt before sending. All previously attempted addresses (including old failed attempts and uncertain deliveries) are blocked from automatic retry. If delivery is uncertain, check Gmail Sent Mail and reconcile the log manually only after confirming the message was not delivered. Keep and back up the same log across runs; using a different or lost log cannot prevent duplicates. The bot cannot detect messages sent outside this log.

A lock next to the log prevents simultaneous senders using that log. If a crash leaves `email_send_log.csv.lock`, first ensure no sender is running, inspect the log and Gmail Sent Mail, then remove the lock directory manually. Do not use different log paths for concurrent sends.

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
