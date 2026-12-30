-- Paths belong to an audience. Identical names in two private libraries are independent.
ALTER TABLE drive_version DROP CONSTRAINT drive_version_path_version_key;
ALTER TABLE drive_version ADD COLUMN origin text;
UPDATE drive_version SET origin='personal:' || author;
UPDATE drive_version v SET origin='task:' || a.task_id FROM task_attachment a WHERE a.drive_id=v.id;
WITH ordered AS (
    SELECT id,row_number() OVER (PARTITION BY origin,path ORDER BY version) AS ordinal FROM drive_version
)
UPDATE drive_version v SET version=o.ordinal FROM ordered o WHERE o.id=v.id;
ALTER TABLE drive_version ALTER COLUMN origin SET NOT NULL;
ALTER TABLE drive_version ADD UNIQUE(origin,path,version);
ALTER TABLE drive_upload ADD COLUMN origin text;
UPDATE drive_upload SET origin='personal:' || author;
ALTER TABLE drive_upload ALTER COLUMN origin SET NOT NULL;

CREATE TABLE drive_policy (
    singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton),
    formats text[] NOT NULL DEFAULT '{text,json,yaml,csv,zip}',
    ai text[] NOT NULL DEFAULT '{}',
    revision bigint NOT NULL DEFAULT 1
);
INSERT INTO drive_policy DEFAULT VALUES;
CREATE TABLE drive_index (
    file_id text PRIMARY KEY REFERENCES drive_version(id),
    state text NOT NULL DEFAULT 'pending',
    lease text,
    started timestamptz,
    body text NOT NULL DEFAULT '',
    structure text NOT NULL DEFAULT '',
    description text NOT NULL DEFAULT '',
    tags text[] NOT NULL DEFAULT '{}',
    use_ai boolean NOT NULL DEFAULT false,
    terms tsvector
);
CREATE INDEX drive_terms ON drive_index USING gin(terms);
CREATE INDEX drive_queue ON drive_index(state,started);
INSERT INTO drive_index(file_id) SELECT id FROM drive_version;
CREATE TABLE drive_document (
    document integer PRIMARY KEY REFERENCES document(id),
    file_id text NOT NULL REFERENCES drive_version(id)
);
