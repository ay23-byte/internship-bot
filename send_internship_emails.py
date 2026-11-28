#!/usr/bin/env python3
"""Preview internship emails by default; send only with two explicit flags."""
from __future__ import annotations

import argparse
import os
import smtplib
import ssl
import time
from pathlib import Path

from internship_bot import (
    DEFAULT_CSV, DEFAULT_CV, DEFAULT_LOG, ContactValidationError, append_log, build_email,
    load_contacts, read_sent_addresses, sender_address, app_password,
)

SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 465
DEFAULT_ALREADY_CONTACTED = {"ryotaro.arita", "naoki.kawashima"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, default=DEFAULT_CSV)
    parser.add_argument("--cv", type=Path, default=DEFAULT_CV)
    parser.add_argument("--log", type=Path, default=DEFAULT_LOG)
    parser.add_argument("--delay", type=float, default=8.0)
    parser.add_argument("--send", action="store_true", help="Enable actual SMTP delivery.")
    parser.add_argument("--confirm-send", action="store_true", help="Confirm that every email was reviewed.")
    parser.add_argument("--include-previously-contacted", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.delay < 0:
        raise SystemExit("--delay cannot be negative.")

    rows = load_contacts(args.csv)
    sender = sender_address() if args.send else os.getenv("EMAIL_ADDRESS", "your-address@gmail.com")
    already_sent = read_sent_addresses(args.log)
    sent_or_skipped = 0
    eligible = []

    for row in rows:
        address = row["Email"].casefold()
        name = row["Professor Name"]
        if address in already_sent:
            print(f"SKIP (already logged as sent): {name} <{address}>")
            sent_or_skipped += 1
            continue
        if (not args.include_previously_contacted
                and any(name.casefold().startswith(prefix) for prefix in DEFAULT_ALREADY_CONTACTED)):
            print(f"SKIP (configured as previously contacted): {name}")
            sent_or_skipped += 1
            continue
        # Building the message validates the paper citation and requires the CV.
        try:
            message = build_email(row, sender, args.cv)
        except ContactValidationError as exc:
            print(f"BLOCKED (contact needs correction): {exc}")
            sent_or_skipped += 1
            continue
        print(f"\n--- PREVIEW: {name} <{address}> ---")
        print(f"Subject: {message['Subject']}")
        print(message.get_content())
        eligible.append((row, message))

    if not args.send:
        print(f"\nDRY RUN ONLY: {len(eligible)} email(s) prepared; {sent_or_skipped} skipped. Nothing was sent.")
        print("Review the previews, then use --send --confirm-send to deliver.")
        return 0

    if not args.confirm_send:
        raise SystemExit("Refusing to send: add --confirm-send after reviewing every preview.")
    if not eligible:
        print("No eligible emails to send.")
        return 0

    password = app_password()
    context = ssl.create_default_context()
    with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, context=context, timeout=30) as server:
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
