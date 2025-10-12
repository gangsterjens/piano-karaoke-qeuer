from lyricsgenius import Genius
import os
from dotenv import load_dotenv
load_dotenv()
token = os.getenv('GENIUS_API_TOKEN')

#token = 'nCjV3rNQGRaIhhL8-5MctDz-3YzLW-JGiuzA2zLYodPfXVQ_InPpCj0EMtA5jnik'

def get_karaoke_lyrics(artist_name, song_title, token=token):
    """
    Fetches lyrics for a given artist and song title using the Genius API.

    """
    genius = Genius(token)
    artist = genius.search_artist(artist_name, max_songs=0)
    song = genius.search_song(song_title, artist.name)
    return song.lyrics