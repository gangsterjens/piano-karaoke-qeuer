"""One-off script: create the 4 admin accounts (Supabase Auth + profiles row).

Run locally, once, after migrations/001_sessions_auth.sql has been applied:

    ./.venv/bin/python scripts/provision_admins.py

Safe to re-run: skips any display_name that already has a profile.
Passwords are written once to admin_passwords.txt (gitignored) -- share
each person theirs privately, then delete the file. Nobody's password is
ever stored anywhere in plaintext; Supabase Auth keeps only a hash, and
every account is forced to change its password on first login.
"""
import secrets
import string
import tomllib
from pathlib import Path

from supabase import create_client

ADMIN_NAMES = ["Vebjørn", "Martin", "Håvard", "Øystein"]

ASCII_MAP = str.maketrans({"æ": "a", "ø": "o", "å": "a"})


def slug_email(display_name: str) -> str:
    local = display_name.lower().translate(ASCII_MAP)
    return f"{local}@piano-karaoke.local"


def generate_password(length: int = 16) -> str:
    alphabet = string.ascii_letters + string.digits
    while True:
        pw = "".join(secrets.choice(alphabet) for _ in range(length))
        if (
            any(c.islower() for c in pw)
            and any(c.isupper() for c in pw)
            and any(c.isdigit() for c in pw)
        ):
            return pw


def main() -> None:
    secrets_path = Path(".streamlit/secrets.toml")
    with secrets_path.open("rb") as f:
        cfg = tomllib.load(f)

    sb = create_client(cfg["API_URL"], cfg["SUPABASE_SERVICE_ROLE_KEY"])

    existing = {p["display_name"] for p in sb.table("profiles").select("display_name").execute().data}

    created = []
    for name in ADMIN_NAMES:
        if name in existing:
            print(f"skip (already provisioned): {name}")
            continue

        email = slug_email(name)
        password = generate_password()

        user = sb.auth.admin.create_user(
            {
                "email": email,
                "password": password,
                "email_confirm": True,
                "user_metadata": {"display_name": name},
            }
        )

        sb.table("profiles").insert(
            {
                "id": user.user.id,
                "display_name": name,
                "must_change_password": True,
            }
        ).execute()

        created.append((name, email, password))
        print(f"created: {name} ({email})")

    if not created:
        print("Nothing to do -- all 4 admins already have profiles.")
        return

    out_path = Path("admin_passwords.txt")
    with out_path.open("a") as f:
        for name, email, password in created:
            f.write(f"{name}: {email} | {password}\n")

    print(f"\nPasswords for {len(created)} new account(s) written to {out_path}.")
    print("Share each person theirs privately, then delete this file.")


if __name__ == "__main__":
    main()
