#!/usr/bin/env python3
"""Preview internship emails by default; send only with two explicit flags."""
from __future__ import annotations

import argparse
import os
import smtplib
import ssl
import time
from email.message import Message
from pathlib import Path

from internship_bot import (
    DEFAULT_CSV,
    DEFAULT_CV,
    DEFAULT_LOG,
    ContactValidationError,
    app_password,
    append_log,
    build_email,
    load_contacts,
    read_sent_addresses,
    sender_address,
)

SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 465

# Compare against the email local-part, not the professor's display name.
# These two contacts were previously marked as contacted.
DEFAULT_ALREADY_CONTACTED = {"ryotaro.arita", "kawashima"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, default=DEFAULT_CSV)
    parser.add_argument("--cv", type=Path, default=DEFAULT_CV)
    parser.add_argument("--log", type=Path, default=DEFAULT_LOG)
    parser.add_argument("--delay", type=float, default=8.0)
    parser.add_argument("--send", action="store_true", help="Enable actual SMTP delivery.")
    parser.add_argument(
        "--confirm-send",
        action="store_true",
        help="Confirm that every recipient and message has been reviewed.",
    )
    parser.add_argument(
        "--include-previously-contacted",
        action="store_true",
        help="Include the two contacts excluded by default.",
    )
    return parser.parse_args()


def get_plain_text_body(message: Message) -> str:
    """Safely extract the plain-text body from simple or multipart messages."""
    if message.is_multipart():
        body = message.get_body(preferencelist=("plain",))
        if body is None:
            return "[No plain-text body found]"
        content = body.get_content()
        return content if isinstance(content, str) else str(content)

    content = message.get_content()
    return content if isinstance(content, str) else str(content)


def attachment_names(message: Message) -> list[str]:
    """Return attachment filenames without reading or printing binary payloads."""
    names = []
    for part in message.iter_attachments():
        filename = part.get_filename()
        if filename:
            names.append(filename)
    return names


def main() -> int:
    args = parse_args()
    if args.delay < 0:
        raise SystemExit("--delay cannot be negative.")
    if args.confirm_send and not args.send:
        raise SystemExit("--confirm-send requires --send.")

    rows = load_contacts(args.csv)
    sender = (
        sender_address()
        if args.send
        else os.getenv("EMAIL_ADDRESS", "your-address@gmail.com")
    )
    already_sent = read_sent_addresses(args.log)
    skipped = 0
    eligible = []

    for row in rows:
        address = row["Email"].strip()
        normalized_address = address.casefold()
        local_part = normalized_address.rpartition("@")[0]
        name = row["Professor Name"]

        if normalized_address in already_sent:
            print(f"SKIP (already logged as sent): {name} <{address}>")
            skipped += 1
            continue

        if (
            not args.include_previously_contacted
            and local_part in DEFAULT_ALREADY_CONTACTED
        ):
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
        print(
            f"\nDRY RUN ONLY: {len(eligible)} email(s) prepared; "
            f"{skipped} skipped/blocked. Nothing was sent."
        )
        print("Review all previews before using --send --confirm-send.")
        return 0

    if not args.confirm_send:
        raise SystemExit(
            "Refusing to send: review every preview, then add --confirm-send."
        )

    if not eligible:
        print("No eligible emails to send.")
        return 0

    password = app_password()
    context = ssl.create_default_context()
    with smtplib.SMTP_SSL(
        SMTP_HOST, SMTP_PORT, context=context, timeout=30
    ) as server:
        server.login(sender, password)
        print("Gmail SMTP authentication successful.")
        for index, (row, message) in enumerate(eligible):
            name, address = row["Professor Name"], row["Email"]
            try:
                server.send_message(message)
                append_log(args.log, name, address, "sent")
                print(f"SENT: {name} <{address}>")
            except Exception as exc:
                append_log(args.log, name, address, "failed", str(exc))
                print(f"FAILED: {name} <{address}>: {exc}")
            if index < len(eligible) - 1:
                time.sleep(args.delay)

    print(f"Finished. Sending log: {args.log}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
