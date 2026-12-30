CREATE TABLE server_administrator (
    username text PRIMARY KEY REFERENCES password(username)
);
