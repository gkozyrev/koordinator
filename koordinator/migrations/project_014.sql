CREATE TABLE drive_version (
    id text PRIMARY KEY,
    path text NOT NULL,
    version bigint NOT NULL,
    backend text NOT NULL,
    object_key text NOT NULL,
    size bigint NOT NULL CHECK (size >= 0),
    author text NOT NULL,
    created text NOT NULL,
    UNIQUE(path, version),
    UNIQUE(backend, object_key)
);
ALTER TABLE task_attachment ALTER COLUMN content DROP NOT NULL;
ALTER TABLE task_attachment ADD COLUMN drive_id text REFERENCES drive_version(id);
ALTER TABLE task_attachment ADD CHECK ((content IS NULL) <> (drive_id IS NULL));
CREATE TABLE drive_upload (
    object_key text PRIMARY KEY,
    backend text NOT NULL,
    path text NOT NULL,
    size bigint NOT NULL,
    author text NOT NULL
);
