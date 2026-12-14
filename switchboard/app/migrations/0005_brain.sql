-- Stage 1 (Dee, Dec 13): Brea's brain, voice, the idea pad, one Review room inbox, signed lane doors.
-- Every new switch is born OFF.
INSERT INTO switches (key) VALUES
    ('BREA_VOICE'), ('STATUS_BOARD'), ('DOOR_BREA3'), ('DOOR_BOSS_REBUILD'), ('DOOR_BREA_EXECUTIVE')
ON CONFLICT (key) DO NOTHING;

-- The $40 monthly cap Dee chose on Dec 13 ($10 of it held back for support). Set only while it is still the $0 default
-- and Dee has never set a cap herself. The ARCHITECT switch stays OFF, so nothing is spent until she turns it on.
INSERT INTO settings (key, value) VALUES ('architect_monthly_cap_usd', '40'::jsonb) ON CONFLICT (key) DO NOTHING;
UPDATE settings SET value = '40'::jsonb WHERE key = 'architect_monthly_cap_usd' AND value = '0'::jsonb
    AND NOT EXISTS (SELECT 1 FROM activity_log WHERE kind = 'architect.cap');
INSERT INTO settings (key, value) VALUES ('support_reserve_usd', '10'::jsonb) ON CONFLICT (key) DO NOTHING;

-- What the money went on, per month (talk, deep talk, listening, voice, planning, support). The total stays in
-- architect_spend, which is what the cap reads.
CREATE TABLE IF NOT EXISTS spend_by_kind (
    month   text NOT NULL,
    kind    text NOT NULL,
    usd     numeric(10, 4) NOT NULL DEFAULT 0,
    PRIMARY KEY (month, kind)
);

-- "We're at $x" is said once a month.
CREATE TABLE IF NOT EXISTS cap_warnings (
    month   text PRIMARY KEY,
    at      timestamptz NOT NULL DEFAULT now()
);

-- The free idea pad: saved instantly, no AI, never edited behind Dee's back.
CREATE TABLE IF NOT EXISTS ideas (
    id          serial PRIMARY KEY,
    text        text NOT NULL,
    source      text NOT NULL DEFAULT 'typed' CHECK (source IN ('typed', 'dictated')),
    created_at  timestamptz NOT NULL DEFAULT now(),
    handed_at   timestamptz
);
CREATE INDEX IF NOT EXISTS ideas_text_idx ON ideas USING gin (to_tsvector('english', text));

-- One Review room inbox: items can come in from other lanes through their signed door.
ALTER TABLE approvals ADD COLUMN IF NOT EXISTS from_lane text;
ALTER TABLE approvals ADD COLUMN IF NOT EXISTS lane_item_id text;
CREATE UNIQUE INDEX IF NOT EXISTS approvals_lane_item ON approvals (from_lane, lane_item_id)
    WHERE from_lane IS NOT NULL;

-- Signed answers back to each lane (per-lane address, retried).
CREATE TABLE IF NOT EXISTS door_outbox (
    id          serial PRIMARY KEY,
    lane        text NOT NULL,
    event_id    text NOT NULL UNIQUE,
    payload     jsonb NOT NULL,
    status      text NOT NULL DEFAULT 'queued' CHECK (status IN ('queued', 'sent', 'failed', 'held')),
    tries       integer NOT NULL DEFAULT 0,
    next_try_at timestamptz NOT NULL DEFAULT now(),
    last_error  text,
    created_at  timestamptz NOT NULL DEFAULT now(),
    sent_at     timestamptz
);
