"""Create a new admin account, or reset an existing one's password.

Run locally, as needed:

    ./.venv/bin/python scripts/super_admin.py someone@example.com --name "Kari"
    ./.venv/bin/python scripts/super_admin.py someone@example.com

The first form creates a brand new account (--name is required the first
time). The second form, for an email that already has an account, generates
and sets a fresh password for them -- use this when someone forgets theirs.

Either way the account is forced to change its password on next login, and
the generated password is only ever printed once here -- it isn't written
to any file or stored anywhere in plaintext.
"""
import argparse
import sys
import tomllib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from supabase import create_client

from src.auth import generate_password


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("email", help="Login email for the admin account")
    parser.add_argument("--name", help="Display name (required when creating a brand new account)")
    args = parser.parse_args()

    secrets_path = Path(__file__).resolve().parent.parent / ".streamlit" / "secrets.toml"
    with secrets_path.open("rb") as f:
        cfg = tomllib.load(f)

    sb = create_client(cfg["API_URL"], cfg["SUPABASE_SERVICE_ROLE_KEY"])
    password = generate_password()

    existing = next((u for u in sb.auth.admin.list_users() if u.email == args.email), None)

    if existing:
        sb.auth.admin.update_user_by_id(existing.id, {"password": password})
        sb.table("profiles").update({"must_change_password": True}).eq("id", existing.id).execute()
        print(f"Password reset for {args.email}.")
    else:
        if not args.name:
            parser.error("--name is required when creating a new account")
        user = sb.auth.admin.create_user(
            {
                "email": args.email,
                "password": password,
                "email_confirm": True,
                "user_metadata": {"display_name": args.name},
            }
        )
        sb.table("profiles").insert(
            {"id": user.user.id, "display_name": args.name, "must_change_password": True}
        ).execute()
        print(f"Created new admin account for {args.name} ({args.email}).")

    print(f"Password: {password}")
    print("Share this privately -- it won't be shown again.")


if __name__ == "__main__":
    main()
