#!/bin/sh
set -eu

# The application receives only its own password through a read-only volume.
random_password() {
    od -An -N32 -tx1 /dev/urandom | tr -d ' \n'
}

if [ -z "${APP_PASSWORD:-}" ]; then
    if [ ! -s /credentials/app ]; then
        if [ -s "$PGDATA/PG_VERSION" ]; then
            echo "Existing database: restore the credentials volume or provide the original APP_PASSWORD." >&2
            exit 1
        fi
        (umask 077; random_password > /credentials/app.new)
        chown 1000:1000 /credentials/app.new
        mv /credentials/app.new /credentials/app
    fi
    APP_PASSWORD=$(cat /credentials/app)
fi
export APP_PASSWORD
# Admin maintenance uses the local database socket inside this container.
if [ ! -s "$PGDATA/PG_VERSION" ] && [ -z "${POSTGRES_PASSWORD:-}" ]; then
    POSTGRES_PASSWORD=$(random_password)
    export POSTGRES_PASSWORD
fi
exec docker-entrypoint.sh postgres
