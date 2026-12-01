-- 2026-12-01 (Dee): free-text job names, picked work areas, New project folders, Brea's bubble. Every switch stays OFF.

-- A work area is a lane (a real Desktop lane folder, reported by the Aurora) or a project (FACTORY_PROJECTS\<safe-name>).
ALTER TABLE lanes ADD COLUMN IF NOT EXISTS kind text NOT NULL DEFAULT 'lane' CHECK (kind IN ('lane', 'project'));
ALTER TABLE lanes ADD COLUMN IF NOT EXISTS present boolean NOT NULL DEFAULT true;     -- the folder is really there
ALTER TABLE lanes ADD COLUMN IF NOT EXISTS state text NOT NULL DEFAULT 'open'
    CHECK (state IN ('open', 'archiving', 'archive_approved', 'archived'));
ALTER TABLE lanes ADD COLUMN IF NOT EXISTS archived_to text NOT NULL DEFAULT '';
