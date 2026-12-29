#!/usr/bin/env python3
"""Preview-only. Email sending from this repository is disabled and cannot be enabled."""
from __future__ import annotations

import argparse
import os
from contextlib import nullcontext
from email.message import Message
from pathlib import Path

from internship_bot import (
    DEFAULT_CSV, DEFAULT_CV, DEFAULT_LOG, ContactValidationError,
    build_email, is_previously_contacted, load_contacts, read_sent_addresses,
)

SENDING_DISABLED = (
    "Email sending is disabled in this repository. This tool only previews; "
    "it will never open an SMTP connection or deliver a message."
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, default=DEFAULT_CSV)
    parser.add_argument("--cv", type=Path, default=DEFAULT_CV)
    parser.add_argument("--log", type=Path, default=DEFAULT_LOG)
    parser.add_argument("--recipient", help="Exact email address of the one recipient to preview.")
    # Recognized only so the disabled path can report clearly; delivery is not possible.
    parser.add_argument("--send", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--confirm-send", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--include-previously-contacted", action="store_true")
    return parser.parse_args()


def get_plain_text_body(message: Message) -> str:
    if message.is_multipart():
        body = message.get_body(preferencelist=("plain",))
        if body is None:
            return "[No plain-text body found]"
        content = body.get_content()
    else:
        content = message.get_content()
    return content if isinstance(content, str) else str(content)


def attachment_names(message: Message) -> list[str]:
    return [filename for part in message.iter_attachments() if (filename := part.get_filename())]


def main() -> int:
    args = parse_args()
    if args.send or args.confirm_send:
        raise SystemExit(SENDING_DISABLED)

    rows = load_contacts(args.csv)
    if args.recipient:
        rows = [row for row in rows if row["Email"].casefold() == args.recipient.strip().casefold()]
        if not rows:
            raise SystemExit("Recipient not found in the contacts CSV; nothing sent.")

    sender = os.getenv("EMAIL_ADDRESS", "your-address@gmail.com")
    attempted = read_sent_addresses(args.log)
    skipped = 0
    eligible = []
    with nullcontext():
        for row in rows:
            address = row["Email"].strip()
            name = row["Professor Name"]
            if address.casefold() in attempted:
                print(f"SKIP (already sent or delivery uncertain in log): {name} <{address}>")
                skipped += 1
                continue
            if not args.include_previously_contacted and is_previously_contacted(address):
                print(f"SKIP (configured as previously contacted): {name} <{address}>")
                skipped += 1
                continue
            try:
                message = build_email(row, sender, args.cv)
            except (ContactValidationError, FileNotFoundError) as exc:
                print(f"BLOCKED (contact or attachment needs correction): {exc}")
                skipped += 1
                continue
            print(f"\n--- PREVIEW: {name} <{address}> ---")
            print(f"Subject: {message['Subject']}")
            print(get_plain_text_body(message))
            names = attachment_names(message)
            print("Attachments: " + (", ".join(names) if names else "None"))
            eligible.append((row, message))

    print(f"\nDRY RUN ONLY: {len(eligible)} email(s) prepared; {skipped} skipped/blocked. "
          "Email sending is disabled; nothing was sent.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
