import uuid

import streamlit as st
from supabase import create_client
from streamlit_cookies_controller import CookieController

from src.db import KaraokeDB
from src.theme import CSS

st.set_page_config(page_title="Piano Karaoke", page_icon="🎹", layout="centered")


@st.cache_resource
def get_anon_client():
    return create_client(st.secrets["API_URL"], st.secrets["API_KEY"])


def get_guest_uuid() -> str:
    controller = CookieController()
    uid = controller.get("uid")
    if not uid:
        uid = str(uuid.uuid4())
        controller.set("uid", uid, max_age=3600 * 24 * 60 * 60)
    return uid


@st.dialog("Be om sang")
def request_song_dialog(db: KaraokeDB, session_id: str, song: dict, user_uuid: str):
    st.markdown(f"**{song['song']}** — {song['artist']}")
    name = st.text_input("Hva er navnet ditt?", value=st.session_state.get("guest_name", ""))
    if st.button("Send inn!", type="primary", use_container_width=True):
        if len(name) == 0:
            st.error("Vennligst skriv navnet ditt")
        else:
            st.session_state["guest_name"] = name
            db.add_queue_entry(
                session_id=session_id,
                request_uuid=str(uuid.uuid4()),
                user_uuid=user_uuid,
                name=name,
                song=song["song"],
                artist=song["artist"],
                is_custom=False,
            )
            st.success("Nydelig! Du vil bli ropt opp når det er din tur!", icon="✅")
            st.rerun()


def song_card(db: KaraokeDB, session_id: str, song: dict, user_uuid: str, key: str):
    col_art, col_text, col_action = st.columns([1, 5, 2])
    with col_art:
        if song.get("album_art_url"):
            st.markdown(
                f'<img src="{song["album_art_url"]}" style="width:46px;height:46px;border-radius:8px;object-fit:cover;">',
                unsafe_allow_html=True,
            )
        else:
            st.markdown('<div class="pk-card-art-fallback">🎵</div>', unsafe_allow_html=True)
    with col_text:
        st.markdown(
            f'<div class="pk-card-text">'
            f'<div class="pk-card-song">{song["song"]}</div>'
            f'<div class="pk-card-artist">{song["artist"]}</div>'
            f"</div>",
            unsafe_allow_html=True,
        )
    with col_action:
        if st.button("Spill denne", key=key, use_container_width=True):
            request_song_dialog(db, session_id, song, user_uuid)


def home_page():
    st.markdown(CSS, unsafe_allow_html=True)

    # ===================================================================
    # Rediger teksten under for å oppdatere forsiden. Ingen kode å bry seg
    # om her — bare vanlig markdown.
    # ===================================================================
    st.markdown(
        """
        <div class="pk-header">
            <h1>🎹 Piano Karaoke</h1>
            <div class="pk-subtitle">Live karaoke med piano, der du er</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.markdown(
        """
Vi kjører live piano-karaoke på fest og pianobar. Spiller vi akkurat nå et sted,
får du en lenke av pianisten som tar deg rett til den køen.

Ingen aktiv lenke? Spør pianisten om QR-koden eller linken for kvelden.

**Kontakt:** si ifra til oss direkte, eller send en melding til Øystein.
        """
    )
    # ===================================================================


def closed_session_page(session: dict):
    st.markdown(CSS, unsafe_allow_html=True)
    st.markdown(
        f"""
        <div class="pk-closed">
            <h2>🎹 {session['title']}</h2>
            <p>Denne køen er ikke åpen lenger. Spør pianisten om en ny lenke.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def session_page(session: dict):
    if not session["is_open"]:
        closed_session_page(session)
        return

    db = KaraokeDB(get_anon_client())
    user_uuid = get_guest_uuid()
    session_id = session["id"]

    st.markdown(CSS, unsafe_allow_html=True)
    st.markdown(
        f"""
        <div class="pk-header">
            <h1>🎹 {session['title']}</h1>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.markdown(
        """
        <div class="pk-notice">
        Velg enten fra listen av sanger vi vet vi kan, eller kom med forslag til sanger
        (men er mulig vi ikke kan den). Kom gjerne opp til oss og spør om vi kan sangen!
        Appen her er ganske fersk også, så om den failer, kom og si ifra!
        </div>
        """,
        unsafe_allow_html=True,
    )

    tab_list, tab_custom, tab_chance, tab_feedback = st.tabs(
        ["Liste", "Andre forslag", "Ta sjansen!", "Tilbakemeldinger"]
    )

    with tab_list:
        songs = db.get_current_playlist(session_id)
        search_query = st.text_input("Søk etter sang eller artist", key="search")
        filtered = [
            s
            for s in songs
            if search_query.lower() in s["artist"].lower() or search_query.lower() in s["song"].lower()
        ]
        if not filtered:
            st.write("Ingen sanger funnet." if songs else "Ingen spilleliste lastet opp enda.")
        for index, song in enumerate(filtered):
            song_card(db, session_id, song, user_uuid, key=f"song_{index}_{song.get('spotify_id', index)}")

    with tab_custom:
        st.markdown("Skjema for sangforespørsel")
        st.info("Merk, det er ingen lovnad om at vi kan sangen. Og sære sanger som ingen kan, vil ikke bli prioritert")

        name = st.text_input("Hva er navnet ditt?", key="custom_name")
        song = st.text_input("Hvilken sang vil du spille?", key="custom_song")
        artist = st.text_input("Hva heter artisten?", key="custom_artist")

        if st.button("Send inn!", key="custom_submit"):
            if len(name) == 0:
                st.error("Vennligst skriv navnet ditt")
            elif len(song) == 0:
                st.error("Sang mangler")
            elif len(artist) == 0:
                st.error("Artist mangler")
            else:
                db.add_queue_entry(
                    session_id=session_id,
                    request_uuid=str(uuid.uuid4()),
                    user_uuid=user_uuid,
                    name=name,
                    song=song,
                    artist=artist,
                    is_custom=True,
                )
                st.success("Rått! Du vil bli ropt opp når det er din tur!", icon="✅")

    with tab_chance:
        st.markdown("# Ta sjansen! 🦄")
        st.markdown(
            """
            ## Kommer du ikke på en sang du vil spille?
            Skriv inn navnet ditt her, og få en sang utdelt. Mest sannsynlig er det en allsang, og en du kjenner!
            """
        )
        chance_name = st.text_input("Skriv inn navnet ditt her", key="chance_name")
        if st.button("Send inn", key="chance_submit"):
            if len(chance_name) == 0:
                st.error("Skriv inn navnet ditt")
            else:
                db.add_queue_entry(
                    session_id=session_id,
                    request_uuid=str(uuid.uuid4()),
                    user_uuid=user_uuid,
                    name=chance_name,
                    song="SJANSE",
                    artist="SJANSE",
                    is_custom=False,
                )
                st.success("Nydelig! Du vil bli ropt opp når det er din tur!", icon="✅")

    with tab_feedback:
        st.info("Si gjerne hva du savner, hva du digger, og tja, hva du ikke liker!")
        feedback = st.text_input("Kom med feedback her <3", key="feedback_text")
        if st.button("Send inn!", key="feedback_submit"):
            if 0 < len(feedback) < 200:
                db.submit_feedback(feedback)
                st.success("Takk for din tilbakemelding!")


def build_pages() -> list[st.Page]:
    db = KaraokeDB(get_anon_client())
    pages = [st.Page(home_page, title="Piano Karaoke", url_path="", default=True)]
    for session in db.list_sessions():
        page_fn = lambda s=session: session_page(s)
        page_fn.__name__ = f"session_{session['slug']}"
        pages.append(st.Page(page_fn, title=session["title"], url_path=session["slug"]))
    return pages


st.navigation(build_pages(), position="hidden").run()
