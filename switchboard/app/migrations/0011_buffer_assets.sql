-- Buffer sending fix (Dee, Dec 17): Buffer attaches pictures and videos by the id of a file uploaded to Buffer first,
-- never by a link. Each approved file (by SHA-256) is uploaded once; its Buffer asset id is kept here so a retry never
-- uploads the same file twice. Only the record: the file itself stays where it is (the Factory's cards or media volume).
CREATE TABLE IF NOT EXISTS buffer_assets (
    sha256      text PRIMARY KEY CHECK (sha256 ~ '^[0-9a-f]{64}$'),
    asset_id    text NOT NULL,
    kind        text NOT NULL CHECK (kind IN ('image', 'video')),
    bytes       bigint NOT NULL DEFAULT 0,
    uploaded_at timestamptz NOT NULL DEFAULT now()
);
