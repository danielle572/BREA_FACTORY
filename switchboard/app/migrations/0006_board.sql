-- Stage 2 (Dee, Dec 13): status board, Command room, timeline + calendar, nudges. All behind STATUS_BOARD (born OFF
-- in 0005). No AI, $0.
-- The newest reading from the Aurora (slot 'now') and the one before it (slot 'before'), already cleaned twice.
CREATE TABLE IF NOT EXISTS board_readings (
    slot    text PRIMARY KEY CHECK (slot IN ('now', 'before')),
    at      timestamptz NOT NULL DEFAULT now(),
    data    jsonb NOT NULL
);

-- Dee's one-tap changes to a dated item: a new date, or done. Every change is also in the activity log.
CREATE TABLE IF NOT EXISTS date_changes (
    item_id     text PRIMARY KEY,
    new_date    date,
    done        boolean NOT NULL DEFAULT false,
    changed_at  timestamptz NOT NULL DEFAULT now(),
    changed_by  text NOT NULL
);

-- Nudges: 2 days before, the morning of, and once if late. Each is made once per item per date.
CREATE TABLE IF NOT EXISTS nudges (
    item_id     text NOT NULL,
    kind        text NOT NULL CHECK (kind IN ('two_days', 'morning', 'late')),
    for_date    date NOT NULL,
    what        text NOT NULL,
    lane        text NOT NULL,
    made_at     timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (item_id, kind, for_date)
);

-- The last status summary sent to Brea 3 (so it's only sent when something changed).
CREATE TABLE IF NOT EXISTS board_sent (
    kind        text PRIMARY KEY,
    fingerprint text NOT NULL,
    at          timestamptz NOT NULL DEFAULT now()
);
