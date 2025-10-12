from lyricsgenius import Genius
from dotenv import load_dotenv
import os


token = 'nCjV3rNQGRaIhhL8-5MctDz-3YzLW-JGiuzA2zLYodPfXVQ_InPpCj0EMtA5jnik'
genius = Genius(token)
artist = genius.search_artist('Andy Shauf')
print(artist)
artist.save_lyrics()