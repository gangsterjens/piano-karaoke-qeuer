"""Spotify-only concerns: client-credentials auth and playlist fetching.

No Supabase code lives here (see src/db.py for that split).
"""
import time

import requests

SPOTIFY_TOKEN_URL = "https://accounts.spotify.com/api/token"
SPOTIFY_API_BASE = "https://api.spotify.com/v1"


class SpotifyError(Exception):
    pass


class SpotifyClient:
    def __init__(self, client_id: str, client_secret: str):
        self.client_id = client_id
        self.client_secret = client_secret
        self._token = None
        self._token_expires_at = 0.0

    def _get_token(self) -> str:
        if self._token and time.monotonic() < self._token_expires_at:
            return self._token

        response = requests.post(
            SPOTIFY_TOKEN_URL,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            data={
                "grant_type": "client_credentials",
                "client_id": self.client_id,
                "client_secret": self.client_secret,
            },
        )
        if response.status_code != 200:
            raise SpotifyError(f"Could not get Spotify token: {response.status_code} {response.text}")

        token_info = response.json()
        self._token = token_info["access_token"]
        # Refresh a minute early so a near-expiry token is never used mid-request.
        self._token_expires_at = time.monotonic() + token_info.get("expires_in", 3600) - 60
        return self._token

    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {self._get_token()}"}

    @staticmethod
    def extract_playlist_id(url_or_id: str) -> str:
        """Accepts a Spotify share link, URI, or bare id; returns the bare id."""
        value = url_or_id.strip()
        if value.startswith("spotify:playlist:"):
            return value.split(":")[-1]
        return value.rstrip("/").split("/")[-1].split("?")[0]

    def get_playlist(self, playlist_id: str) -> dict:
        """Fetch a playlist's metadata and its full, paginated track list."""
        url = f"{SPOTIFY_API_BASE}/playlists/{playlist_id}"
        response = requests.get(url, headers=self._headers())
        if response.status_code != 200:
            raise SpotifyError(f"Could not fetch playlist {playlist_id}: {response.status_code} {response.text}")

        data = response.json()
        songs = self._extract_songs(data["tracks"]["items"])

        next_url = data["tracks"].get("next")
        while next_url:
            page = requests.get(next_url, headers=self._headers())
            if page.status_code != 200:
                raise SpotifyError(f"Could not fetch playlist page: {page.status_code} {page.text}")
            page_data = page.json()
            songs.extend(self._extract_songs(page_data["items"]))
            next_url = page_data.get("next")

        images = data.get("images") or []
        return {
            "spotify_id": playlist_id,
            "name": data.get("name") or playlist_id,
            "image_url": images[0]["url"] if images else None,
            "track_count": len(songs),
            "songs": songs,
        }

    @staticmethod
    def _extract_songs(items: list) -> list:
        songs = []
        for item in items:
            track = item.get("track")
            if not track or not track.get("id"):
                continue  # removed/unavailable/local tracks are marked this way
            artists = track.get("artists") or []
            album = track.get("album") or {}
            album_images = album.get("images") or []
            songs.append(
                {
                    "artist": artists[0]["name"] if artists else "Ukjent",
                    "song": track["name"],
                    "spotify_id": track["id"],
                    "album_name": album.get("name"),
                    "album_art_url": album_images[-1]["url"] if album_images else None,
                    "duration_ms": track.get("duration_ms"),
                }
            )
        return songs
