"""Admin login via Supabase Auth, backed by per-browser-session state.

Deliberately does NOT use st.cache_resource for an authenticated client:
cache_resource is a server-wide singleton in Streamlit, so caching a client
that carries one user's auth session would leak it to every other visitor.
Each rerun builds a cheap, fresh client and restores this session's own
tokens from st.session_state onto it.

Staying logged in across page reloads: st.session_state is lost when the
browser tab is refreshed, so the Supabase refresh token is also kept in a
browser cookie. On a fresh page load the cookie is traded for a new session.
Supabase rotates refresh tokens on every use, so whenever the token changes
the cookie is rewritten with the new one.

Clients are created with auto_refresh_token=False: otherwise every throwaway
per-rerun client starts a background timer that later rotates the refresh
token behind our back, invalidating the one we stored. Refreshing is done
explicitly in get_user_client instead.
"""
import secrets
import string

import time
from urllib.parse import unquote

import streamlit as st
from streamlit_cookies_controller import CookieController
from supabase import Client, ClientOptions, create_client

COOKIE_NAME = "pk_admin_refresh"
COOKIE_MAX_AGE = 30 * 24 * 3600  # seconds; log in again after 30 days unused
# Refresh the access token this many seconds before it expires, so it can't
# expire in the middle of a rerun.
REFRESH_MARGIN = 60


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


def _new_client(url: str, key: str) -> Client:
    return create_client(
        url, key, options=ClientOptions(auto_refresh_token=False, persist_session=False)
    )


def _cookies() -> CookieController:
    controller = CookieController(key="pk_admin_cookies")
    # The component reports None until the browser has answered; the library
    # then crashes on set()/remove(), so give it an empty cache to work with.
    if controller.getAll() is None:
        controller._CookieController__cookies = {}
    return controller


def _store_session(session) -> None:
    st.session_state["auth_session"] = {
        "access_token": session.access_token,
        "refresh_token": session.refresh_token,
        "expires_at": session.expires_at or 0,
    }


def _sync_cookie() -> None:
    """Write the current refresh token to the browser cookie if it changed.

    Must be called at the top level of the page (not inside a container that
    is later cleared), so the cookie component actually reaches the browser.
    """
    session = st.session_state.get("auth_session")
    if not session:
        return
    token = session["refresh_token"]
    if st.session_state.get("auth_cookie_token") == token:
        return
    _cookies().set(COOKIE_NAME, token, max_age=COOKIE_MAX_AGE, same_site="strict")
    st.session_state["auth_cookie_token"] = token


def _forget_cookie() -> None:
    controller = _cookies()
    # remove() raises KeyError if the controller hasn't seen the cookie yet.
    controller.getAll().setdefault(COOKIE_NAME, "")
    controller.remove(COOKIE_NAME)
    st.session_state.pop("auth_cookie_token", None)


def _clear_state() -> None:
    st.session_state.pop("auth_session", None)
    st.session_state.pop("auth_user", None)


def _load_profile(client: Client, user_id: str) -> dict:
    profile = client.table("profiles").select("*").eq("id", user_id).single().execute()
    st.session_state["auth_user"] = profile.data
    return profile.data


def _restore_from_cookie(url: str, key: str) -> None:
    """On the first run of a browser session, log back in from the cookie."""
    if st.session_state.get("auth_restore_tried"):
        return
    st.session_state["auth_restore_tried"] = True
    token = st.context.cookies.get(COOKIE_NAME)
    if not token:
        return
    client = _new_client(url, key)
    try:
        result = client.auth.refresh_session(unquote(token))
        _store_session(result.session)
        _load_profile(client, result.user.id)
    except Exception:
        # Expired, revoked or already used: fall back to the login form.
        _clear_state()
        _forget_cookie()


def get_user_client(url: str, key: str) -> Client | None:
    """Fresh client carrying this browser session's tokens, refreshed if needed.

    Returns None (and logs out) if the session can no longer be refreshed.
    """
    client = _new_client(url, key)
    session = st.session_state.get("auth_session")
    if not session:
        return client
    try:
        if session.get("expires_at", 0) - time.time() < REFRESH_MARGIN:
            result = client.auth.refresh_session(session["refresh_token"])
            _store_session(result.session)
        else:
            client.auth.set_session(session["access_token"], session["refresh_token"])
    except Exception:
        _clear_state()
        _forget_cookie()
        return None
    return client


def sign_in(client: Client, email: str, password: str) -> dict | None:
    try:
        result = client.auth.sign_in_with_password({"email": email, "password": password})
    except Exception:
        return None

    _store_session(result.session)
    return _load_profile(client, result.user.id)


def sign_out(url: str, key: str) -> None:
    """Log out this browser: revoke the session on Supabase and drop the cookie."""
    client = get_user_client(url, key) if st.session_state.get("auth_session") else None
    if client is not None:
        try:
            client.auth.sign_out({"scope": "local"})
        except Exception:
            pass  # Still log out locally even if Supabase can't be reached.
    _clear_state()
    _forget_cookie()
    # st.context.cookies still holds the old cookie until the tab reloads;
    # don't try to restore from it again in this browser session.
    st.session_state["auth_restore_tried"] = True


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
    _restore_from_cookie(url, key)

    if current_user():
        client = get_user_client(url, key)
        if client is not None:
            _sync_cookie()
            return client

    form = st.empty()
    with form.container():
        st.markdown("## Logg inn")
        username = st.text_input("Brukernavn")
        password = st.text_input("Passord", type="password")
        submitted = st.button("Logg inn")
        if submitted:
            email = username.strip()
            if "@" not in email:
                email = f"{email.lower()}@piano-karaoke.local"
            profile = sign_in(_new_client(url, key), email, password)
            if not profile:
                st.error("Feil brukernavn eller passord")
                return None

    if not submitted:
        return None
    # Logged in. Clear the form and carry on rendering the page in this same
    # run rather than calling st.rerun(), which could drop the cookie write.
    form.empty()
    client = get_user_client(url, key)
    if client is not None:
        _sync_cookie()
    return client
