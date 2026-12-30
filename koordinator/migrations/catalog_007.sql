CREATE TABLE mcp_activity (
    org text, login text, last_seen timestamptz NOT NULL,
    requests bigint NOT NULL, failures bigint NOT NULL,
    last_error text, failed_at timestamptz,
    PRIMARY KEY (org, login), FOREIGN KEY (org, login) REFERENCES agent(org, login)
);
CREATE TABLE backup_state (
    id integer PRIMARY KEY CHECK (id=1),
    daily boolean NOT NULL DEFAULT false,
    requested boolean NOT NULL DEFAULT false,
    attempted timestamptz, succeeded timestamptz,
    archive text, bytes bigint, failure text
);
INSERT INTO backup_state(id) VALUES (1);
