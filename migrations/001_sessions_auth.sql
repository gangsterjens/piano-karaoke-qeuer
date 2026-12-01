-- Phase 1: multi-session support + admin accounts.
-- Purely additive: nothing existing is dropped or renamed.
-- Run this whole file once in the Supabase SQL Editor (Dashboard > SQL Editor > New query > Run).

create extension if not exists pgcrypto;

-- One row per admin (piano player), linked to their Supabase Auth account.
create table if not exists profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  display_name text unique not null,
  must_change_password boolean not null default true,
  created_at timestamptz not null default now()
);

-- A single karaoke gig, reachable at /<slug>.
-- Named "karaoke_sessions" (not "sessions") to avoid colliding with
-- Postgres/Supabase's own notion of a session.
create table if not exists karaoke_sessions (
  id uuid primary key default gen_random_uuid(),
  slug text unique not null,
  title text not null,
  created_by uuid references profiles(id),
  spotify_playlist_id text,
  is_open boolean not null default true,
  created_at timestamptz not null default now()
);

create index if not exists karaoke_sessions_slug_idx on karaoke_sessions(slug);

-- Playlists an admin has used before, so "choose from existing" has something to show.
create table if not exists saved_playlists (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid references profiles(id),
  name text not null,
  spotify_playlist_id text not null,
  image_url text,
  track_count int,
  created_at timestamptz not null default now(),
  unique (owner_id, spotify_playlist_id)
);

-- Scope the existing playlist-snapshot and queue tables to a session.
-- Old columns (owner / present_owner) are left in place for history.
alter table song_list_current add column if not exists session_id uuid references karaoke_sessions(id);
alter table qeuer             add column if not exists session_id uuid references karaoke_sessions(id);

create index if not exists song_list_current_session_idx on song_list_current(session_id);
create index if not exists qeuer_session_idx on qeuer(session_id);

-- New track metadata, captured for the nicer guest UI (album art cards).
alter table song_list add column if not exists album_art_url text;
alter table song_list add column if not exists album_name text;
alter table song_list add column if not exists duration_ms int;

-- Recreate current_playlist keyed on session_id instead of owner, carrying
-- the new artwork columns through. This replaces the view from sql_views.sql.
drop view if exists current_playlist;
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
where slc.is_current is true;

-- Row Level Security on the new tables is deliberately deferred to Phase 6
-- (tightening RLS project-wide). Today's anon key already has unrestricted
-- table access, same as the rest of this database.
