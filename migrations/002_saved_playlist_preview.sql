-- Phase: playlist picker preview.
-- Lets "choose from existing" show a scrollable song preview without
-- re-fetching from Spotify, and sort by most-recently-synced.
-- Run once in the Supabase SQL Editor.

alter table saved_playlists add column if not exists songs jsonb not null default '[]'::jsonb;
alter table saved_playlists add column if not exists updated_at timestamptz not null default now();
