import pandas as pd
import streamlit as st

from src import auth
from src.db import KaraokeDB, slugify
from src.spotify import SpotifyClient, SpotifyError

st.set_page_config(page_title="Admin - Piano Karaoke", page_icon="🔐", layout="wide")

URL = st.secrets["API_URL"]
KEY = st.secrets["API_KEY"]
# Base URL of the guest-facing app (main.py's deployment). Set this in
# secrets once that app's URL is known, so shareable links are complete.
GUEST_APP_URL = st.secrets.get("GUEST_APP_URL", "")


def guest_link(slug: str) -> str:
    if GUEST_APP_URL:
        return f"{GUEST_APP_URL.rstrip('/')}/{slug}"
    return f"/{slug}  (legg til GUEST_APP_URL i secrets for en full lenke)"


client = auth.require_login(URL, KEY)
if client is None:
    st.stop()

user = auth.current_user()
db = KaraokeDB(client)

header_col, logout_col = st.columns([5, 1])
header_col.markdown(f"# Admin — {user['display_name']}")
if logout_col.button("Logg ut"):
    auth.sign_out()
    st.rerun()

if user["must_change_password"]:
    st.warning("Du må bytte passord før du kan fortsette.")
    new_pw = st.text_input("Nytt passord", type="password")
    new_pw2 = st.text_input("Gjenta nytt passord", type="password")
    if st.button("Bytt passord"):
        if len(new_pw) < 8:
            st.error("Passordet må være minst 8 tegn.")
        elif new_pw != new_pw2:
            st.error("Passordene er ikke like.")
        else:
            auth.change_password(client, new_pw)
            st.success("Passord byttet!")
            st.rerun()
    st.stop()

tab_sessions, tab_new, tab_playlist, tab_queue = st.tabs(
    ["Mine sesjoner", "Ny sesjon", "Spilleliste", "Kø"]
)

with tab_sessions:
    sessions = db.list_sessions()
    if not sessions:
        st.write("Ingen sesjoner enda. Lag en under 'Ny sesjon'.")
    for s in sessions:
        st.markdown("---")
        c1, c2, c3 = st.columns([3, 4, 2])
        creator = s["profiles"]["display_name"] if s.get("profiles") else "?"
        c1.markdown(f"### {s['title']}")
        c1.caption(f"Laget av {creator}")
        c2.code(guest_link(s["slug"]))
        is_open = c3.toggle("Åpen", value=s["is_open"], key=f"open_{s['id']}")
        if is_open != s["is_open"]:
            db.set_session_open(s["id"], is_open)
            st.rerun()

with tab_new:
    title = st.text_input("Navn på sesjon (f.eks. 'Norefjell 26')")
    if title:
        st.caption(f"Endepunkt blir: /{slugify(title)}")
    if st.button("Opprett sesjon", disabled=not title):
        session = db.create_session(title, created_by=user["id"])
        st.success(f"Sesjon '{session['title']}' opprettet på /{session['slug']}")
        st.rerun()

with tab_playlist:
    sessions = db.list_sessions()
    if not sessions:
        st.write("Lag en sesjon først, under 'Ny sesjon'.")
    else:
        options = {s["id"]: s["title"] for s in sessions}
        selected_id = st.selectbox(
            "Velg sesjon", options=list(options.keys()), format_func=lambda i: options[i], key="playlist_session"
        )
        selected = next(s for s in sessions if s["id"] == selected_id)

        spotify = SpotifyClient(st.secrets["client_id"], st.secrets["client_secret"])

        sub_new, sub_existing, sub_refresh = st.tabs(["Last opp ny", "Velg fra tidligere", "Oppdater nåværende"])

        with sub_new:
            url_in = st.text_input("Spotify-lenke til spilleliste")
            if st.button("Hent og sett som aktiv", key="upload_new"):
                try:
                    playlist_id = SpotifyClient.extract_playlist_id(url_in)
                    playlist = spotify.get_playlist(playlist_id)
                    db.save_playlist_snapshot(selected_id, playlist)
                    db.upsert_saved_playlist(user["id"], playlist)
                    st.success(f"'{playlist['name']}' ({playlist['track_count']} sanger) er nå aktiv for {selected['title']}")
                except SpotifyError as e:
                    st.error(str(e))

        with sub_existing:
            saved = db.list_saved_playlists()
            if not saved:
                st.write("Ingen spillelister lagret enda. Last opp en under 'Last opp ny' først.")
            else:
                saved_options = {
                    p["id"]: (
                        f"{p['name']} — {p['track_count']} sanger"
                        f" (lagt til av {p['profiles']['display_name'] if p.get('profiles') else '?'})"
                    )
                    for p in saved
                }
                pick_id = st.selectbox(
                    "Velg spilleliste", options=list(saved_options.keys()), format_func=lambda i: saved_options[i], key="pick_saved"
                )
                picked = next(p for p in saved if p["id"] == pick_id)

                songs_df = pd.DataFrame(picked["songs"])
                if songs_df.empty:
                    st.caption("Ingen forhåndsvisning lagret for denne spillelisten enda.")
                else:
                    if "duration_ms" in songs_df.columns:
                        songs_df["varighet"] = songs_df["duration_ms"].apply(
                            lambda ms: f"{int(ms // 60000)}:{int((ms % 60000) // 1000):02d}" if pd.notna(ms) else ""
                        )
                    preview_cols = [c for c in ["song", "artist", "varighet"] if c in songs_df.columns]
                    st.dataframe(
                        songs_df[preview_cols].rename(columns={"song": "Sang", "artist": "Artist", "varighet": "Varighet"}),
                        height=380,
                        use_container_width=True,
                        hide_index=True,
                    )

                if st.button("Sett som aktiv", key="use_saved"):
                    try:
                        playlist = spotify.get_playlist(picked["spotify_playlist_id"])
                        db.save_playlist_snapshot(selected_id, playlist)
                        db.upsert_saved_playlist(user["id"], playlist)
                        st.success(f"'{playlist['name']}' er nå aktiv for {selected['title']}")
                    except SpotifyError as e:
                        st.error(str(e))

        with sub_refresh:
            if not selected.get("spotify_playlist_id"):
                st.write("Denne sesjonen har ingen spilleliste enda.")
            else:
                st.write(f"Nåværende spilleliste-id: {selected['spotify_playlist_id']}")
                if st.button("Hent siste endringer fra Spotify", key="refresh"):
                    try:
                        playlist = spotify.get_playlist(selected["spotify_playlist_id"])
                        db.save_playlist_snapshot(selected_id, playlist)
                        st.success(f"Oppdatert! {playlist['track_count']} sanger.")
                    except SpotifyError as e:
                        st.error(str(e))

with tab_queue:
    sessions = db.list_sessions()
    if not sessions:
        st.write("Lag en sesjon først, under 'Ny sesjon'.")
    else:
        options = {s["id"]: s["title"] for s in sessions}
        selected_id = st.selectbox(
            "Velg sesjon", options=list(options.keys()), format_func=lambda i: options[i], key="queue_session"
        )

        queue = db.get_queue(selected_id)
        if not queue:
            st.write("Ingen i køen akkurat nå.")
        else:
            df = pd.DataFrame(queue).sort_values("created_at")

            if st.button("Fjern alle"):
                st.session_state["confirm_remove_all"] = True
            if st.session_state.get("confirm_remove_all"):
                st.error("Er du sikker på at du vil fjerne alle?")
                if st.button("JA, fjern alle"):
                    db.mark_all_played(selected_id)
                    st.session_state["confirm_remove_all"] = False
                    st.rerun()

            co1, co2, co3 = st.columns([3, 4, 2])
            co1.markdown("**Navn**")
            co2.markdown("**Sang / artist**")
            co3.write("✅ = liste, ❌ = forslag")
            for _, row in df.iterrows():
                st.markdown("<hr>", unsafe_allow_html=True)
                c1, c2, c3 = st.columns([3, 4, 2])
                c1.write(row["name"])
                mark = "✅" if row["is_custom"] == False else "❌"
                c2.write(f"{row['song']} | {row['artist']} {mark}")
                if c3.button("Fjern", key=f"remove_{row['uuid']}"):
                    db.mark_played(row["uuid"])
                    st.rerun()
