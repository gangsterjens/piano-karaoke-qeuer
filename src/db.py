"""All Supabase data access: sessions, queue, playlist snapshots.

Spotify concerns live in src/spotify.py; auth concerns in src/auth.py.
"""
import datetime
import re
import secrets as secrets_module

from supabase import Client

_ASCII_MAP = str.maketrans({"æ": "a", "ø": "o", "å": "a"})


def slugify(title: str) -> str:
    base = title.lower().translate(_ASCII_MAP)
    base = re.sub(r"[^a-z0-9]+", "", base)
    return base or "session"


def _now() -> str:
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class KaraokeDB:
    def __init__(self, client: Client):
        self.sb = client

    # ---- sessions ----------------------------------------------------

    def create_session(self, title: str, created_by: str) -> dict:
        base_slug = slugify(title)
        slug = base_slug
        for _ in range(5):
            existing = self.sb.table("karaoke_sessions").select("id").eq("slug", slug).execute()
            if not existing.data:
                break
            slug = f"{base_slug}{secrets_module.token_hex(2)}"

        result = self.sb.table("karaoke_sessions").insert(
            {"slug": slug, "title": title, "created_by": created_by}
        ).execute()
        return result.data[0]

    def list_sessions(self) -> list:
        result = (
            self.sb.table("karaoke_sessions")
            .select("*, profiles(display_name)")
            .order("created_at", desc=True)
            .execute()
        )
        return result.data

    def list_open_sessions(self) -> list:
        result = (
            self.sb.table("karaoke_sessions")
            .select("id, slug, title")
            .eq("is_open", True)
            .execute()
        )
        return result.data

    def get_open_session_by_slug(self, slug: str) -> dict | None:
        result = (
            self.sb.table("karaoke_sessions")
            .select("*")
            .eq("slug", slug)
            .eq("is_open", True)
            .limit(1)
            .execute()
        )
        return result.data[0] if result.data else None

    def set_session_open(self, session_id: str, is_open: bool) -> None:
        self.sb.table("karaoke_sessions").update({"is_open": is_open}).eq("id", session_id).execute()

    # ---- queue ---------------------------------------------------------

    def add_queue_entry(self, session_id: str, request_uuid: str, user_uuid: str, name: str, song: str, artist: str, is_custom: bool) -> None:
        self.sb.table("qeuer").insert(
            {
                "uuid": request_uuid,
                "session_id": session_id,
                "name": name,
                "song": song,
                "artist": artist,
                "created_at": _now(),
                "is_custom": is_custom,
                "user_uuid": user_uuid,
                "have_played": False,
            }
        ).execute()

    def get_queue(self, session_id: str) -> list:
        result = (
            self.sb.table("qeuer")
            .select("*")
            .eq("session_id", session_id)
            .eq("have_played", False)
            .execute()
        )
        return result.data

    def mark_played(self, entry_uuid: str) -> None:
        self.sb.table("qeuer").update({"have_played": True}).eq("uuid", entry_uuid).execute()

    def mark_all_played(self, session_id: str) -> None:
        self.sb.table("qeuer").update({"have_played": True}).eq("session_id", session_id).eq("have_played", False).execute()

    def submit_feedback(self, text: str) -> None:
        self.sb.table("feedback").insert({"feedback_txt": text}).execute()

    # ---- playlists -------------------------------------------------------

    def get_current_playlist(self, session_id: str) -> list:
        result = (
            self.sb.table("current_playlist")
            .select("*")
            .eq("session_id", session_id)
            .execute()
        )
        return result.data

    def save_playlist_snapshot(self, session_id: str, playlist: dict) -> None:
        """Replace a session's current playlist with a freshly fetched one.

        Mirrors the snapshot pattern from the old add_playlist_to_db: flip the
        previous snapshot to not-current, insert a new one, attach songs to it.
        """
        self.sb.table("song_list_current").update({"is_current": False}).eq("session_id", session_id).execute()

        snapshot = (
            self.sb.table("song_list_current")
            .insert({"session_id": session_id, "is_current": True})
            .execute()
        )
        snapshot_id = snapshot.data[0]["id"]

        rows = [
            {
                "song_list_current_id": snapshot_id,
                "song": s["song"],
                "artist": s["artist"],
                "spotify_id": s["spotify_id"],
                "album_name": s.get("album_name"),
                "album_art_url": s.get("album_art_url"),
                "duration_ms": s.get("duration_ms"),
            }
            for s in playlist["songs"]
        ]
        if rows:
            self.sb.table("song_list").insert(rows).execute()

        self.sb.table("karaoke_sessions").update(
            {"spotify_playlist_id": playlist["spotify_id"]}
        ).eq("id", session_id).execute()

    def list_saved_playlists(self, owner_id: str | None = None) -> list:
        """All playlists anyone has saved (shared across the admin group),
        most recently synced first. Pass owner_id to filter to just one
        admin's own uploads instead.
        """
        query = (
            self.sb.table("saved_playlists")
            .select("*, profiles(display_name)")
            .order("updated_at", desc=True)
        )
        if owner_id is not None:
            query = query.eq("owner_id", owner_id)
        return query.execute().data

    def upsert_saved_playlist(self, owner_id: str, playlist: dict) -> None:
        self.sb.table("saved_playlists").upsert(
            {
                "owner_id": owner_id,
                "spotify_playlist_id": playlist["spotify_id"],
                "name": playlist["name"],
                "image_url": playlist.get("image_url"),
                "track_count": playlist.get("track_count"),
                "songs": playlist.get("songs", []),
                "updated_at": _now(),
            },
            on_conflict="owner_id,spotify_playlist_id",
        ).execute()
