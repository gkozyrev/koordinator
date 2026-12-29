CREATE TABLE memory_manager (
    login text PRIMARY KEY REFERENCES access(login),
    sponsor text NOT NULL REFERENCES access(login),
    areas text[] NOT NULL
);
CREATE FUNCTION reset_memory_manager() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    DELETE FROM memory_manager WHERE login=OLD.login OR sponsor=OLD.login;
    RETURN NULL;
END;
$$;
CREATE TRIGGER memory_manager_change AFTER UPDATE OR DELETE ON access
    FOR EACH ROW EXECUTE FUNCTION reset_memory_manager();
