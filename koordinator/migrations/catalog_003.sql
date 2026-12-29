CREATE TABLE invitation (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    org text NOT NULL REFERENCES org(key),
    digest text NOT NULL UNIQUE,
    issuer text NOT NULL,
    project text,
    role text,
    recipient text,
    created_at timestamptz NOT NULL DEFAULT now(),
    active boolean NOT NULL DEFAULT true,
    FOREIGN KEY (org, project) REFERENCES project(org, name),
    CHECK ((project IS NULL AND role IS NULL AND recipient IS NULL)
        OR (project IS NOT NULL AND role IS NOT NULL AND role IN ('viewer', 'worker', 'lead')))
);
CREATE INDEX invitation_active ON invitation(org) WHERE active;
CREATE TABLE join_request (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    invitation_id bigint NOT NULL REFERENCES invitation(id),
    username text NOT NULL,
    salt bytea,
    digest bytea,
    account_version integer,
    UNIQUE (invitation_id, username),
    CHECK ((account_version IS NULL AND salt IS NOT NULL AND digest IS NOT NULL)
        OR (account_version IS NOT NULL AND salt IS NULL AND digest IS NULL))
);
