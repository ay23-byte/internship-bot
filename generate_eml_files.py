#!/usr/bin/env python3
"""Generate reviewed .eml drafts; no email is sent by this script."""
import argparse
from email.generator import BytesGenerator
from pathlib import Path

from internship_bot import (
    DEFAULT_CSV, DEFAULT_CV, DEFAULT_LOG, DEFAULT_OUTPUT, ContactValidationError,
    build_email, is_previously_contacted, load_contacts, read_sent_addresses,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, default=DEFAULT_CSV)
    parser.add_argument("--cv", type=Path, default=DEFAULT_CV)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--log", type=Path, default=DEFAULT_LOG)
    parser.add_argument("--include-previously-contacted", action="store_true")
    args = parser.parse_args()

    sender = __import__("os").getenv("EMAIL_ADDRESS", "your-address@gmail.com")
    args.output.mkdir(parents=True, exist_ok=True)
    rows = load_contacts(args.csv)
    generated = 0
    attempted = read_sent_addresses(args.log)

    for row in rows:
        name = row["Professor Name"]
        if row["Email"].casefold() in attempted:
            print(f"SKIP (already sent or delivery uncertain in log): {name}")
            continue
        if not args.include_previously_contacted and is_previously_contacted(row["Email"]):
            print(f"SKIP (configured as previously contacted): {name}")
            continue
        try:
            message = build_email(row, sender, args.cv)
        except ContactValidationError as exc:
            print(f"BLOCKED (contact needs correction): {exc}")
            continue
        safe_name = "".join(c if c.isalnum() or c in "-_" else "_" for c in name).strip("_")
        output_path = args.output / f"{safe_name}.eml"
        with output_path.open("wb") as handle:
            BytesGenerator(handle).flatten(message)
        print(f"CREATED: {output_path}")
        generated += 1

    print(f"Generated {generated} draft(s). Open and review each draft before sending.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
