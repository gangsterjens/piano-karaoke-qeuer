import streamlit as st

from src.lyrics import get_karaoke_lyrics

st.title("Lyrics Fetcher")

artist_name = st.text_input("Enter Artist Name:")
song_title = st.text_input("Enter Song Title:")

if st.button("Get Lyrics"):
    lyrics = get_lyrics(artist_name, song_title)
    st.write(lyrics)