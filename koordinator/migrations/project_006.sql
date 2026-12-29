CREATE TABLE memory_stream (
    resource text PRIMARY KEY REFERENCES memory_resource(id),
    context text NOT NULL REFERENCES memory_resource(id),
    producer text NOT NULL,
    external_id text NOT NULL,
    latest bigint NOT NULL,
    UNIQUE (context,producer,external_id)
);
CREATE TABLE memory_version (
    resource text NOT NULL REFERENCES memory_stream(resource),
    version bigint NOT NULL,
    actor text NOT NULL,
    received timestamptz NOT NULL DEFAULT now(),
    event_time timestamptz,
    body text NOT NULL,
    proposed text[] NOT NULL,
    mode text NOT NULL,
    state text NOT NULL DEFAULT 'pending',
    attempts integer NOT NULL DEFAULT 0,
    lease text,
    available timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (resource,version)
);
CREATE INDEX memory_queue ON memory_version(available) WHERE state IN ('pending','processing');
CREATE TABLE memory_fragment (
    resource text NOT NULL,
    version bigint NOT NULL,
    position integer NOT NULL,
    start_at integer NOT NULL,
    end_at integer NOT NULL,
    body text NOT NULL,
    tags text[] NOT NULL,
    manual text[],
    classifier text NOT NULL,
    embedding double precision[],
    terms tsvector GENERATED ALWAYS AS (to_tsvector('simple',body)) STORED,
    PRIMARY KEY(resource,version,position),
    FOREIGN KEY(resource,version) REFERENCES memory_version(resource,version)
);
CREATE INDEX memory_terms ON memory_fragment USING gin(terms);
