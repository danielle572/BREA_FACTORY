-- Brea sees what Dee sees (Dee, Dec 17): Dee's Brea may READ the Review room, status board, calendar, switches and
-- marketing queue. Switch BREA_SEES_ALL, born OFF. brea_gaps = what Brea was asked about but couldn't reach, and why.
INSERT INTO switches (key) VALUES ('BREA_SEES_ALL') ON CONFLICT (key) DO NOTHING;

CREATE TABLE IF NOT EXISTS brea_gaps (
    id    bigserial PRIMARY KEY,
    at    timestamptz NOT NULL DEFAULT now(),
    what  text NOT NULL,
    why   text NOT NULL DEFAULT ''
);
