ALTER TABLE memory_fragment ADD COLUMN conflict boolean NOT NULL DEFAULT false;
CREATE INDEX memory_resource_by_kind ON memory_resource(kind,created DESC,id);
