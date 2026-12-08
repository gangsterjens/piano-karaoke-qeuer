"""Create a new admin account, reset a password, or change an account's email.

Run locally, as needed:

    ./.venv/bin/python scripts/super_admin.py someone@example.com --name "Kari"
    ./.venv/bin/python scripts/super_admin.py someone@example.com
    ./.venv/bin/python scripts/super_admin.py old@example.com --new-email new@example.com

The first form creates a brand new account (--name is required the first
time, and must not collide with an existing admin's display name). The
second form, for an email that already has an account, generates and sets
a fresh password for them -- use this when someone forgets theirs. The
third form moves an *existing* account (e.g. one of the placeholder
@piano-karaoke.local ones) onto a real email, keeping its profile, display
name, and session history intact -- it also resets the password, since
that's the natural moment to hand over a fresh one.

In every case the account is forced to change its password on next login,
and any generated password is only ever printed here once -- it isn't
written to any file or stored anywhere in plaintext.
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
    parser.add_argument("email", help="The account's current login email")
    parser.add_argument("--name", help="Display name (required when creating a brand new account)")
    parser.add_argument("--new-email", help="Move this existing account onto a new login email")
    args = parser.parse_args()

    secrets_path = Path(__file__).resolve().parent.parent / ".streamlit" / "secrets.toml"
    with secrets_path.open("rb") as f:
        cfg = tomllib.load(f)

    sb = create_client(cfg["API_URL"], cfg["SUPABASE_SERVICE_ROLE_KEY"])
    password = generate_password()

    existing = next((u for u in sb.auth.admin.list_users() if u.email == args.email), None)

    if args.new_email:
        if not existing:
            parser.error(f"no account found with email {args.email}")
        sb.auth.admin.update_user_by_id(existing.id, {"email": args.new_email, "email_confirm": True, "password": password})
        sb.table("profiles").update({"must_change_password": True}).eq("id", existing.id).execute()
        print(f"Moved account from {args.email} to {args.new_email}, and reset its password.")

    elif existing:
        sb.auth.admin.update_user_by_id(existing.id, {"password": password})
        sb.table("profiles").update({"must_change_password": True}).eq("id", existing.id).execute()
        print(f"Password reset for {args.email}.")

    else:
        if not args.name:
            parser.error("--name is required when creating a new account")

        name_taken = sb.table("profiles").select("id").eq("display_name", args.name).execute().data
        if name_taken:
            parser.error(f"an admin named '{args.name}' already exists -- pick a different display name")

        user = sb.auth.admin.create_user(
            {
                "email": args.email,
                "password": password,
                "email_confirm": True,
                "user_metadata": {"display_name": args.name},
            }
        )
        try:
            sb.table("profiles").insert(
                {"id": user.user.id, "display_name": args.name, "must_change_password": True}
            ).execute()
        except Exception:
            sb.auth.admin.delete_user(user.user.id)  # don't leave an orphaned auth user behind
            raise
        print(f"Created new admin account for {args.name} ({args.email}).")

    print(f"Password: {password}")
    print("Share this privately -- it won't be shown again.")


if __name__ == "__main__":
    main()
