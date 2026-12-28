# PostgreSQL and recovery

Back up all schemas and attachments, rehearse a restore and prepare an upgrade.

## Identify the workspace

The portal uses PostgreSQL 15+. The resolved absolute --root path identifies a catalog, default /koordinator. Project schemas share the database. Keep the same path and DSN on restart. The directory alone contains no database backup.

## Restore into an empty database

Stop writers. Keep the previous application version. From the repository root set KOORDINATOR_DSN without an inline password. Use compatible PostgreSQL tools, a role able to read the whole database and a fresh private destination outside the checkout. The example uses local authentication and the default namespace.

```sh
backup_dir=$(mktemp -d "$HOME/koordinator-backup.XXXXXXXX")
echo "$backup_dir"
```

{{backup}}

For a custom namespace add `--root "$team_root"` before list and every subsequent subcommand. With the restore DSN and previous application, run serve on an isolated port. Check sign-in, project membership, revoked access, decisions, pending reviews and attachment bytes. Only switch the application DSN after verification. Reconcile any later writes before rollback.

## Upgrade or import

Test the upgrade on the copy first. With the intended DSN and namespace run `.venv/bin/python local.py migrate` before serve. Startup also applies pending migrations. Keep applied SQL checksums intact.

For SQLite import stop writers, preserve journals and prepare a consistent offline snapshot including identities, directory, agents and project databases. Use a fresh target before migrate, list, demo or serve. Run `.venv/bin/python local.py import-sqlite /absolute/path/to/offline-copy`, compare returned counts and repeat the restore checks. Keep the original untouched. There is no reverse sync. See the repository guide in docs/POSTGRES.md for snapshot requirements.
