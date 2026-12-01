-- current_playlist: the active song list for a karaoke session.
-- Superseded by migrations/001_sessions_auth.sql, kept here as the
-- single reference copy of the view actually running in the database.
create view current_playlist as
select
  sl.id,
  slc.created_at,
  song,
  artist,
  slc.session_id,
  spotify_id,
  album_art_url,
  album_name,
  duration_ms
from song_list sl
join song_list_current slc
  on slc.id = sl.song_list_current_id
where slc.is_current is true
