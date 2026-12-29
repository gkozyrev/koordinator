CREATE TABLE memory_dependency (
    result text NOT NULL,
    version bigint NOT NULL,
    original text NOT NULL,
    original_version bigint NOT NULL,
    released boolean NOT NULL,
    PRIMARY KEY (result, version, original),
    FOREIGN KEY (result,version) REFERENCES memory_version(resource,version),
    FOREIGN KEY (original,original_version) REFERENCES memory_version(resource,version),
    CHECK (result <> original)
);
CREATE TABLE memory_edge (
    id text PRIMARY KEY,
    left_id text NOT NULL REFERENCES memory_resource(id),
    right_id text NOT NULL REFERENCES memory_resource(id),
    relation text NOT NULL,
    owner text NOT NULL REFERENCES access(login),
    actor text NOT NULL,
    evidence text NOT NULL REFERENCES memory_resource(id),
    state text NOT NULL,
    revision bigint NOT NULL DEFAULT 1,
    CHECK (left_id <> right_id)
);
CREATE INDEX edge_left ON memory_edge(left_id);
CREATE INDEX edge_right ON memory_edge(right_id);
