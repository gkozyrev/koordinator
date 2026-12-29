ALTER TABLE memory_resource ADD COLUMN labels text[] NOT NULL DEFAULT '{}';
ALTER TABLE memory_resource ADD COLUMN catalog_title text;

CREATE TABLE memory_request (
    id text PRIMARY KEY,
    resource text NOT NULL REFERENCES memory_resource(id),
    applicant text NOT NULL REFERENCES access(login),
    state text NOT NULL DEFAULT 'pending' CHECK (state IN ('pending','approved','rejected')),
    created timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX one_pending ON memory_request(resource,applicant) WHERE state='pending';
