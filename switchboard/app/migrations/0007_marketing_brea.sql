-- Stage 3 (Dee, Dec 13): Brea writes the week; Buffer sending built behind MARKETING_BUFFER (OFF).
ALTER TABLE mkt_versions ADD COLUMN IF NOT EXISTS look text;          -- light | dark (about one true-black a week)
ALTER TABLE mkt_versions ADD COLUMN IF NOT EXISTS mood text;          -- one of the six confirmed mood tags
ALTER TABLE mkt_batches ADD COLUMN IF NOT EXISTS written_by text NOT NULL DEFAULT 'fixed week';
ALTER TABLE mkt_batches ADD COLUMN IF NOT EXISTS review_item integer;

-- Sending: posted / held / failed is reported back. The approval trigger still guards every insert and update.
ALTER TABLE mkt_queue DROP CONSTRAINT IF EXISTS mkt_queue_state_check;
ALTER TABLE mkt_queue ADD CONSTRAINT mkt_queue_state_check
    CHECK (state IN ('in_factory', 'posted', 'held', 'failed'));
ALTER TABLE mkt_queue ADD COLUMN IF NOT EXISTS tries integer NOT NULL DEFAULT 0;
ALTER TABLE mkt_queue ADD COLUMN IF NOT EXISTS last_error text;
ALTER TABLE mkt_queue ADD COLUMN IF NOT EXISTS sent_at timestamptz;
ALTER TABLE mkt_queue ADD COLUMN IF NOT EXISTS buffer_post_id text;

-- The launch offer is on (boss_settings LAUNCH_OFFER, read-only Dec 13). If it ends, Dee flips this and posts say
-- "Now open at theboss-app.com".
INSERT INTO settings (key, value) VALUES ('mkt_launch_offer_on', 'true'::jsonb) ON CONFLICT (key) DO NOTHING;
