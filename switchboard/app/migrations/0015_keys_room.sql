-- Keys and connections (Dee, Dec 19: outside keys go into the app, never Railway). Switch KEYS_ROOM, born OFF.
-- A key is sealed (AES-256-GCM, the sealing key KEYS_MASTER_KEY is the Factory's own internal setting) the moment it
-- arrives; the page only shows "connected". The PIN is kept only as a scrypt fingerprint.
INSERT INTO switches (key) VALUES ('KEYS_ROOM') ON CONFLICT (key) DO NOTHING;

CREATE TABLE IF NOT EXISTS app_keys (
    name    text PRIMARY KEY,
    sealed  text NOT NULL,
    set_at  timestamptz NOT NULL DEFAULT now(),
    set_by  text NOT NULL
);

CREATE TABLE IF NOT EXISTS keys_pin (
    id      int PRIMARY KEY CHECK (id = 1),
    hash    text NOT NULL,
    salt    text NOT NULL,
    set_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS keys_log (
    id    bigserial PRIMARY KEY,
    at    timestamptz NOT NULL DEFAULT now(),
    what  text NOT NULL,
    name  text NOT NULL DEFAULT '',
    ok    boolean NOT NULL
);
