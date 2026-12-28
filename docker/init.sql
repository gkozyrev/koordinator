\getenv app_password APP_PASSWORD
CREATE ROLE koordinator LOGIN PASSWORD :'app_password';
GRANT CONNECT, CREATE ON DATABASE koordinator TO koordinator;
