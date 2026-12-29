CREATE TABLE memory_source (
    resource text PRIMARY KEY REFERENCES memory_resource(id),
    adapter text NOT NULL,
    endpoint text NOT NULL,
    mode text NOT NULL,
    enabled boolean NOT NULL DEFAULT true,
    interval_seconds integer NOT NULL,
    due timestamptz NOT NULL DEFAULT now(),
    checked timestamptz,
    checkpoint text NOT NULL DEFAULT '',
    status text NOT NULL DEFAULT 'new',
    generation bigint NOT NULL DEFAULT 1
);
CREATE TABLE memory_origin (
    resource text PRIMARY KEY REFERENCES memory_resource(id),
    source text NOT NULL REFERENCES memory_source(resource),
    readers text[] NOT NULL,
    valid_until timestamptz NOT NULL,
    withdrawn boolean NOT NULL,
    link text
);
CREATE INDEX memory_origin_source ON memory_origin(source);
ALTER TABLE memory_version ADD COLUMN original_title text;
ALTER TABLE memory_version ADD COLUMN originally_private boolean NOT NULL DEFAULT false;
