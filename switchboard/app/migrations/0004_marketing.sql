-- 2026-12-05 (Dee): the Marketing wing engine, Tuesday slice. Behind MARKETING (OFF) and MARKETING_BUFFER (OFF).
-- Rule one: no approval of the exact fingerprint, no post. Versions and decisions are frozen (no UPDATE / DELETE).

INSERT INTO switches (key) VALUES ('MARKETING_BUFFER') ON CONFLICT (key) DO NOTHING;

CREATE TABLE IF NOT EXISTS mkt_brands (
    key         text PRIMARY KEY,
    name        text NOT NULL,
    handle      text NOT NULL,
    voice       text NOT NULL DEFAULT '',
    active      boolean NOT NULL DEFAULT false
);

-- The brand's live-features list. Nothing counts as live until Dee ticks it (Dee, Dec 5).
CREATE TABLE IF NOT EXISTS mkt_live (
    brand       text NOT NULL REFERENCES mkt_brands(key),
    key         text NOT NULL,
    label       text NOT NULL,
    section     text NOT NULL DEFAULT '',
    source      text NOT NULL DEFAULT '',
    at_launch   boolean NOT NULL DEFAULT true,
    sort        int NOT NULL DEFAULT 0,
    ticked      boolean NOT NULL DEFAULT false,
    ticked_at   timestamptz,
    ticked_by   text,
    PRIMARY KEY (brand, key)
);

CREATE TABLE IF NOT EXISTS mkt_batches (
    id          bigserial PRIMARY KEY,
    brand       text NOT NULL REFERENCES mkt_brands(key),
    week_start  date NOT NULL,
    label       text NOT NULL,
    heads_up    jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at  timestamptz NOT NULL DEFAULT now(),
    UNIQUE (brand, week_start)
);

CREATE TABLE IF NOT EXISTS mkt_posts (
    id              bigserial PRIMARY KEY,
    batch_id        bigint NOT NULL REFERENCES mkt_batches(id),
    slot            int NOT NULL,
    planned_at      timestamptz NOT NULL,
    theme           text NOT NULL DEFAULT '',
    status          text NOT NULL DEFAULT 'ready'
                    CHECK (status IN ('ready', 'changes_asked', 'scheduled', 'skipped')),
    current_version int NOT NULL DEFAULT 1,
    UNIQUE (batch_id, slot)
);

CREATE TABLE IF NOT EXISTS mkt_versions (
    id           bigserial PRIMARY KEY,
    post_id      bigint NOT NULL REFERENCES mkt_posts(id),
    number       int NOT NULL,
    post_type    text NOT NULL CHECK (post_type IN ('single', 'carousel', 'reel')),
    caption      text NOT NULL,
    hashtags     jsonb NOT NULL DEFAULT '[]'::jsonb,
    media        jsonb NOT NULL,
    claims       jsonb NOT NULL DEFAULT '[]'::jsonb,
    coming_soon  jsonb NOT NULL DEFAULT '[]'::jsonb,
    what_changed text NOT NULL DEFAULT '',
    fingerprint  text NOT NULL,
    created_by   text NOT NULL,
    created_at   timestamptz NOT NULL DEFAULT now(),
    UNIQUE (post_id, number)
);

CREATE TABLE IF NOT EXISTS mkt_shown (
    post_id     bigint NOT NULL REFERENCES mkt_posts(id),
    version     int NOT NULL,
    shown_at    timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (post_id, version)
);

CREATE TABLE IF NOT EXISTS mkt_decisions (
    id          bigserial PRIMARY KEY,
    post_id     bigint NOT NULL REFERENCES mkt_posts(id),
    version     int NOT NULL,
    fingerprint text NOT NULL,
    decision    text NOT NULL CHECK (decision IN ('approve', 'skip', 'changes')),
    note        text NOT NULL DEFAULT '',
    channel     text NOT NULL CHECK (channel IN ('screen', 'brea')),
    by_whom     text NOT NULL,
    at          timestamptz NOT NULL DEFAULT now(),
    CHECK (decision <> 'approve' OR channel = 'screen')          -- Brea can never approve
);

-- Scheduled = queued inside the Factory. With MARKETING_BUFFER off nothing ever leaves.
CREATE TABLE IF NOT EXISTS mkt_queue (
    id          bigserial PRIMARY KEY,
    post_id     bigint NOT NULL UNIQUE REFERENCES mkt_posts(id),
    version     int NOT NULL,
    fingerprint text NOT NULL,
    planned_at  timestamptz NOT NULL,
    state       text NOT NULL DEFAULT 'in_factory' CHECK (state IN ('in_factory')),
    at          timestamptz NOT NULL DEFAULT now()
);

-- Frozen: a version or a decision is never edited or deleted.
CREATE OR REPLACE FUNCTION mkt_frozen() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'frozen: % rows are never changed or deleted', TG_TABLE_NAME;
END $$;
DROP TRIGGER IF EXISTS mkt_versions_frozen ON mkt_versions;
CREATE TRIGGER mkt_versions_frozen BEFORE UPDATE OR DELETE ON mkt_versions FOR EACH ROW EXECUTE FUNCTION mkt_frozen();
DROP TRIGGER IF EXISTS mkt_decisions_frozen ON mkt_decisions;
CREATE TRIGGER mkt_decisions_frozen BEFORE UPDATE OR DELETE ON mkt_decisions FOR EACH ROW EXECUTE FUNCTION mkt_frozen();

-- The database itself refuses "scheduled" (and any queue row) without a saved screen approval of that exact
-- version and fingerprint. No code path can get round it.
CREATE OR REPLACE FUNCTION mkt_approved(p bigint, v int, fp text) RETURNS boolean LANGUAGE sql STABLE AS $$
    SELECT fp IS NOT NULL
       AND fp = (SELECT fingerprint FROM mkt_versions WHERE post_id = p AND number = v)
       AND EXISTS (SELECT 1 FROM mkt_decisions d WHERE d.post_id = p AND d.version = v AND d.fingerprint = fp
                   AND d.decision = 'approve' AND d.channel = 'screen')
$$;
CREATE OR REPLACE FUNCTION mkt_post_needs_approval() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.status = 'scheduled' AND NOT mkt_approved(NEW.id, NEW.current_version,
            (SELECT fingerprint FROM mkt_versions WHERE post_id = NEW.id AND number = NEW.current_version)) THEN
        RAISE EXCEPTION 'no approval, no post';
    END IF;
    RETURN NEW;
END $$;
CREATE OR REPLACE FUNCTION mkt_queue_needs_approval() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NOT mkt_approved(NEW.post_id, NEW.version, NEW.fingerprint) THEN
        RAISE EXCEPTION 'no approval, no post';
    END IF;
    RETURN NEW;
END $$;
DROP TRIGGER IF EXISTS mkt_posts_need_approval ON mkt_posts;
CREATE TRIGGER mkt_posts_need_approval BEFORE INSERT OR UPDATE ON mkt_posts FOR EACH ROW EXECUTE FUNCTION mkt_post_needs_approval();
DROP TRIGGER IF EXISTS mkt_queue_needs_approval ON mkt_queue;
CREATE TRIGGER mkt_queue_needs_approval BEFORE INSERT OR UPDATE ON mkt_queue FOR EACH ROW EXECUTE FUNCTION mkt_queue_needs_approval();
