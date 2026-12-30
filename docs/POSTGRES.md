# PostgreSQL installation and recovery

[Operator guide](LOCAL.md) · [Инструкция на русском](LOCAL_RU.md) · [Storage model](architecture.md)

Use PostgreSQL 15 or newer, UTF-8 and a dedicated database. The portal and Compose use PostgreSQL. The original project-only server and bridge still use SQLite. Choose one installation method below. For an existing workspace, start with [SQLite import](#sqlite-import) before initializing the portal.

## Compose

For a new installation, download the standalone compose.yaml from the latest GitHub Release and run `docker compose up -d --wait` followed by `docker compose logs coordinator`. Open the private setup link printed by the coordinator. See [first login and restarts](../START.md). The database has no published port. The portal uses a separate database role with CONNECT and CREATE privileges.

Keep all named volumes, including storage on installations with [Drive](STORAGE.md). The database wrapper generates the application password on first boot and shares it read-only with the portal. Database administration uses the local socket inside the database container. If you already supplied APP_PASSWORD and POSTGRES_PASSWORD with an environment file, continue using `docker compose --env-file /path/to/your/file` in place of `docker compose` below. Changing those values does not rotate existing credentials.

For an optional sample installation in a separate Compose project, run `docker compose -p koordinator-demo run --rm coordinator python local.py demo` before `docker compose -p koordinator-demo up -d`. Use distinct demo passwords. Keep port 8877 free. Follow the [review exercise](LOCAL.md#try-a-review).

## Native Python

Install Python 3.12 and start a local PostgreSQL server. The following example assumes local authentication with permission to create a database. With a managed database, use an existing dedicated login with CONNECT and CREATE privileges on its database. Configure libpq credentials outside the checkout, for example via a private password file. For remote PostgreSQL use verified TLS.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
createdb -E UTF8 koordinator
export KOORDINATOR_DSN='dbname=koordinator'
.venv/bin/python local.py migrate
.venv/bin/python local.py demo
.venv/bin/python local.py serve
```

Stop with Ctrl+C. Restore the DSN and run serve to restart. The default namespace is /koordinator. An explicit `--root` before the command selects another namespace by resolved absolute path. Keep that path unchanged across machines and backups. It does not contain database files. A new path creates an independent catalog. No SQLite fallback occurs if PostgreSQL is unavailable.

## SQLite import

1. Stop all writers. Retain the old executable, configuration and source directory. Use a trusted, consistent offline copy of the complete managed workspace. Include identity.sqlite3, directory.sqlite3 and each organization's agents.sqlite3 and project-*.sqlite3 files. If journals exist, preserve them alongside the matching files on a staging copy and use SQLite backup on that copy to produce standalone databases in a separate clean tree. Never discard an outstanding WAL. The importer refuses journals, extra databases and unsupported layouts. Use [import-copy](LOCAL_RU.md#репетиция-перехода) for an unmanaged single project with disabled grants.
2. Select an unused target namespace. Do not initialize it with migrate, demo, list or serve. Use the native DSN above and run the following commands.

```sh
.venv/bin/python local.py import-sqlite /absolute/path/to/offline-copy
.venv/bin/python local.py list
.venv/bin/python local.py serve
```

For Compose before the first portal startup, replace the import command with the following and then start the portal with `docker compose up -d`. The container user (UID 1000) needs read access to the snapshot.

```sh
docker compose run --rm -v /absolute/path/to/offline-copy:/snapshot:ro coordinator python local.py import-sqlite /snapshot
```

3. Import uses read-only immutable SQLite handles. A single PostgreSQL transaction checks SQLite integrity, foreign keys, organization bindings, active identities, attachment hashes, returned values and counts, then advances the identity sequences. Failure rolls back the new schemas. A successful target refuses another import. Compare the JSON counts with the snapshot. Verify password login, memberships, revoked access, agent scope, question decisions, document versions, ongoing reviews, event history and downloaded bytes before enabling writes. Sessions require a new login. Keep credentials and backups private.
4. To roll back before accepting writes, stop the portal and restart the old release with its original directory, credentials and routing. After new writes, freeze both sides and back them up. Reconcile changes including revoked permissions before returning to SQLite. There is no automatic reverse synchronization.

## PostgreSQL upgrades and backups

Stop writers, [back up file storage and its configuration](STORAGE.md#backup-and-migration) and take a full database backup with a compatible pg_dump. Keep the DSN free of inline passwords. Test restoration into an empty database with the same workspace path and an isolated client configuration.

```sh
umask 077
pg_dump -Fc -d "$KOORDINATOR_DSN" -f koordinator.dump
createdb koordinator_restore
pg_restore --exit-on-error --no-owner -d koordinator_restore koordinator.dump
KOORDINATOR_DSN='dbname=koordinator_restore' .venv/bin/python local.py list
```

For Compose use `docker compose exec -T db pg_dump -U postgres -Fc koordinator > koordinator.dump`. Protect the archive like the database. Keep the previous application version. On failure restore into a separate database, verify it and point that version at the restored database before resuming writes.

Run `local.py migrate` with the same DSN and namespace before starting an upgraded version. Startup also applies pending schema changes. The catalog and project schemas each record numbered migration checksums. Append catalog_NNN.sql or project_NNN.sql in koordinator/migrations. Never edit applied migrations. Run tests against a dedicated disposable database via KOORDINATOR_TEST_DSN. Test schemas remain there until the disposable environment is retired.
