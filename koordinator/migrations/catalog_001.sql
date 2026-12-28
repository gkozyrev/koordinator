CREATE TABLE password (
    username text PRIMARY KEY, salt bytea NOT NULL, digest bytea NOT NULL,
    version integer NOT NULL DEFAULT 1
);
CREATE TABLE session_key (id integer PRIMARY KEY, secret text NOT NULL);
CREATE TABLE org (key text PRIMARY KEY, title text UNIQUE NOT NULL);
CREATE TABLE member (
    org text REFERENCES org(key), username text REFERENCES password(username), login text NOT NULL,
    PRIMARY KEY(org,username), UNIQUE(org,login)
);
CREATE TABLE administrator (
    org text, login text, PRIMARY KEY(org,login), FOREIGN KEY(org,login) REFERENCES member(org,login)
);
CREATE TABLE project (org text REFERENCES org(key), name text, PRIMARY KEY(org,name));
CREATE TABLE agent (org text REFERENCES org(key), login text, digest text NOT NULL,
    PRIMARY KEY(org,login), UNIQUE(org,digest));
