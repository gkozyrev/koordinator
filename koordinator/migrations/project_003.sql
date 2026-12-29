CREATE TABLE team_delegate (
    agent text PRIMARY KEY REFERENCES access(login),
    sponsor text NOT NULL REFERENCES access(login),
    can_list boolean NOT NULL,
    can_invite boolean NOT NULL,
    can_review boolean NOT NULL,
    max_role text NOT NULL CHECK (max_role IN ('viewer', 'worker', 'lead'))
);

-- Never resurrect delegated permissions by re-enabling a revoked identity.
CREATE FUNCTION clear_team_delegation() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    DELETE FROM team_delegate WHERE agent=OLD.login OR sponsor=OLD.login;
    IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER reset_team_delegate BEFORE UPDATE OR DELETE ON access
    FOR EACH ROW EXECUTE FUNCTION clear_team_delegation();
