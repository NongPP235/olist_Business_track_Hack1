-- Run this file once in Supabase SQL Editor as the project database owner.
-- Shared demo: all application users see the same plans. No per-user isolation.
-- This private schema is not exposed through Supabase's public Data API.
BEGIN;
CREATE SCHEMA IF NOT EXISTS olist_app;
REVOKE ALL ON SCHEMA olist_app FROM PUBLIC,anon,authenticated;

CREATE TABLE IF NOT EXISTS olist_app.scenarios (
    id text PRIMARY KEY,
    title text NOT NULL,
    seller_id text,
    created_at timestamptz NOT NULL,
    version text NOT NULL,
    payload jsonb NOT NULL CHECK (jsonb_typeof(payload)='object'),
    result jsonb NOT NULL CHECK (jsonb_typeof(result)='object')
);
CREATE TABLE IF NOT EXISTS olist_app.observations (
    id text PRIMARY KEY,
    case_id text NOT NULL REFERENCES olist_app.scenarios(id) ON DELETE CASCADE,
    order_id text NOT NULL,
    recorded_at timestamptz NOT NULL,
    prep_minutes double precision CHECK (prep_minutes>=0 AND prep_minutes<=100000),
    -- Preserve the submitted ISO string: historical local entries can lack an offset.
    -- Do not silently reinterpret those Brazil wall-clock times as UTC on import.
    handoff_at text,
    note text NOT NULL DEFAULT '' CHECK (length(note)<=1000)
);
CREATE INDEX IF NOT EXISTS scenarios_created_idx ON olist_app.scenarios(created_at DESC,id DESC);
CREATE INDEX IF NOT EXISTS scenarios_seller_idx ON olist_app.scenarios(seller_id,created_at DESC) WHERE seller_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS observations_case_idx ON olist_app.observations(case_id,recorded_at,id);

REVOKE ALL ON ALL TABLES IN SCHEMA olist_app FROM PUBLIC,anon,authenticated;
ALTER TABLE olist_app.scenarios ENABLE ROW LEVEL SECURITY;
ALTER TABLE olist_app.observations ENABLE ROW LEVEL SECURITY;
-- No anonymous/authenticated policies: only the trusted backend DB owner connects.
-- Keep the Transaction pooler database password in Vercel's BACKEND environment.
COMMIT;
