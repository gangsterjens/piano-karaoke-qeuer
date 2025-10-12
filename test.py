import streamlit as st

from src.lyrics import get_karaoke_lyrics


token = st.secrets["GENIUS_TOKEN"]

st.title("Lyrics Fetcher")

artist_name = st.text_input("Enter Artist Name:")
song_title = st.text_input("Enter Song Title:")

if st.button("Get Lyrics"):
    lyrics = get_karaoke_lyrics(artist_name, song_title, token=token)
    st.write(lyrics)