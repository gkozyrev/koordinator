-- NULL preserves the historical read/write grant. A new membership must
-- never inherit an earlier sponsor's choices, even for the same login.
ALTER TABLE access ADD COLUMN agent_permissions text[];
CREATE FUNCTION reset_key_permissions() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    NEW.agent_permissions := NULL;
    RETURN NEW;
END
$$;
CREATE TRIGGER reset_key_permissions BEFORE UPDATE OF role, sponsor, enabled ON access
    FOR EACH ROW EXECUTE FUNCTION reset_key_permissions();
