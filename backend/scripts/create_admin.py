"""CLI utility to create or promote an Admin user directly in MongoDB Atlas."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from core.languages import LANGUAGE_CODES
from core.security import hash_password
from database.mongodb import (
    close_db,
    create_user,
    get_user_by_email,
    init_db,
    record_login_event,
    update_user_role,
)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Create a new Admin account or promote an existing user to Admin."
    )
    parser.add_argument("--email", required=True, help="Account email address")
    parser.add_argument("--name", default="Platform Admin", help="Full name (for new account)")
    parser.add_argument("--password", help="Password (required if creating a new account)")
    parser.add_argument(
        "--language",
        default="en",
        choices=LANGUAGE_CODES,
        help="Preferred tutor language",
    )
    args = parser.parse_args()

    email = args.email.strip().lower()
    init_db()
    try:
        existing = get_user_by_email(email)
        if existing is not None:
            updated = update_user_role(str(existing["_id"]), "admin")
            print(f"Promoted existing account {email} (id={updated['id']}) to role=admin.")
            return 0

        if not args.password or len(args.password) < 8:
            print(
                "Error: --password (at least 8 characters with letters & numbers) is required for a new account.",
                file=sys.stderr,
            )
            return 1

        doc = create_user(
            full_name=" ".join(args.name.split()),
            email=email,
            password_hash=hash_password(args.password),
            preferred_language=args.language,
            role="admin",
        )
        record_login_event(
            user_id=str(doc["_id"]),
            email=email,
            role="admin",
            event_type="admin_seed",
        )
        print(f"Created Admin account {email} (id={doc['_id']}).")
        return 0
    finally:
        close_db()


if __name__ == "__main__":
    raise SystemExit(main())
