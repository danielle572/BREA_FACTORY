-- 2026-12-01 (Dee): Brea's avatar levers + briefings / alert levels. Every switch stays OFF.

-- The approved fingerprints (SHA-256) of the avatar lane's scripts the levers run. Pinned 2026-12-01.
-- A changed script is refused until Dee approves the new fingerprint (an approval in the Factory).
INSERT INTO settings (key, value) VALUES
    ('avatar_pins', '{"brea_start.ps1": "ab9106520ce1fd127094779807b359179f9bdc2d648b0ad534d478d226e9f422",
                      "brea_stop.ps1": "e59bc6622d0c9d5294b8c43a48987bcb0248231d58d4b72fce597a7daac6150a"}'::jsonb),
    ('daily_summary_utc_hour', '11'::jsonb)        -- 06:00 Toronto (EST); Brea 3 folds it into her briefings
ON CONFLICT (key) DO NOTHING;

-- Every alert carries a level: urgent | needs_you | fyi
ALTER TABLE outbox ADD COLUMN IF NOT EXISTS level text NOT NULL DEFAULT 'needs_you'
    CHECK (level IN ('urgent', 'needs_you', 'fyi'));
