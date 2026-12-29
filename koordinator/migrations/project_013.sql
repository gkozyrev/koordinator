-- A checkpoint identifies a specific payload, including access changes and withdrawals.
CREATE TABLE memory_delivery (
    source text NOT NULL REFERENCES memory_source(resource),
    checkpoint text NOT NULL,
    digest text NOT NULL,
    PRIMARY KEY (source,checkpoint)
);
ALTER TABLE memory_origin ADD COLUMN upstream_version bigint;
UPDATE memory_origin o SET upstream_version=s.latest FROM memory_stream s WHERE s.resource=o.resource;
ALTER TABLE memory_origin ALTER COLUMN upstream_version SET NOT NULL;
ALTER TABLE memory_version ADD COLUMN failure text;
