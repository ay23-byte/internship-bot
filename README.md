# Internship Bot

A small Python tool for preparing individually tailored undergraduate research-internship emails.

## Sending is permanently disabled

This tool **cannot send email**, permanently:

- There is no SMTP/send code anywhere in this repository, and the old credential-reading helper is gone — the tool reads no password and needs no `.env` secrets.
- `--send` and `--confirm-send` are rejected with an error before anything runs. There is no flag that enables sending.
- The former `--include-previously-contacted` bypass flag has been removed; passing it is an error.
- `send_internship_emails.py` only **previews** content to stdout. It never opens a network connection.

If you ever deliver previewed content, that is a separate, manual action in your own mail client — this tool will not do it for you.

## Permanently blocked recipients

Every contact in the shipped CSV is now **permanently blocked**, enforced in code — not just by a CSV value:

- `PERMANENTLY_BLOCKED_EMAILS` in `internship_bot.py` lists all eight shipped addresses (Ryotaro Arita, Naoki Kawashima, Synge Todo, Andreas Heinrich, Myung Joon (MJ) Han, Shi Liu, Congjun Wu, Gang Su). Alias addresses for the already-contacted Arita/Kawashima are blocked too.
- The check runs inside `validate_contact_for_sending()` / `build_email()`, so it applies to previews and any direct use of the library. Changing `outreach_status` to `approved` in the CSV, passing flags, or deleting the local send log **cannot** override it. Only deliberately editing that constant in code can change the list.
- Draft (`.eml`) generation has been removed entirely: no script in this repository can write a sendable message file, for anyone.
- The CSV rows are also marked `do_not_contact` as a second layer.

### Why unwanted email was still possible before

The previous "sending disabled" state was only a policy in one script, and mail could still get out around it:

- Any row flipped to `approved` in the editable CSV could produce a ready-to-send `.eml` draft — one click in a mail client sends it.
- `--include-previously-contacted` explicitly bypassed the Arita/Kawashima exclusion.
- The already-contacted check lived only in the two scripts, not in `build_email()`, and matched only the email local-part — a different address for the same person bypassed it.
- The already-sent log is a local, git-ignored file, so a fresh clone had no memory of who was already contacted.
- Dead sending scaffolding (`app_password()`, a send lock, log appending) remained ready to be wired back to SMTP.

All of those paths are now closed. Note also that the shipped CSV itself had unquoted commas that shifted columns and made `outreach_status` unreadable for several rows; it has been repaired, and the loader now rejects rows with the wrong number of fields instead of silently misreading them.

## Safety and recipient approval

- **No recipient is eligible for a draft unless its CSV row explicitly says `outreach_status=approved`** — and even then, permanently blocked addresses (above) are always refused.
- Before approving any *new* row, manually verify the professor's current position, research group, research fit for your actual projects, and email address on the institution's official website. Do not approve a row based only on a matching keyword or a plausible-looking address.
- Use `do_not_contact` for recipients who are irrelevant, have asked not to be contacted, or should otherwise be excluded.

## Setup (Windows PowerShell)

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

There are no third-party dependencies and no credentials to configure. Optionally set `EMAIL_ADDRESS` in your shell environment; it only changes the From line shown in previews.

Put your CV PDF in the project root as `Ayush_researh_cv.pdf`, or pass its location with `--cv`. Never commit the PDF.

## Approve a recipient

For a *new*, manually verified contact, add a row to `professor_contacts_enriched_verified.csv` and set its `outreach_status` to `approved` only after completing the official-source checks above. The allowed values are:

- `review_required`: blocked; default for new contacts.
- `approved`: eligible for a terminal preview only — never for sending or filing (neither exists in this tool).
- `do_not_contact`: permanently blocked.

The bot does not infer approval from research keywords. An unapproved row cannot be used to build an email, and a permanently blocked address cannot be used even if marked `approved`.

Quote any field that contains a comma (the loader rejects malformed rows).

## Preview (no messages are sent)

```powershell
python send_internship_emails.py --recipient professor@example.edu
```

Preview one exact recipient at a time. Blocked contacts are reported as blocked. The preview path does not open a network connection.

## No drafts, no sending

There is intentionally **no way to send or file an email from this tool**: no SMTP code, no send flags, no bypass flags, and no `.eml` draft generation. The preview script only prints text to the terminal and creates no message file. With the shipped CSV every recipient is permanently blocked, so previews report all 8 contacts as blocked and prepare nothing.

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

Tests cover the permanent blocklist (including that flipping a blocked row to `approved` does not unblock it), the absence of any sending/credential code, and that previews/drafts never send. Tests must never contact a real mail server or deliver real email.
