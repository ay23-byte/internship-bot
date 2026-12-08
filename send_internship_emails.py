#!/usr/bin/env python3
"""Preview by default; send at most one explicitly selected email per run."""
from __future__ import annotations

import argparse
import os
import smtplib
import ssl
from contextlib import nullcontext
from email.message import Message
from pathlib import Path

from internship_bot import (
    DEFAULT_CSV, DEFAULT_CV, DEFAULT_LOG, ContactValidationError,
    app_password, append_log, build_email, is_previously_contacted, load_contacts,
    read_sent_addresses, sender_address, sending_lock,
)

SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 465


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, default=DEFAULT_CSV)
    parser.add_argument("--cv", type=Path, default=DEFAULT_CV)
    parser.add_argument("--log", type=Path, default=DEFAULT_LOG)
    parser.add_argument("--recipient", help="Exact email address of the one recipient to preview or send.")
    parser.add_argument("--send", action="store_true", help="Enable actual SMTP delivery.")
    parser.add_argument("--confirm-send", action="store_true", help="Confirm the selected preview was reviewed.")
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
    if args.confirm_send and not args.send:
        raise SystemExit("--confirm-send requires --send.")
    if args.send and (not args.confirm_send or not args.recipient or not args.recipient.strip()):
        raise SystemExit("Refusing to send: --send requires --confirm-send and one exact --recipient address.")

    rows = load_contacts(args.csv)
    if args.recipient:
        rows = [row for row in rows if row["Email"].casefold() == args.recipient.strip().casefold()]
        if not rows:
            raise SystemExit("Recipient not found in the contacts CSV; nothing sent.")

    # Hold the lock from the log check through the SMTP attempt and final log write.
    with sending_lock(args.log) if args.send else nullcontext():
        sender = sender_address() if args.send else os.getenv("EMAIL_ADDRESS", "your-address@gmail.com")
        attempted = read_sent_addresses(args.log)
        skipped = 0
        eligible = []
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

        if not args.send:
            print(f"\nDRY RUN ONLY: {len(eligible)} email(s) prepared; {skipped} skipped/blocked. Nothing was sent.")
            return 0
        if not eligible:
            print("No eligible email to send.")
            return 1

        row, message = eligible[0]
        name, address = row["Professor Name"], row["Email"]
        password = app_password()
        context = ssl.create_default_context()
        with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, context=context, timeout=30) as server:
            server.login(sender, password)
            # Persist before attempting delivery. A crash after this point blocks retries.
            append_log(args.log, name, address, "pending", "Delivery attempt started")
            try:
                refused = server.send_message(message)
                if refused:
                    raise RuntimeError(f"SMTP did not accept all recipients: {refused}")
            except Exception as exc:
                append_log(args.log, name, address, "uncertain", str(exc))
                print(f"DELIVERY UNCERTAIN: {name} <{address}>: {exc}. Check Gmail before any retry.")
                return 1
            append_log(args.log, name, address, "sent")
            print(f"SENT: {name} <{address}>")
        print(f"Finished. Sending log: {args.log}")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
