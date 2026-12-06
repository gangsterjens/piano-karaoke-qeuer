"""Admin login via Supabase Auth, backed by per-browser-session state.

Deliberately does NOT use st.cache_resource for an authenticated client:
cache_resource is a server-wide singleton in Streamlit, so caching a client
that carries one user's auth session would leak it to every other visitor.
Each rerun builds a cheap, fresh client and restores this session's own
tokens from st.session_state onto it.
"""
import secrets
import string

import streamlit as st
from supabase import Client, create_client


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


def get_user_client(url: str, key: str) -> Client:
    client = create_client(url, key)
    session = st.session_state.get("auth_session")
    if session:
        client.auth.set_session(session["access_token"], session["refresh_token"])
    return client


def sign_in(client: Client, email: str, password: str) -> dict | None:
    try:
        result = client.auth.sign_in_with_password({"email": email, "password": password})
    except Exception:
        return None

    st.session_state["auth_session"] = {
        "access_token": result.session.access_token,
        "refresh_token": result.session.refresh_token,
    }
    profile = client.table("profiles").select("*").eq("id", result.user.id).single().execute()
    st.session_state["auth_user"] = profile.data
    return profile.data


def sign_out() -> None:
    st.session_state.pop("auth_session", None)
    st.session_state.pop("auth_user", None)


def current_user() -> dict | None:
    return st.session_state.get("auth_user")


def change_password(client: Client, new_password: str) -> None:
    client.auth.update_user({"password": new_password})
    user = current_user()
    if user:
        client.table("profiles").update({"must_change_password": False}).eq("id", user["id"]).execute()
        user["must_change_password"] = False
        st.session_state["auth_user"] = user


def require_login(url: str, key: str) -> Client | None:
    """Render a login form if needed; return an authenticated client once signed in."""
    if current_user():
        return get_user_client(url, key)

    st.markdown("## Logg inn")
    username = st.text_input("Brukernavn")
    password = st.text_input("Passord", type="password")
    if st.button("Logg inn"):
        email = username.strip()
        if "@" not in email:
            email = f"{email.lower()}@piano-karaoke.local"
        client = create_client(url, key)
        profile = sign_in(client, email, password)
        if profile:
            st.rerun()
        else:
            st.error("Feil brukernavn eller passord")
    return None
