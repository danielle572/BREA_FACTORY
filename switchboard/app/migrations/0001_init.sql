-- Factory Switchboard, first schema (2026-11-30). Every switch starts OFF.

CREATE TABLE IF NOT EXISTS activity_log (
    id          bigserial PRIMARY KEY,
    at          timestamptz NOT NULL DEFAULT now(),
    actor       text NOT NULL,              -- dee | agent | factory | brea3 | boss_hq | brea_hq | system
    kind        text NOT NULL,              -- e.g. switch.on, approval.created, job.queued
    subject     text NOT NULL DEFAULT '',   -- e.g. approval:12, job:4
    detail      jsonb NOT NULL DEFAULT '{}'::jsonb
);
CREATE INDEX IF NOT EXISTS activity_log_at ON activity_log (at DESC);

-- Append-only: the database itself refuses to change or remove a line.
CREATE OR REPLACE FUNCTION activity_log_append_only() RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'activity_log is append-only';
END;
$$ LANGUAGE plpgsql;
DROP TRIGGER IF EXISTS activity_log_no_update ON activity_log;
CREATE TRIGGER activity_log_no_update BEFORE UPDATE OR DELETE ON activity_log
    FOR EACH ROW EXECUTE FUNCTION activity_log_append_only();
DROP TRIGGER IF EXISTS activity_log_no_truncate ON activity_log;
CREATE TRIGGER activity_log_no_truncate BEFORE TRUNCATE ON activity_log
    FOR EACH STATEMENT EXECUTE FUNCTION activity_log_append_only();

CREATE TABLE IF NOT EXISTS switches (
    key         text PRIMARY KEY,
    is_on       boolean NOT NULL DEFAULT false,
    changed_at  timestamptz,
    changed_by  text
);
INSERT INTO switches (key) VALUES
    ('INTAKE'), ('ALERTS_TO_BREA'), ('NIGHT_BACKUP'), ('NIGHT_CLEANUP'), ('SUPPORT'), ('BENCHES'),
    ('ARCHITECT'), ('FILE_ROOM'), ('LAUNCHERS'), ('VAULT'), ('REVIEW'), ('MARKETING')
ON CONFLICT (key) DO NOTHING;

CREATE TABLE IF NOT EXISTS settings (
    key         text PRIMARY KEY,
    value       jsonb NOT NULL
);
INSERT INTO settings (key, value) VALUES
    ('architect_monthly_cap_usd', '0'::jsonb),
    ('bench_cap', '3'::jsonb)
ON CONFLICT (key) DO NOTHING;

-- Signed inbound events already seen (intake + Brea 3 decisions): de-duplicated by (source, id).
CREATE TABLE IF NOT EXISTS seen_events (
    source      text NOT NULL,
    event_id    text NOT NULL,
    received_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (source, event_id)
);

-- Loading dock
CREATE TABLE IF NOT EXISTS leads (
    id          serial PRIMARY KEY,
    source      text NOT NULL,              -- boss_hq | brea_hq | demo
    ref         text NOT NULL,              -- the record id at the source
    business    text NOT NULL DEFAULT '',
    kind        text NOT NULL DEFAULT '',   -- contact | reserve | waitlist ...
    name        text NOT NULL DEFAULT '',
    email       text NOT NULL DEFAULT '',
    phone       text NOT NULL DEFAULT '',
    note        text NOT NULL DEFAULT '',
    stage       text NOT NULL DEFAULT 'new' CHECK (stage IN ('new', 'replied', 'onboarding', 'live')),
    created_at  timestamptz NOT NULL DEFAULT now(),
    updated_at  timestamptz NOT NULL DEFAULT now(),
    UNIQUE (source, ref)
);
CREATE TABLE IF NOT EXISTS lead_history (
    id          bigserial PRIMARY KEY,
    lead_id     integer NOT NULL REFERENCES leads(id),
    at          timestamptz NOT NULL DEFAULT now(),
    stage       text NOT NULL,
    actor       text NOT NULL,
    note        text NOT NULL DEFAULT ''
);

-- Approvals (survive restarts)
CREATE TABLE IF NOT EXISTS approvals (
    id                serial PRIMARY KEY,
    kind              text NOT NULL CHECK (kind IN ('approve', 'critical')),
    status            text NOT NULL DEFAULT 'pending'
                      CHECK (status IN ('pending', 'waiting_tap', 'approved', 'rejected')),
    subject_type      text NOT NULL,        -- job | launcher | case_step | cleanup | review | test
    subject_id        integer,
    title             text NOT NULL,
    summary           text NOT NULL,        -- plain English, what Brea reads
    details           jsonb NOT NULL DEFAULT '{}'::jsonb,
    readback          text NOT NULL,        -- the exact line Brea reads back before a voice yes
    changes_code      boolean NOT NULL DEFAULT false,   -- true = a screen tap is needed even after a voice yes
    created_by        text NOT NULL,
    created_at        timestamptz NOT NULL DEFAULT now(),
    decided_at        timestamptz,
    decided_by        text,
    channel           text CHECK (channel IN ('screen', 'voice', 'text')),
    screen_tapped     boolean NOT NULL DEFAULT false,
    confirmation_text text,
    note              text
);

-- Alerts to Brea 3 (outbound, signed, retried)
CREATE TABLE IF NOT EXISTS outbox (
    id          serial PRIMARY KEY,
    event_id    text NOT NULL UNIQUE,
    kind        text NOT NULL,
    payload     jsonb NOT NULL,
    approval_id integer REFERENCES approvals(id),
    status      text NOT NULL DEFAULT 'queued' CHECK (status IN ('queued', 'sent', 'failed', 'held')),
    tries       integer NOT NULL DEFAULT 0,
    last_error  text,
    created_at  timestamptz NOT NULL DEFAULT now(),
    sent_at     timestamptz
);

-- Service bay
CREATE TABLE IF NOT EXISTS cases (
    id          serial PRIMARY KEY,
    business    text NOT NULL,
    platform    text NOT NULL,
    reporter    text NOT NULL,
    title       text NOT NULL,
    step        integer NOT NULL DEFAULT 1 CHECK (step BETWEEN 1 AND 4),
    status      text NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'waiting_approval', 'closed')),
    plan        text NOT NULL DEFAULT '',
    proof       text NOT NULL DEFAULT '',
    opened_at   timestamptz NOT NULL DEFAULT now(),
    closed_at   timestamptz
);
CREATE TABLE IF NOT EXISTS case_steps (
    id          bigserial PRIMARY KEY,
    case_id     integer NOT NULL REFERENCES cases(id),
    business    text NOT NULL,
    at          timestamptz NOT NULL DEFAULT now(),
    step        integer NOT NULL,
    stage       text NOT NULL DEFAULT '',   -- step 4: investigate | test_copy | plan | approval | build | verify
    action      text NOT NULL,
    result      text NOT NULL DEFAULT '',
    actor       text NOT NULL
);

-- Lanes (allow-list map; only FACTORY_SCRAP unlocked at the start) + projects progress
CREATE TABLE IF NOT EXISTS lanes (
    key             text PRIMARY KEY,
    name            text NOT NULL,
    folder          text NOT NULL,          -- folder name under the Aurora's Desktop
    unlocked        boolean NOT NULL DEFAULT false,
    goal            text NOT NULL DEFAULT '',
    progress_live   integer NOT NULL DEFAULT 0 CHECK (progress_live BETWEEN 0 AND 100),
    progress_built  integer NOT NULL DEFAULT 0 CHECK (progress_built BETWEEN 0 AND 100)
);
INSERT INTO lanes (key, name, folder, unlocked) VALUES
    ('FACTORY_SCRAP', 'Factory scrap', 'FACTORY_SCRAP', true),
    ('BREA_FACTORY', 'Factory', 'BREA_FACTORY', false),
    ('BREA3', 'Brea 3', 'BREA3', false),
    ('BOSS_REBUILD', 'The BOSS', 'BOSS_REBUILD', false),
    ('BREA_EXECUTIVE_SITE', 'askbrea.com', 'BREA_EXECUTIVE_SITE', false),
    ('BEOS_PLATFORM', 'BEOS platform', 'BEOS_PLATFORM', false),
    ('BREA_PHONE', 'Brea phone', 'BREA_PHONE', false),
    ('MODERN_TOUCH_SITE', 'Modern Touch site', 'modern-touch-site', false),
    ('EMPIRE_COMMAND', 'Empire command', 'EMPIRE_COMMAND', false)
ON CONFLICT (key) DO NOTHING;

-- Workshop jobs
CREATE TABLE IF NOT EXISTS jobs (
    id                serial PRIMARY KEY,
    lane              text NOT NULL REFERENCES lanes(key),
    title             text NOT NULL,
    prompt            text NOT NULL,
    expected_artifact text NOT NULL,
    origin            text NOT NULL CHECK (origin IN ('dee', 'factory', 'architect')),
    status            text NOT NULL DEFAULT 'queued' CHECK (status IN (
                        'awaiting_approval', 'queued', 'running', 'pausing', 'paused', 'parked',
                        'stopped', 'verified', 'unverified', 'failed', 'rejected',
                        'approved_review', 'sent_back')),
    approval_id       integer REFERENCES approvals(id),
    bench             integer CHECK (bench BETWEEN 1 AND 3),
    session_id        text,
    resume_session    text,
    parent_job        integer REFERENCES jobs(id),
    locked            boolean NOT NULL DEFAULT false,   -- true once it reaches a bench: changes become new jobs
    report            text NOT NULL DEFAULT '',
    verdict           text NOT NULL DEFAULT '',
    changed_files     jsonb NOT NULL DEFAULT '[]'::jsonb,
    previews          jsonb NOT NULL DEFAULT '[]'::jsonb,
    screenshots       jsonb NOT NULL DEFAULT '[]'::jsonb,
    review_note       text NOT NULL DEFAULT '',
    created_at        timestamptz NOT NULL DEFAULT now(),
    queued_at         timestamptz,
    started_at        timestamptz,
    finished_at       timestamptz
);
CREATE TABLE IF NOT EXISTS job_changes (
    id          bigserial PRIMARY KEY,
    job_id      integer NOT NULL REFERENCES jobs(id),
    at          timestamptz NOT NULL DEFAULT now(),
    text        text NOT NULL,
    actor       text NOT NULL
);
CREATE TABLE IF NOT EXISTS job_output (
    id          bigserial PRIMARY KEY,
    job_id      integer NOT NULL REFERENCES jobs(id),
    at          timestamptz NOT NULL DEFAULT now(),
    line        text NOT NULL
);
CREATE INDEX IF NOT EXISTS job_output_job ON job_output (job_id, id);

-- Architect spending (hard monthly cap)
CREATE TABLE IF NOT EXISTS architect_spend (
    month       text PRIMARY KEY,           -- YYYY-MM
    usd         numeric(10, 4) NOT NULL DEFAULT 0
);

-- Launcher runs
CREATE TABLE IF NOT EXISTS launcher_runs (
    id          serial PRIMARY KEY,
    launcher    text NOT NULL,
    approval_id integer REFERENCES approvals(id),
    status      text NOT NULL DEFAULT 'awaiting_approval'
                CHECK (status IN ('awaiting_approval', 'approved', 'sent', 'done', 'failed', 'rejected')),
    result      text NOT NULL DEFAULT '',
    created_at  timestamptz NOT NULL DEFAULT now()
);

-- Vault: ciphertext envelopes only
CREATE TABLE IF NOT EXISTS vault_items (
    id          serial PRIMARY KEY,
    envelope    jsonb NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now(),
    updated_at  timestamptz NOT NULL DEFAULT now()
);

-- The Aurora's latest status (one row), so the UI has something after a restart
CREATE TABLE IF NOT EXISTS aurora_status (
    id          integer PRIMARY KEY CHECK (id = 1),
    at          timestamptz NOT NULL,
    data        jsonb NOT NULL
);
