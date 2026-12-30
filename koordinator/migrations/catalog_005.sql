CREATE TABLE storage_default (
    org text PRIMARY KEY REFERENCES org(key),
    backend text NOT NULL
);
