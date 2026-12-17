-- Brea knows everything (Dee, Dec 17), behind BREA_SEES_ALL (no new switch):
-- brea_knowledge = the one "what Brea already knows" summary (built by code, small), loaded at the start of every chat.
-- design_notes   = a saved plain-text description of each design room picture (made once, on request; by fingerprint).
CREATE TABLE IF NOT EXISTS brea_knowledge (
    id        int PRIMARY KEY CHECK (id = 1),
    built_at  timestamptz NOT NULL DEFAULT now(),
    text      text NOT NULL,
    reason    text NOT NULL DEFAULT '',
    sources   jsonb NOT NULL DEFAULT '[]'::jsonb
);

CREATE TABLE IF NOT EXISTS design_notes (
    lane      text NOT NULL,
    path      text NOT NULL,
    sha256    text NOT NULL,
    text      text NOT NULL,
    made_at   timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (lane, path)
);
