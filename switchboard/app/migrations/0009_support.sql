-- Stage 5 (Dee, Dec 13): support from anywhere. Every switch born OFF.
INSERT INTO switches (key) VALUES ('SUPPORT_CHAT'), ('SUPPORT_EMAIL'), ('WATCHDOG'), ('FALLBACK_ALERTS')
ON CONFLICT (key) DO NOTHING;

-- Who may sign in to a business's support chat: the owner's contact on file (Dee adds it in the Service bay, or the
-- plug-in's signed support link names the person). Codes go only to this contact.
CREATE TABLE IF NOT EXISTS support_contacts (
    business    text PRIMARY KEY,
    app         text NOT NULL,                       -- boss | brea3 | brea_executive | site
    owner_name  text NOT NULL,
    email       text NOT NULL DEFAULT '',
    phone       text NOT NULL DEFAULT '',
    added_at    timestamptz NOT NULL DEFAULT now()
);

-- One-time codes for the support page (hashed; 10 minutes; 5 tries).
CREATE TABLE IF NOT EXISTS support_codes (
    id          serial PRIMARY KEY,
    business    text NOT NULL,
    code_hash   text NOT NULL,
    expires_at  timestamptz NOT NULL,
    tries       integer NOT NULL DEFAULT 0,
    used_at     timestamptz
);

-- The chat, kept with the case, readable only by that owner and Dee. Never used for marketing.
CREATE TABLE IF NOT EXISTS support_messages (
    id          bigserial PRIMARY KEY,
    business    text NOT NULL,
    case_id     integer REFERENCES cases(id),
    role        text NOT NULL CHECK (role IN ('customer', 'brea', 'factory')),
    text        text NOT NULL,
    at          timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS support_messages_business ON support_messages (business, id);

-- Catch it early: one problem = one case, counted across businesses. No customer data is ever stored here.
CREATE TABLE IF NOT EXISTS problems (
    id            serial PRIMARY KEY,
    fingerprint   text NOT NULL UNIQUE,
    app           text NOT NULL,
    route         text NOT NULL,
    error_type    text NOT NULL,
    where_in_code text NOT NULL DEFAULT '',
    message       text NOT NULL DEFAULT '',          -- numbers, emails and names stripped
    version       text NOT NULL DEFAULT '',
    kind          text NOT NULL DEFAULT 'error' CHECK (kind IN ('error', 'failed_request', 'slow')),
    first_seen    timestamptz NOT NULL DEFAULT now(),
    last_seen     timestamptz NOT NULL DEFAULT now(),
    reports       integer NOT NULL DEFAULT 0,
    case_id       integer REFERENCES cases(id),
    review_item   integer,
    status        text NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'fixed')),
    fixed_version text,
    fixed_at      timestamptz,
    urgent_sent   boolean NOT NULL DEFAULT false
);
CREATE TABLE IF NOT EXISTS problem_hits (
    problem_id  integer NOT NULL REFERENCES problems(id),
    business    text NOT NULL,
    first_at    timestamptz NOT NULL DEFAULT now(),
    last_at     timestamptz NOT NULL DEFAULT now(),
    count       integer NOT NULL DEFAULT 1,
    PRIMARY KEY (problem_id, business)
);
-- A customer's chat about a known problem joins that problem (and hears when it's fixed).
CREATE TABLE IF NOT EXISTS problem_watchers (
    problem_id  integer NOT NULL REFERENCES problems(id),
    business    text NOT NULL,
    told_fixed  boolean NOT NULL DEFAULT false,
    PRIMARY KEY (problem_id, business)
);

-- The help library: each app's own guides, read-only copies. Only matching parts go to Brea.
CREATE TABLE IF NOT EXISTS help_articles (
    id          serial PRIMARY KEY,
    app         text NOT NULL,
    title       text NOT NULL,
    body        text NOT NULL,
    source      text NOT NULL DEFAULT '',
    added_at    timestamptz NOT NULL DEFAULT now(),
    UNIQUE (app, title)
);
CREATE INDEX IF NOT EXISTS help_articles_text ON help_articles USING gin (to_tsvector('english', title || ' ' || body));

-- Fallback alerts straight to Dee when Brea 3 is down: at most once an hour per problem.
CREATE TABLE IF NOT EXISTS fallback_sent (
    problem_key text NOT NULL,
    hour        text NOT NULL,
    at          timestamptz NOT NULL DEFAULT now(),
    channels    text NOT NULL DEFAULT '',
    PRIMARY KEY (problem_key, hour)
);
