-- A project schema is already bound to exactly one organization and project.
CREATE TABLE memory_policy (
    singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton),
    revision bigint NOT NULL DEFAULT 1,
    teams jsonb NOT NULL DEFAULT '{}',
    rules jsonb NOT NULL DEFAULT '[]',
    categories jsonb NOT NULL DEFAULT '{}'
);
INSERT INTO memory_policy DEFAULT VALUES;

CREATE TABLE memory_resource (
    id text PRIMARY KEY,
    kind text NOT NULL CHECK (kind IN ('context','record','result','source')),
    owner text NOT NULL REFERENCES access(login),
    title text NOT NULL,
    parent text REFERENCES memory_resource(id),
    visibility text NOT NULL CHECK (visibility IN ('private','restricted','inherited','organization')),
    people text[] NOT NULL DEFAULT '{}',
    teams text[] NOT NULL DEFAULT '{}',
    revision bigint NOT NULL DEFAULT 1,
    created timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX memory_parent ON memory_resource(parent);

CREATE TABLE memory_grant (
    agent text NOT NULL REFERENCES access(login),
    sponsor text NOT NULL REFERENCES access(login),
    scope text NOT NULL,
    actions text[] NOT NULL,
    PRIMARY KEY (agent, scope)
);
CREATE FUNCTION invalidate_memory_grant() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP <> 'INSERT' THEN
        DELETE FROM memory_grant WHERE agent=OLD.login OR sponsor=OLD.login;
    END IF;
    UPDATE memory_policy SET revision=revision+1;
    RETURN NULL;
END;
$$;
CREATE TRIGGER memory_membership_change AFTER INSERT OR UPDATE OR DELETE ON access
    FOR EACH ROW EXECUTE FUNCTION invalidate_memory_grant();

-- Keep even the existence of private activity out of the shared event stream.
CREATE TABLE memory_audit (
    seq bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    at timestamptz NOT NULL DEFAULT now(),
    actor text NOT NULL,
    sponsor text NOT NULL,
    operation text NOT NULL,
    resource text REFERENCES memory_resource(id),
    revision bigint NOT NULL,
    details jsonb NOT NULL DEFAULT '{}'
);
