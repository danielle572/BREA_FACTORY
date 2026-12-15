-- Overnight Stage B (Dee, Dec 15): whole pinned videos uploaded by the Aurora agent to the Factory's media volume.
-- One row per pinned file (by SHA-256). state: asked | uploaded | refused (the Aurora's copy no longer matches, or it
-- isn't there). The file itself lives on the volume as <sha256><ext>; the row is only the record.
CREATE TABLE IF NOT EXISTS media_store (
    sha256      text PRIMARY KEY CHECK (sha256 ~ '^[0-9a-f]{64}$'),
    ref         text NOT NULL DEFAULT '',
    ext         text NOT NULL DEFAULT '.mp4',
    state       text NOT NULL DEFAULT 'asked' CHECK (state IN ('asked', 'uploaded', 'refused')),
    why         text NOT NULL DEFAULT '',
    bytes       bigint NOT NULL DEFAULT 0,
    asked_at    timestamptz,
    done_at     timestamptz
);
